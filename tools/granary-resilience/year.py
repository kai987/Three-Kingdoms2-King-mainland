"""A paired winter extension. Confirm the common prefix against the short run."""
import json
from observe import OUT, run

short = json.loads((OUT/'observed.json').read_text())
results = []
for v in (1, 2):
    row = dict(case='234-02', seed=18402, version=v, turns=[], stop='incomplete')
    results.append(row)
    try:
        run(row['case'], row['seed'], v, row, 36)
        prior, = [r for r in short if all(r[k] == row[k] for k in ('case', 'seed', 'version'))]
        assert row['turns'][:12] == prior['turns']
    except Exception as error:
        row['stop'] = repr(error)
        raise
    finally:
        (OUT/'cycle.json').write_text(json.dumps(results, indent=2)+'\n')
        print(v, len(row['turns']), row['stop'], flush=True)
