"""From project root with PYTHONPATH=source:tests:tools/economy-balance."""
import json,runpy,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from remake.session import CampaignSession
from remake.han_administration import PREFECTURES
D=Path('docs/verification/han-autonomy')
plan=json.loads((D/'plan.json').read_text())
config=runpy.run_path("tools/historic-roads/verify.py")['options']
def sample(job):
 seed,world,mode=job
 s=CampaignSession([Path('game/data')/plan['scenario']],record_journal=False)
 options=dict(config,seed=seed,full_world=world)
 if mode=='trial':options.update(han_autonomy=True)
 s.command('new',options,0)
 def capture():
  st=s.game.state
  return {k:[c.gold,c.grain,*[st.extension['city_development']['cities'][k][x] for x in ('population','governance','land','industry','cropland')],st.extension['facilities']['cities'][k]['preparedness']] for k,c in st.cities.items() if k in PREFECTURES and c.owner=='neutral'}
 first=capture()
 assert len(first)==plan['requirements']['opening_cities'][world]
 turns=[]
 for n in range(plan['turns']):
  s.command('observe_turn',{},s.revision)
  turns.append(capture())
 end=turns[-1]
 kept=sorted(first.keys()&end.keys())
 save=s.export_save(compact=True)
 s.load_save(save,s.revision)
 assert s.export_save(compact=True)==save
 return dict(seed=seed,full=world,first=first,turns=turns,kept=len(kept),changed=[sum(end[k][i]!=first[k][i] for k in kept) for i in range(8)],checksum=s.export_save()['checksum'])
if __name__=='__main__':
 mode=sys.argv[1]
 assert mode in ('base','trial','check-base')
 target=D/(mode+'.jsonl') if mode!='check-base' else Path('build/han-autonomy/check-base.jsonl')
 jobs=[(seed,world,mode) for seed in plan['seeds'] for world in [False,True]]
 with ProcessPoolExecutor(3) as ex, target.open('w') as out:
  for row in ex.map(sample,jobs):
   print(row['seed'],row['full'],row['kept'],row['changed'],flush=True)
   print(json.dumps(row,separators=(',',':')),file=out,flush=True)
 if mode=='check-base':
  assert target.read_bytes()==(D/'base.jsonl').read_bytes()
  print('Baseline reproduced exactly')
