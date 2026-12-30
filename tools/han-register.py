"""Audit each opening separately from the economic trial."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json,runpy
from remake.session import CampaignSession
from remake import historical_women as h

review=runpy.run_path('tools/han-review.py')
data=Path('game/data')


def check(job):
    file,world=job
    s=CampaignSession([data/file],record_journal=False)
    opts=dict(review['config'],seed=2026,full_world=world,historical_women=True)
    s.command('new',opts,0)
    cat=s.game.catalog
    people=s.view()['catalog']['library']
    added=[p for p in people if p['person_id'] in h.IDS]
    assert len(added)==24 and {p['id'] for p in added}==set(range(1248,1272))
    assert len(cat.women)==review['plan']['requirements']['women'][world],(file,len(cat.women))
    base=s.catalogs[cat.data['id']]
    base=s.surveyed_catalog(s.world_catalog(base) if world else base)
    assert cat.ids.keys()-base.ids.keys()==h.IDS and len(cat.ids)==len(base.ids)+24
    assert all(cat.ids[pid]==n for pid,n in base.ids.items())
    year=s.game.state.year
    for p in added:
        assert p['debut']==p['birth']+13 and p['service']==p['birth']+15
        assert not p['alive'] or year>=p['debut']
        assert p['ability_source']['source_urls']
        assert cat.data['appearance_locations'][p['person_id']] in s.game.state.cities
        assert Path('game/assets/officers',p['person_id']+'.webp').exists()
    save=s.export_save(compact=True)
    s.load_save(save,s.revision)
    assert s.export_save(compact=True)==save
    return dict(file=file,full=world,people=len(cat.ids),women=len(cat.women),
                live=[p['id'] for p in added if p['alive']],
                states=[p['year_state'] for p in added],sha256=s.export_save()['checksum'])


if __name__=='__main__':
    jobs=[(f,w) for sub in ('campaigns','supplements')
          for f in json.loads((data/sub/'index.json').read_text())['catalogs'] for w in (False,True)]
    assert len(jobs)==review['plan']['requirements']['catalogs']
    with ProcessPoolExecutor(3) as pool,(review['D']/'register.jsonl').open('w') as out:
        for row in pool.map(check,jobs):
            print(json.dumps(row,separators=(',',':')),file=out,flush=True)
            print(row['file'],row['full'],row['live'],flush=True)
