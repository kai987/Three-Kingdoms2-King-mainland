"""Check the full paired sample before computing differences from the fixed control."""
import csv
import json
from pathlib import Path
import statistics
import sys

root = Path(sys.argv[1] if len(sys.argv)>1 else 'build/food-stages')
plan = json.loads(Path('docs/verification/food-stages/plan.json').read_text())


def records(name):
    with (root / (name+'.tsv')).open() as f:
        for row in csv.DictReader(f,delimiter='\t'):
            yield {k:v if k in ('opening','scenario') else int(v) for k,v in row.items()}


def index(name):
    rows = list(records(name))
    result = {(r['scenario'],r['world']):r for r in rows}
    assert len(rows)==len(result)==plan['checks']['openingPairs']*2
    return result


before = index('baseline')
after = index('openings')
assert before.keys()==after.keys()
for key,ref in before.items():
    row = after[key]
    assert all(row[k]==v for k,v in ref.items())
    assert row['error']==row['unpaired']==0
    assert row['grain']+row['meat']+row['fish']==row['normal']
print('openings',len(after),*(f'{k}={sum(r[k] for r in after.values())}' for k in
                               ('owned','normal','grain','meat','fish','error','unpaired')))

data = list(records('control-final'))+list(records('stages'))
turns = {(r['opening'],r['stage'],r['turn']):r for r in data}
expected = {(date,stage,t) for date,n in plan['windows'].items()
            for stage in plan['variants'] for t in range(2,n+2)}
assert len(data)==len(turns) and turns.keys()==expected
for row in data:
    assert all(v>=0 for k,v in row.items() if k!='opening')
print('turns',len(data),'unpaired=0')
print('opening stage end_grain delta_pct held waste extra_animals salt fishery_levels field_rations '
      'gap_city_turns deficit max_fleets max_open_shipments median_ms')
for date,n in plan['windows'].items():
    control = turns[date,0,n+1]['grain']
    for stage in plan['variants']:
        rows = [turns[date,stage,t] for t in range(2,n+2)]
        r = rows[-1]
        print(date,stage,r['grain'],round((r['grain']/control-1)*100,2),r['meat']+r['fish'],
              r['waste'],r['extra_animals'],r['salt'],r['fishery_levels'],r['field_rations'],
              sum(x['gap_cities'] for x in rows),sum(x['deficit'] for x in rows),
              max(x['fleets'] for x in rows),max(x['shipments'] for x in rows),
              statistics.median(x['ms'] for x in rows))
