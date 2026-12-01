"""Recompute the V307.1 result from pinned production originals, with no game advancement."""
from argparse import ArgumentParser
from collections import Counter
import csv
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from v305_verify import read_save
from v3071_cargo import compact_item, reconcile
from v3071_credit import measure_160, reconcile_return
from v3071_inputs import PROTOCOL, ROOT, archived_analysis, canonical, check_source, load_module, old_reference, originals, read, require, rows, write
from v3071_mechanisms import classify_completion, controlled_wait, historical_waits, patch_effect_gate, verify_return
from v3071_n3 import anchor_trace, bounded_branches, sealed_summary, unique, window_rows


def csv_file(path, values, fields):
    with path.open('w', encoding='utf-8', newline='') as handle:
        matrix = csv.DictWriter(handle, fieldnames=fields, lineterminator='\n')
        matrix.writeheader()
        for row in values:
            matrix.writerow({k: canonical(row[k]) if isinstance(row.get(k), (list, dict, tuple))
                             else row.get(k) for k in fields})


def raw_task_check(track, evaluated):
    counts = Counter()
    for task in evaluated['tasks']:
        initial, target = task['initial_status'], task['identity'][4]
        original, returned = [], []
        for row in task['transitions']:
            category = classify_completion(row, initial_status=initial, original_target=target)
            if category == 'original_receipt':
                original.append(row)
            elif category == 'return_receipt':
                returned.append(row)
            if category is not None:
                counts[category] += 1
        require((original, returned) == (task['received'], task['returned']),
                ('change to legal task completion', track['case'], track['arm'], task['identity']))
    return dict(counts)


def historical(original, config):
    with TemporaryDirectory(prefix='tk2-v3071-offline-') as temp:
        archive_audit = old_reference('evaluate_v3062', Path(temp))
        prior, formatter, settings, old_protocol_hash = archived_analysis(original)
        tracks = formatter.frozen_tracks(archive_audit, read_save, ROOT, original / 'raw', settings,
                                        old_protocol_hash, 'local')
        old_windows = {case: {arm: prior.window(track, settings) for arm, track in arms.items()}
                       for case, arms in tracks.items()}
    original_window = read(original / 'summary/checks/local-window.json')
    require(canonical(old_windows) == canonical(original_window), 'old six-arm window differs from archival evaluator')
    old_gates = read(original / 'summary/checks/local-gates.json')
    new_windows, changed, bridges, counts = {}, {}, [], {}
    for case, arms in tracks.items():
        new_windows[case], changed[case], counts[case] = {}, {}, {}
        for arm, track in arms.items():
            result = old_windows[case][arm]
            counts[case][arm] = raw_task_check(track, result)
            wait, gaps = historical_waits(track, result)
            verified_zero = []
            decisions = [(task, d) for task in result['tasks'] for d in task['affected']]
            returns = []
            for task, decision in decisions:
                if decision['decision'] != 'received_here':
                    continue
                target = str(decision['unit_id'])
                expected = config['credit']['expected'].get(case, {}).get(target)
                require(expected is not None and arm == config['credit']['arm'], ('out of credit scope', case, arm, target))
                raw = original / f'raw/local/{case}/{arm}'
                start = read_save(raw / 'opening.save.json.gz')[0]
                end = read_save(raw / 'terminal.save.json.gz')[0]
                row = reconcile_return(track, start, end, task, decision, expected)
                if case == 'N3' and target == '160':
                    measure_160(track, row, config['credit']['ledger_160'])
                verified_zero.append({k: v for k, v in row.items() if k not in ('meals', 'handoff', 'handoff_posting')})
                bridges.append(row)
            for task, decision in decisions:
                if decision['decision'] in ('received_here', 'return_started'):
                    returns.append(verify_return(track, task, decision, verified_zero))
            new_windows[case][arm] = dict(result, handoff_validated=wait, verified_returns=returns,
                                          unverified_waits=gaps)
            changed[case][arm] = dict(costs=result['costs'], classifications=counts[case][arm],
                                     old_wait=len(result['handoff_validated']), new_wait=len(wait),
                                     wait_gaps=gaps, returns=returns, audit=result['audit'])
    expected = {(case, int(unit)) for case, units in config['credit']['expected'].items() for unit in units}
    require({(r['case'], r['unit']) for r in bridges} == expected and len(bridges) == len(expected), 'four credit scopes')
    require(sum(len(result['handoff_validated']) for arms in new_windows.values() for result in arms.values()) ==
            config['regression']['historical_wait_chains'], 'historical wait count')
    gates = {}
    for arm, expectation in config['regression']['comparisons'].items():
        old = prior.compare(settings, old_windows, arm)
        new = patch_effect_gate(old, new_windows, arm)
        require(canonical(old) == canonical(old_gates['comparisons'][arm]), ('old mandatory gate differs', arm))
        require(new['status'] == expectation['status'] and len(new['regressions']) == expectation['regressions'],
                ('effect gate drift', arm))
        gates[arm] = dict(old=old, new=new)
    return dict(status='passed', old_protocol_sha256=old_protocol_hash, anchor_window_equal=True,
                source=check_source(), arms=changed, gates=gates), bridges


def controlled(original, output):
    fixture_sources = ROOT / 'tools/economy-balance/fixtures/v3071'
    original_check = load_module('v307_archived_mechanism', original / 'summary/sources/check_mechanism.py')
    result = {}
    for backend, file in (('python', 'python-06.jsonl'), ('rust', 'rust-02.jsonl')):
        stream = original / 'raw/mechanism' / file
        raw = rows(stream)
        positive = unique((line for line in stream.read_bytes().splitlines(keepends=True)
                           if b'"kind":"actual_courier"' in line), 'archived actual courier line')
        require((fixture_sources / file).read_bytes() == positive, ('fixture copied bytes differ', file))
        courier = unique((r for r in raw if r['kind'] == 'actual_courier'), 'actual controlled courier')
        index = raw.index(courier)
        dispatches = [r for r in raw[:index] if r['kind'] == 'entered' and r['action'] == 'dispatch_transport']
        dispatch = dispatches[-1]
        require(dispatch['params']['target_march'] == courier['handoff']['army'] and
                dispatch['params']['target'] == courier['handoff']['city'] and
                sum(r['kind'] == 'entered' and r.get('action') == 'dispatch_transport'
                    for r in raw[max(i for i, r in enumerate(raw[:index])
                                   if r['kind'] == 'entered' and r.get('action') == 'new'):index]) == 1,
                ('controlled distinct convoy', backend))
        proof = controlled_wait(courier)
        mechanism_return = original_check.verify_returns(raw)
        result[backend] = dict(input_sha256=sha256(stream.read_bytes()).hexdigest(), source_line=index + 1,
                               fixture_sha256=sha256(positive).hexdigest(),
                               source_test='tests/test_remake_node_wait.py:102,190', dispatch=dispatch,
                               wait=proof, returns=mechanism_return)
    require(result['python']['wait'] == result['rust']['wait'] and
            result['python']['returns'] == result['rust']['returns'], 'backend evidence differs')
    write(output / 'controlled-evidence.json', result)


def confirm_diagnostic(original, path, receipt, arm, config):
    from v3071_diagnose import anchor_rows, compare_stream

    original_receipt = read(original / f'raw/local/N3/{arm}/receipt.json')
    first, last = config['n3']['diagnostic']['commands']
    require(receipt['status'] == 'passed' and receipt['advanced_through'] == last and not receipt['metadata_exclusions']
            and [row['index'] for row in receipt['compared']] == list(range(first, last + 1)), 'unsealed diagnostic')
    expected = {row['index']: row for row in original_receipt['commands']}
    for filename, field in (('events', 'ordered_events'), ('actual-meals', 'ordered_meals')):
        sealed = anchor_rows(window_rows(original, 'N3', arm, filename))
        local = 'reproduced-events.jsonl' if filename == 'events' else 'reproduced-meals.jsonl'
        for check in receipt['compared']:
            command = check['index']
            root = path / str(command)
            require(check['equivalent'] and check['actual'] == check['original'] == expected[command],
                    ('failed exact command identity', arm, command))
            reference = sealed[command]
            actual = rows(root / local) if (root / local).exists() else reference
            require(compare_stream(actual, reference) == check[field] and check[field]['equivalent'],
                    ('different diagnostic prefix', arm, command, field))


def run(output, diagnostic=None):
    output.mkdir(parents=True, exist_ok=False)
    config = read(PROTOCOL)
    with originals() as original:
        status, pairs, items, events = reconcile(original, config)
        write(output / 'n2-cargo-summary.json', status)
        write(output / 'n2-cargo-objects.json', [compact_item(it) for it in items])
        csv_file(output / 'n2-cargo-groups.csv', pairs, ('group', 'category', 'delta', 'loss', 'arms', 'members',
                                                       'incomplete', 'ambiguous', 'posting_count'))
        for row in events:
            group, = [p['group'] for p in pairs if any(m['arm'] == row['arm'] and m['id'] == row['convoy']
                                                    for m in p['members'])]
            row['group'] = group
        csv_file(output / 'n2-cargo-postings.csv', events, ('arm', 'group', 'commit', 'tick', 'sequence', 'convoy',
            'owner', 'original_identity', 'operation', 'journey', 'route', 'physical_legs', 'before', 'after',
            'reference', 'delta', 'loss', 'daily', 'weather'))
        anchor = anchor_trace(original, config)
        if diagnostic is not None:
            for arm in ('P', 'D'):
                location = diagnostic / arm
                receipts = sorted(location.glob('attempt-*/equivalence.json'))
                equivalent = [r for r in receipts if read(r)['status'] == 'passed']
                if equivalent:
                    path = equivalent[-1].parent
                    confirm_diagnostic(original, path, read(equivalent[-1]), arm, config)
                    observations = rows(path / '68/diagnostic.jsonl')
                    anchor['evidence'][arm]['diagnostic'] = sealed_summary(observations)
                    anchor['evidence'][arm]['decision'] = bounded_branches(arm, observations, anchor['evidence'][arm])
        write(output / 'n3-original-task.json', anchor)
        result, bridges = historical(original, config)
        write(output / 'six-arm-comparison.json', result)
        write(output / 'terminal-credit-bridges.json', bridges)
        controlled(original, output)
        account_path = output / 'original-endpoint-accounts.json'
        subprocess.run([sys.executable, '-B', str(original / 'summary/sources/check_accounts.py'),
                        str(ROOT), '--output', str(account_path.resolve())], check=True)
        require(canonical(read(account_path)) == canonical(read(original / 'summary/checks/soldier-and-credit-accounts.json')),
                'original endpoint credit check drift')
    print('N2', status['delta'], '| original N3 task and six-arm offline equality passed | bridges', len(bridges))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--diagnostic', type=Path)
    args = parser.parse_args()
    run(args.output, args.diagnostic)


if __name__ == '__main__':
    main()
