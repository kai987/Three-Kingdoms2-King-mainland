"""Compare real campaigns for the neutral policy, independent interpreters per stage."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path('docs/verification/tax-stages')
PLAN = json.loads((ROOT/'plan.json').read_text())
OUT = Path('build/tax-stages')


def digest(session):
    state = session.game.to_dict()
    state['extension'].pop('taxation',None)
    return sha256(json.dumps(state, sort_keys=True, separators=(',',':')).encode()).hexdigest()


def run(stage):
    from remake.session import CampaignSession
    trial = json.loads(Path(PLAN['stage12']).read_text())
    options = json.loads(Path(trial['rules']).read_text()) | trial['options'] | trial['change']
    if stage:
        options.update(taxation=stage)
    paths = sorted(Path('game/data/campaigns').glob('[0-9]*.json'))+[Path('game/data/supplements/279-11.json')]
    assert len(paths)==PLAN['openings']
    starts, turns = {}, {}
    for p in paths:
        ss = CampaignSession([p],record_journal=False)
        for world in PLAN['maps']:
            v = ss.command('new',dict(options,full_world=world,disaster_rules_version=20 if world else 19),ss.revision)
            key = p.stem+'-'+str(int(world))
            rows = v['catalog']['city_development']['cities']
            cities = {k:[c.gold,c.grain,rows[k]['income']['gold'],v['catalog']['city_food'][k]['grain']]
                      for k,c in ss.game.state.cities.items() if c.owner!='neutral'}
            assert ('taxation' in ss.game.state.extension)==bool(stage)
            starts[key] = [digest(ss), cities]
        if p.stem in PLAN['windows']:
            for i in range(PLAN['windows'][p.stem]):
                ss.command('observe_turn',{},ss.revision)
                s = ss.game.state
                assert all(min(c.gold,c.grain)>=0 for c in s.cities.values())
                turns[p.stem+'/'+str(i+1)] = [digest(ss),sum(c.gold for c in s.cities.values()),sum(c.grain for c in s.cities.values())]
            saved = ss.export_save(compact=True)
            ss.view()
            assert saved==ss.export_save(compact=True)
            ss.load_save(saved,ss.revision)
            assert saved==ss.export_save(compact=True)
        print(stage,p.stem,flush=True)
    (OUT/f'stage{stage}.json').write_text(json.dumps(dict(starts=starts,turns=turns),sort_keys=True,separators=(',',':'))+'\n')


def check(path):
    control = json.loads((path/'stage0.json').read_text())
    assert len(control['starts'])==2*PLAN['openings'] and len(control['turns'])==sum(PLAN['windows'].values())
    for stage in PLAN['stages'][1:]:
        trial = json.loads((path/f'stage{stage}.json').read_text())
        for part in control:
            a,b=control[part],trial[part]
            bad=sorted(k for k in set(a)|set(b) if a.get(k)!=b.get(k))
            print(stage,part,len(a),'differences',bad)
            assert not bad
        print(stage,'matching owned city records',sum(len(row[1]) for row in trial['starts'].values()))


if __name__=='__main__':
    arg=sys.argv[1]
    if arg.isdigit():
        run(int(arg))
    else:
        check(Path(arg))
