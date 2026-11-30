"""Reconcile archived local actions with their input and result hashes."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path


ATTEMPTS = (
    ('baseline-python', 'python', 'baseline', 'fixture_failed',
     'Set a per-city coord field instead of the Catalog city_coordinates. The opening loaded 70, not 108.'),
    ('baseline-python-2', 'python', 'baseline', 'fixture_failed',
     'Adjusted that same unused field for all cities. The real coordinates still did not change.'),
    ('baseline-python-3', 'python', 'baseline', 'reproduced_input_state',
     'Moved coordinates to the field read by Catalog. The compact JSON plus newline changed only the raw catalog digest.'),
    ('diagnostic-supplement', 'python', 'baseline_diagnosis', 'diagnostic_completed',
     'Checked the formal opening and active initial input before the exact-byte reproduction.'),
    ('baseline-final-format', 'python', 'baseline', 'exact_defect_reproduced',
     'Matched both prescribed hashes using the original serialization. The affected AI result was still True.'),
    ('first-candidate', 'python', 'candidate', 'fixture_failed',
     'Two tests made direct city ownership edits that failed city/civil-staff validation. Switched to legal Catalog openings.'),
    ('candidate-python', 'python', 'candidate', 'assertion_failed',
     'The reachable 306 fallback test expected True at a protected stock of 140. Its existing static bill was 242.'),
    ('candidate-rust', 'rust', 'candidate', 'assertion_failed',
     'The same threshold assertion failed with the native backend. The monetary correction itself had passed.'),
    ('precommit-python', 'python', 'final_head_bytes', 'passed',
     'Seven tests passed against the exact bytes committed to the final head.'),
    ('precommit-rust', 'rust', 'final_head_bytes', 'passed',
     'Seven tests passed against the exact bytes committed to the final head.'),
)

CORRECTIVE_REPEATS = {
    'baseline-python-2': 'baseline-python',
    'baseline-python-3': 'baseline-python-2',
    'candidate-python': 'first-candidate',
    'precommit-python': 'candidate-python',
    'precommit-rust': 'candidate-rust',
}


def fingerprint(path, root):
    return {'path': path.relative_to(root).as_posix(), 'sha256': sha256(path.read_bytes()).hexdigest()}


def tally(actions):
    counts = Counter()
    totals = Counter()
    active = None
    for row in actions:
        if row['kind'] in ('boundary', 'opening', 'preview'):
            continue
        kind = row['kind']
        key = row['process'], row['fixture'], row['action'], row['before']
        counts[kind] += 1
        totals[kind, row['action']] += 1
        counts[f'{kind}_march_days'] += row['inputs']['days'] if row['action'] == 'march_days' else 0
        if kind == 'entered':
            assert active is None, (active, key)
            active = key
        else:
            assert kind in ('committed', 'failed') and active == key, (row, active)
            if kind == 'failed' and row.get('state_preserved'):
                counts['failed_state_preserved'] += 1
            active = None
    assert active is None
    assert counts['entered'] == counts['committed'] + counts['failed']
    return (counts, {kind: {action: n for (phase, action), n in sorted(totals.items()) if phase == kind}
                     for kind in ('entered', 'committed', 'failed')})


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path, help='Path of validation/v3063.')
    args = parser.parse_args()
    root = args.archive
    folder = root/'raw/mechanism'
    out = root/'summary/checks'
    attempts = []
    totals = Counter()
    commits_by_action = Counter()
    pass_boundaries = {}
    for base, backend, evidence, result, description in ATTEMPTS:
        trace = folder/(base+('' if base == 'diagnostic-supplement' else '-actions')+'.jsonl')
        rows = [json.loads(line) for line in trace.read_text().splitlines()]
        counts, breakdown = tally(rows)
        totals.update(counts)
        commits_by_action.update(breakdown['committed'])
        output = [fingerprint(p,root) for suffix in ('log','json','stderr')
                  if (p := folder/(base+'.'+suffix)).exists()]
        attempts.append({'id':base,'backend':backend,'evidence':evidence,'result':result,
                         'note':description,'trace':fingerprint(trace,root),'outputs':output,
                         'commands':breakdown,'counts':dict(counts)})
        if base in CORRECTIVE_REPEATS:
            attempts[-1]['corrects_attempt'] = CORRECTIVE_REPEATS[base]
        elif base == 'baseline-final-format':
            attempts[-1]['repeats_for_exact_serialization'] = 'baseline-python-3'
        if evidence == 'final_head_bytes':
            pass_boundaries[backend] = [{k:v for k,v in r.items() if k != 'process'}
                                        for r in rows if r['kind'] == 'boundary']
    assert pass_boundaries['python'] == pass_boundaries['rust']
    before = json.loads((folder/'baseline-final-format.json').read_bytes())
    after = [v for v in pass_boundaries['python'] if v['name'] == 'M1']
    assert [r['ai'] for r in before['arms']] == [True,True,True,False]
    assert [r['ai'] for r in after] == [True,False,True,False]
    for old,new in zip(before['arms'],after):
        keys = ('api','units','divisor','current_weights','after_first_leg','relief','actual_day','actual_book','motion')
        assert all(old[k]==new[k] for k in keys), (old,new)
    summary = {
        'version':'3.0.6.3',
        'frozen_scope':{'max_local_attempts':24,'new_historical_or_natural_advances':0},
        'counts':{'attempts':len(attempts),
                  'unsuccessful_fixture_or_assertion_attempts':sum(r['result'].endswith('_failed') for r in attempts),
                  'corrective_repeats_after_failure':sum('corrects_attempt' in row for row in attempts),
                  'additional_baseline_serialization_repeats':sum('repeats_for_exact_serialization' in row for row in attempts),
                  'actions':dict(totals),'committed_by_action':dict(commits_by_action),
                  'game_action_failures':totals['failed'],'observed_rollbacks':0},
        'scope':('Actions are instrumented only in these dedicated M1/M2 runs. Broader compatibility suites, '
                 'offline evidence checks and GitHub workflows are recorded separately with actual IDs and logs. '
                 'An advance batch may contain multiple fixed-weather march days. An assertion or fixture failure '
                 'outside an entered action is distinct from a failed production command.'),
        'attempts':attempts,
    }
    assert len(attempts) <= summary['frozen_scope']['max_local_attempts']
    assert set(CORRECTIVE_REPEATS.values()) == {r['id'] for r in attempts if r['result'].endswith('_failed')}
    assert all(t in ('python','rust') for t in pass_boundaries)
    assert summary['counts']['game_action_failures'] == 0
    (out/'controlled-execution.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    result = {'baseline':before,'final_local_backend_boundary_equivalence':True,'current_boundaries':pass_boundaries['python']}
    (out/'mechanism-boundaries.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(summary['counts'],indent=2))


if __name__ == '__main__':
    main()
