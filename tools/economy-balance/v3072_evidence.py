"""Immutable input, exact ordered mirrors and shared advancement receipts."""
from collections import Counter
from contextlib import contextmanager
import fcntl
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
from time import time_ns

from v3071_inputs import ROOT, canonical, git, read, require, rows

CONTRACT = ROOT / 'docs/domestic-transfer-attribution-v3072'
STREAMS = ('events', 'actual-meals')


class Divergence(RuntimeError):
    """A historical command no longer matches its authorized original."""


def byte_identity(data):
    return {'bytes': len(data), 'sha256': sha256(data).hexdigest()}


def file_identity(path):
    return byte_identity(path.read_bytes())


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf8')


def config():
    protocol = read(CONTRACT / 'protocol.json')
    path = CONTRACT / 'inputs.json'
    require(file_identity(path)['sha256'] == protocol['inputs_sha256'], 'Input manifest changed')
    return protocol, read(path)


def frozen_member(block, relative):
    relative_path = PurePosixPath(relative)
    require(not relative_path.is_absolute() and '..' not in relative_path.parts and relative in block['members'],
            ('Unregistered Git input', relative))
    prefix = PurePosixPath(block['root'])
    name = f'{block["commit"]}:{prefix / relative_path}'
    raw = git('show', name)
    actual = byte_identity(raw) | {'git_blob': git('rev-parse', name).decode().strip()}
    require(actual == block['members'][relative], ('Frozen member identity', name, actual))
    return raw


def gzip_rows(raw):
    return [json.loads(line) for line in gzip.decompress(raw).splitlines() if line.strip()]


def encode_rows(records):
    return b''.join((canonical(row) + '\n').encode() for row in records)


def save_mirror(path, raw):
    # Exclusive create makes an old partial or sealed observation immutable.
    with path.open('xb') as file:
        file.write(gzip.compress(raw, compresslevel=5, mtime=0))
        file.flush()
        os.fsync(file.fileno())


class OriginalArm:
    def __init__(self, inputs, protocol, arm):
        require(arm in protocol['history']['arms'], ('Unknown arm', arm))
        self.arm = arm
        self.block = inputs['original_archive']
        self.opening = inputs['openings'][arm]
        self.prefix = f'raw/local/N3/{arm}'
        self.envelope = json.loads(gzip.decompress(self.member('opening.save.json.gz')))
        self.assets = json.loads(self.member('opening-assets.json'))
        receipt = json.loads(self.member('receipt.json'))
        self.receipts = {row['index']: row for row in receipt['commands']}
        self.streams = {}
        self.stream_ids = {}
        for label in STREAMS:
            raw = self.member(label + '.jsonl.gz')
            self.streams[label] = gzip_rows(raw)
            self.stream_ids[label] = byte_identity(raw)

    def member(self, name):
        return frozen_member(self.block, f'{self.prefix}/{name}')

    def window(self, label, command):
        return [row for row in self.streams[label] if row['commit'] == command]


def sequence_identity(values):
    return {'count': len(values), 'sha256': sha256(canonical(values).encode()).hexdigest()}


def compare_stream(actual, original, command):
    left, right = sequence_identity(actual), sequence_identity(original)
    exact = actual == original and bool(original) and all(row['commit'] == command for row in actual)
    result = dict(actual=left, original=right, equivalent=exact)
    if not exact:
        for index in range(max(len(actual), len(original))):
            row = actual[index] if index < len(actual) else None
            expected = original[index] if index < len(original) else None
            if row != expected:
                result['first_difference'] = dict(index=index, actual=row, original=expected)
                break
    return result


def compare_command(folder, original, command, receipt):
    """Verify disk actuals. A missing file can never be treated as an empty or reference stream."""
    expected = original.receipts[command]
    result = dict(case='N3', arm=original.arm, command=command, actual=receipt, original=expected, streams={})
    for label in STREAMS:
        path = folder / (label + '.jsonl.gz')
        if not path.is_file():
            result['streams'][label] = dict(status='missing', equivalent=False)
            continue
        raw = path.read_bytes()
        comparison = compare_stream(gzip_rows(raw), original.window(label, command), command)
        result['streams'][label] = dict(status='ready', file=byte_identity(raw),
            original_full_file=original.stream_ids[label], **comparison)
    result['status'] = ('blocked' if any(row['status'] == 'missing' for row in result['streams'].values()) else
                        'passed' if receipt == expected and all(row['equivalent'] for row in result['streams'].values())
                        else 'failed')
    return result


def shared_directory():
    return Path(git('rev-parse', '--path-format=absolute', '--git-common-dir').decode().strip()) / 'tk2-evidence/v3072'


class Advancement:
    """Single writer for all historical attempt paths and worktrees of this Git repository."""
    def __init__(self, root, protocol):
        self.root = root
        self.path = root / 'advancement.jsonl'
        self.history = protocol['history']
        self.attempt = self.arm = self.producer = self.command = None
        self.invocation = None

    @contextmanager
    def locked(self):
        self.root.mkdir(parents=True, exist_ok=True)
        with (self.root / 'writer.lock').open('a') as file:
            fcntl.flock(file, fcntl.LOCK_EX)
            yield self

    def all(self):
        return rows(self.path) if self.path.exists() else []

    def append(self, phase, **values):
        row = dict(case='N3', arm=self.arm, attempt=self.attempt, command=self.command,
                   invocation=self.invocation, phase=phase, time_ns=time_ns(), producer=self.producer, **values)
        with self.path.open('a', encoding='utf8') as file:
            file.write(canonical(row) + '\n')
            file.flush()
            os.fsync(file.fileno())
        return row

    def start(self, arm, producer, retry=None):
        ledger = self.all()
        self.arm, self.producer = arm, producer
        self.invocation = str(time_ns())
        self.append('invocation', requested_retry=retry)
        try:
            require(not any(row['phase'] == 'failed' and row.get('category') == 'equivalence' for row in ledger),
                    'Historical equivalence failure closed this window')
            prior = [row for row in ledger if row['arm'] == arm and row['phase'] == 'attempt']
            entries = [row for row in ledger if row['phase'] == 'entered']
            require(arm in self.history['arms'], ('Wrong historical arm', arm))
            if retry is None:
                require(not prior, ('Historical arm already attempted', arm))
                require(sum(row['attempt'] == 1 for row in entries) + len(self.history['commands']) <=
                        self.history['normal'], 'Normal advancement cap')
                self.attempt = 1
            else:
                require(all(retry.get(key) for key in ('reason', 'revision_summary', 'failed_invocation')),
                        'A technical retry requires the exact failed attempt and revision summary')
                require(not any(row['phase'] == 'retried' for row in ledger), 'Shared technical retry already used')
                failed = [row for row in ledger if row['arm'] == arm and row['attempt'] == 1
                          and row['phase'] == 'failed' and row.get('category') == 'technical'
                          and row['invocation'] == retry['failed_invocation']]
                require(len(prior) == 1 and len(failed) == 1 and not any(
                    row['invocation'] == retry['failed_invocation'] and row['phase'] == 'completed'
                    for row in ledger), ('Technical retry has no matching failed attempt', arm))
                require(len(self.history['commands']) <= self.history['retry_arm_max'], 'Retry arm cap')
                self.attempt = 2
                self.append('retried', previous_producer=failed[0]['producer'], technical_retry=retry)
            require(len(entries) + len(self.history['commands']) <= self.history['hard'], 'Historical hard cap')
            self.append('attempt')
        except BaseException as error:
            self.append('invocation_rejected', error=str(error))
            raise

    def enter(self, command, **position):
        entries = [row for row in self.all() if row['phase'] == 'entered']
        prefix = [row['command'] for row in entries if row['invocation'] == self.invocation]
        permitted = self.history['commands']
        require(self.attempt is not None and len(entries) < self.history['hard'] and
                len(prefix) < len(permitted) and prefix + [command] == permitted[:len(prefix)+1],
                'Historical entry outside the exact ordered budget')
        self.command = command
        return self.append('entered', action=self.history['action'], before=position)


def advancement_counts(ledger):
    summary = Counter(row['phase'] for row in ledger)
    return dict(summary, by_arm={arm: dict(Counter(row['phase'] for row in ledger if row['arm'] == arm))
                                 for arm in ('P', 'D')})


def spans(records, coverage):
    """Validate identity, exact order and a complete projection of the live stack."""
    require(records and not coverage['failure'] and not coverage['spans_open'], 'Incomplete observation coverage')
    identity = tuple(coverage[key] for key in ('case', 'arm', 'command'))
    known = set(coverage['registered'])
    result, stack, counts = {}, [], Counter()
    expected_sequence = records[0]['sequence']
    previous_anchor = records[0]['legacy_anchor']
    for row in records:
        require(tuple(row[key] for key in ('case', 'arm', 'command')) == identity, 'Sidecar command or arm identity')
        require(row['sequence'] == expected_sequence and row['legacy_anchor'] >= previous_anchor,
                'Out-of-order sidecar coordinates')
        expected_sequence += 1
        previous_anchor = row['legacy_anchor']
        name, call_id, kind = row['function'], row['call_id'], row['event']
        require(name in known, ('Unregistered function', name))
        if kind == 'call':
            require(call_id == row['sequence'] and row['parent'] == (stack[-1] if stack else None),
                    ('Unmatched or out-of-order parent', call_id))
            stack.append(call_id)
            result[call_id] = dict(call=row, lines=[], children=[], exceptions=[], returned=None)
            if row['parent'] is not None:
                result[row['parent']]['children'].append(call_id)
            counts[name+':entered'] += 1
            continue
        require(bool(stack) and stack[-1] == call_id and result[call_id]['call']['function'] == name,
                ('Orphan sidecar marker', name, call_id))
        span = result[call_id]
        if kind == 'line':
            span['lines'].append(row)
        elif kind == 'exception':
            span['exceptions'].append(row)
        else:
            require(kind == 'return' and row['outcome'] in ('normal', 'exception'), ('Invalid end', row))
            span['returned'] = row
            stack.pop()
            counts[name+':'+row['outcome']] += 1
    declared = {key: val for key, val in coverage['counts'].items() if not key.endswith(':seen')}
    require(not stack and dict(counts) == declared, ('Incomplete span accounting', dict(counts), declared))
    return result


def child_spans(spans_, parent, name):
    return [spans_[key] for key in parent['children'] if spans_[key]['call']['function'] == name]


def edge_status(spans_, coverage, parent, name, *, skipped_markers=()):
    """Only a checked branch can convert an absent child into a proven non-call."""
    if not coverage or coverage['failure'] or coverage['spans_open']:
        return 'instrumentation_failed'
    if not parent or not parent['returned'] or name not in coverage['registered']:
        return 'not_observed'
    if child_spans(spans_, parent, name):
        return 'observed'
    executed = {row['line'] for row in parent['lines']}
    if parent['returned']['outcome'] == 'normal' and executed.intersection(skipped_markers):
        return 'not_called'
    return 'not_observed'
