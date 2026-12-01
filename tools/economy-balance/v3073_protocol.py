"""V3073 inputs and budgets. Importing this module never runs the engine."""
from collections import Counter
from contextlib import contextmanager
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
from time import time_ns

from v3073_bindings import CONTRACT, ROOT, git, read


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def identity(raw):
    return dict(bytes=len(raw), sha256=sha256(raw).hexdigest())


def file_identity(path):
    return identity(Path(path).read_bytes())


def config():
    protocol = read(CONTRACT / 'protocol.json')
    require(protocol['schema'] == 'tk2-v3073-evidence/1', 'Unknown V3073 protocol')
    paths = {key: CONTRACT / (key + '.json') for key in ('inputs', 'bindings')}
    for key, path in paths.items():
        require(file_identity(path)['sha256'] == protocol[key+'_sha256'], ('Frozen document changed', key))
    return protocol, read(paths['inputs']), read(paths['bindings'])


def legacy_binding():
    _, _, binding = config()
    prior = ROOT / 'docs/domestic-transfer-attribution-v3072/protocol.json'
    require(file_identity(prior)['sha256'] == binding['legacy_protocol_sha256'], 'Legacy protocol changed')
    return dict(read(prior), observers=binding['observers']), binding['legacy_mapping']


def shared_directory():
    return Path(git('rev-parse', '--path-format=absolute', '--git-common-dir').decode().strip()) / 'tk2-evidence/v3073'


def read_rows(path):
    return [json.loads(row) for row in path.read_bytes().splitlines()] if path.exists() else []


@contextmanager
def exclusive(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def controlled_event(kind, label, **detail):
    """Every local controlled execution uses the same append-only counters."""
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        return  # GitHub's regular test matrix has its own independent execution.
    root = shared_directory()
    path = root / 'controlled.jsonl'
    protocol, _, _ = config()
    limits = {'runner': protocol['controlled']['local_runners_max'],
              'entered': protocol['controlled']['local_entered_max']}
    with exclusive(root / 'controlled.lock'):
        totals = Counter(row['kind'] for row in read_rows(path))
        require(kind not in limits or totals[kind] < limits[kind], ('Local controlled cap', kind, totals[kind]))
        with path.open('a', encoding='utf8') as stream:
            stream.write(json.dumps(dict(kind=kind, label=label, pid=os.getpid(), at=time_ns(), **detail),
                                    ensure_ascii=False, sort_keys=True) + '\n')
            stream.flush()
            os.fsync(stream.fileno())
