"""Gate the V305 matrix using the sealed fixed checks and matched preflights."""
from pathlib import Path
import csv
import json
import sys


def read(path):
    return json.loads(path.read_bytes())


def main(root):
    source=read(root/'preflight/plan.json')['source']
    fixed=read(root/'summaries/fixed/fixed-coverage.json')
    assert fixed=={arm:{'targets':89,'observed':88,'slots':23} for arm in ('B0','B1','B2')}, fixed
    for stem,count in (('controlled',2),('history',9),('fixed',15),('preflight',3)):
        rows=read(root/stem/'completed.json')
        assert len(rows)==count and all(row['source']==source for row in rows), (stem,count)
    for label in ('native','browser'):
        assert (root/'technical'/f'{label}-verified.marker').is_file(), label
    for arm in ('B0','B1','B2'):
        identity=f'{arm}-208-10-2026-211'
        measured=read(root/'preflight'/identity/'command-hashes.json')
        plain=read(root/'unobserved'/identity/'command-hashes.json')
        assert measured==plain, arm
        if arm=='B0':
            assert plain==read(root/'stable'/identity/'command-hashes.json'), arm
    for kind in ('march','convoy'):
        label=f'controlled-{kind}'
        native=read(root/'controlled'/label/'command-hashes.json')
        reference=read(root/'controlled-python'/label/'command-hashes.json')
        assert native==reference, label
    with (root/'summaries/controlled/scenario-scores.csv').open(encoding='utf-8',newline='') as file:
        control={row['id']:row for row in csv.DictReader(file)}
    assert {(key,v['road_receipt_grain'],v['road_receiver_end'],v['road_sender_returns'])
            for key,v in control.items()}=={('controlled-convoy','96','1','1'),('controlled-march','98','1','1')},control.keys()
    assert all(int(row['road_handoffs'])==1 and int(row['focus_losses'] or 0)==0 for row in control.values())
    gate=dict(source=source,G1='pass',G2='pass',ledger_preflight='pass',history='three scopes, 9 matched runs',
              comparisons=dict(observer_on_off_commands=9,stable_vs_B0_commands=3,controlled_python_vs_rust=True),
              fixed_coverage=fixed,local_technical_runs=['python','rust-python','node','wasm','pyodide','browser'],
              external_full_ci='Tracked independently on the same source')
    (root/'matrix-gate.json').write_text(json.dumps(gate,ensure_ascii=False,indent=2)+'\n')
    print('G1 local checks, G2 and read-only ledger preflight passed')


if __name__=='__main__':
    main(Path(sys.argv[1]))
