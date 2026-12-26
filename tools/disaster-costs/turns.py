"""Short paired observer replays on actual browser rule sets with native commands."""
from contextlib import ExitStack
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from area import ROOT
from remake import city_development, facilities
from remake.session import CampaignSession


def defaults(world):
    code = """const src=require('fs').readFileSync('game/app.js','utf8');
    eval(src.slice(src.indexOf('function newCampaignRules'),src.indexOf('function expandedPreview'))+
         ';console.log(JSON.stringify(newCampaignRules('+process.argv[1]+')));');"""
    return json.loads(subprocess.check_output(['node','-e',code,json.dumps(world)],cwd=ROOT))


def run(date, seed, world, modern, summary, ledger):
    opts = defaults(world)
    if not modern:
        del opts['disaster_cost_version']
    session = CampaignSession([ROOT/'game/data/campaigns'/(date+'.json')],record_journal=False)
    session.command('new',dict(faction='observer',seed=seed,full_world=world,**opts),0)
    records = []

    def track(fn, action):
        def wrapper(game,state,payload,owner,**kwargs):
            key = payload['city']
            city = state.cities[key]
            district = state.extension['city_development']['cities'][key]
            tracked = action!='restore' or (payload['kind']=='develop_land' and
                                            district['land'] < district['baseline']['land'])
            old_gold, old_grain = city.gold, city.grain
            receipt = fn(game,state,payload,owner,**kwargs)
            if tracked:
                assert receipt['gold'] == old_gold-city.gold > 0 and city.gold >= 0
                assert old_grain-city.grain == receipt.get('people',0)
                records.append((action, receipt['gold']))
                ledger.writerow([date,int(modern),state.turn,action,key,payload['actor'],old_gold,
                                 city.gold,receipt['gold'],old_grain-city.grain])
            return receipt
        return wrapper

    with ExitStack() as stack:
        for module,name,action in ((facilities,'prevent','prepare'),(facilities,'relieve_city','relieve'),
                                   (city_development,'execute','restore')):
            stack.enter_context(patch.object(module,name,track(getattr(module,name),action)))
        for turn in range(1,4):
            records.clear()
            session.command('observe_turn',{},session.revision)
            state = session.game.state
            assert state.turn==turn+1 and state.completed_ai_turns==list(range(1,turn+1))
            cities = list(state.cities.values())
            assert all(min(c.gold,c.grain)>=0 for c in cities)
            saved = session.export_save(compact=True)
            session.load_save(saved,session.revision)
            assert saved == session.export_save(compact=True)
            digest = sha256(json.dumps(saved,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            row = [date,seed,int(modern),turn,len(cities),sum(c.gold for c in cities),sum(c.grain for c in cities),
                   len(records),sum(paid for _,paid in records),state.rng.draws,digest]
            print(*row[:-1],flush=True)
            summary.writerow(row)


if __name__=='__main__':
    target = Path(sys.argv[1])
    target.mkdir(parents=True,exist_ok=True)
    with (target/'turns.tsv').open('w',newline='') as a, (target/'receipts.tsv').open('w',newline='') as b:
        summary, ledger = [csv.writer(f,delimiter='\t',lineterminator='\n') for f in (a,b)]
        summary.writerow('date seed version turn cities gold grain transactions paid draws save_sha256'.split())
        ledger.writerow('date version turn action city actor before after paid grain'.split())
        for date,seed,world in (('190-01',63996,False),('208-10',20810,True)):
            for modern in (False,True):
                run(date,seed,world,modern,summary,ledger)
