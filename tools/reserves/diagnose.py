"""Replay the flagged games and inventory fiscal constraints at payroll."""
from pathlib import Path
import sys
import gzip
import json

sys.path.insert(0,'tools/tax-long')
import run
from remake import fiscal, payroll, city_economy, strategic_granary

record = []
original = fiscal.in_kind


def trace(game,state):
    original(game,state)
    garrison = city_economy.garrison_grain(game,state)
    with strategic_granary.quote_commitments(state):
        for k,c in state.cities.items():
            if c.owner=='neutral':
                continue
            row=state.extension['taxation']['cities'][k]
            due=payroll.monthly_due(state,c)
            town=city_economy.town_level(game,state,k)
            people=state.extension['city_development']['cities'][k]['population']
            mouth=city_economy.civilian_grain(people,town,state=state)+garrison.get(k,0)
            extra=fiscal.commitments(state,c)
            bill=row.get('settlement',{})
            entry = [state.turn,c.owner,k,c.gold,c.grain,due['gold'],due['grain'],row['stipend'].get('gold',0),
              strategic_granary.available(state,c),mouth,extra[0],extra[1],bool(row['debt'] or row['hungry'] or
              (row['history'] and row['history'][-1]['hungry'])),len(c.roster.officer_ids),
              bill.get('paid',0),bill.get('covered',0),bill.get('issued',0),row['stipend'].get('grain',0)]
            record.append(entry if version==2 else entry[:14])


if __name__=='__main__':
    version = int(sys.argv[1])
    assert version in (1,2)
    seed,key=sys.argv[2].split('/')
    fiscal.in_kind=trace
    run.PLAN['options'].update(seed=int(seed),fiscal_balance=version)
    run.OUT=Path('build/reserves')/('diagnosis' if version==1 else 'followup')/seed
    path=Path('game/data')/('campaigns' if key!='279-11' else 'supplements')/(key+'.json')
    assert not run.run(5,path)
    filename=Path('5')/(key+'.json.gz')
    src=Path('docs/verification/fiscal/raw/candidate')/seed
    if version==2:
        src=Path('build/reserves/raw/final')/seed
    new,old=[json.loads(gzip.decompress((folder/filename).read_bytes())) for folder in (run.OUT,src)]
    same=new['save']==old['save']
    assert new['rows']==old['rows'] and len(new['rows'])==181
    print('same save',seed,key,same,flush=True)
    blob=dict(save=new['save'],control=old['save'],fields='turn owner city gold grain goldDue grainDue credit free mouth workGold workGrain hardship roster paid covered issued inKindGrain'.split()[:len(record[0])],rows=record)
    (run.OUT/(key+'.json.gz')).write_bytes(gzip.compress(json.dumps(blob,separators=(',',':')).encode(),mtime=0))
    assert same, 'Save mismatch'
    print('verified',seed,key,len(record))
