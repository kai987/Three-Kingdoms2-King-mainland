"""Paired opening and month-end observations using the game's public commands."""
import csv
import json
from collections import defaultdict
from pathlib import Path
import sys
import time
from remake import city_development, diplomacy, domestic, tactical_ai, treasures
from remake.session import CampaignSession

root = Path('game/data')
out = Path('build/m547')
rules = json.loads(Path('tools/map-547/rules.json').read_text())
cases = [root/item for folder in ('campaigns', 'supplements')
         for item in json.loads((root/folder/'index.json').read_text())['catalogs']]
assert len(cases) == len(set(cases)) == 30
with open('docs/verification/map-547/review.tsv') as f:
    cohort = {r['id'] for r in csv.DictReader(f, delimiter='\t') if r['group'][0]=='A'}


def snapshot(game):
    state = game.state
    members, cities = defaultdict(list), defaultdict(list)
    for person in state.officers.values():
        if person.alive:
            members[person.faction_id].append(person)
    for city in state.cities.values():
        cities[city.owner].append(city)
    dev = state.extension['city_development']['cities']
    away = game._march_ids(state)
    results = {}
    for key, faction in game.catalog.factions.items():
        if key == 'neutral':
            continue
        towns, officers = cities[key], members[key]
        appointments = domestic.appointments(state, key)
        def official(field):
            o = state.officers.get(appointments.get(field))
            return o.person_id if o else ''
        def best(values):
            return max(values, default=0)
        def chances(o):
            p = o.profile
            return (p.intellect, p.virtue, p.politics)
        row = dict(name=faction['name'], count=len(towns), members=len(officers),
                   affected=sorted(o.person_id for o in officers if o.person_id in cohort),
                   troops=sum(o.troops for o in officers), reserves=sum(c.reserves for c in towns),
                   gold=sum(c.gold for c in towns), grain=sum(c.grain for c in towns),
                   land=sum(dev[c.id]['land'] for c in towns), industry=sum(dev[c.id]['industry'] for c in towns),
                   civil=official('civil'), military=official('military'),
                   topLand=best(city_development.development_skill(o.profile,'land') for o in officers),
                   topTrade=best(city_development.development_skill(o.profile,'industry') for o in officers),
                   topGift=best(diplomacy.gift_chance(state,50,*chances(o)) for o in officers),
                   topPact=best(diplomacy.alliance_chance(50,*chances(o)) for o in officers),
                   tactical=sum(tactical_ai.maximum_tactic(o)>=7 for o in officers),
                   governors={c.id:treasures.current_governor(game,state,c,away=away) for c in towns})
        results[key] = row
    return dict(date=[state.year,state.month,state.day], turn=state.turn, phase=state.phase,
                owners={c.id:c.owner for c in state.cities.values()}, factions=results,
                relations=state.extension['diplomacy']['relations'].copy(), draws=state.rng.draws,
                distribution={o.person_id:[o.faction_id,o.troops] for o in state.officers.values() if o.alive})


def run(label, path, full, seed, turns):
    mark = time.monotonic()
    mode = 'world' if full else 'regional'
    session = CampaignSession([path],record_journal=False)
    session.command('new',dict(faction='observer',full_world=full,seed=seed,difficulty='normal',
                               lifespan='historical',**rules),0)
    game = session.game
    assert diplomacy.modern(game.state)
    data = [snapshot(game)]
    if label=='before' and seed==2026:
        (out/'saves').mkdir(exist_ok=True)
        (out/'saves'/f'{path.stem}-{mode}.json').write_text(json.dumps(session.export_save(compact=True)))
    for i in range(turns):
        if game.state.phase=='finished':
            break
        turn = game.state.turn
        session.command('observe_turn',{},session.revision)
        assert game.state.turn==turn+1 or game.state.phase=='finished'
        if (i+1)%3==0 or game.state.phase=='finished' or i+1==turns:
            data.append(snapshot(game))
    dest = out/label
    dest.mkdir(exist_ok=True)
    (dest/f'{path.stem}-{mode}-{seed}.json').write_text(json.dumps(data,ensure_ascii=False,sort_keys=True))
    print(path.stem,mode,seed,data[-1]['date'],data[-1]['phase'],round(time.monotonic()-mark,2),flush=True)


if __name__=='__main__':
    for path in cases:
        if sys.argv[2:]==['--follow-up']:
            world = path.stem in ('194-06','212-12','215-08')
            if world or path.stem in ('202-06','207-09','209-06','212-06','219-07'):
                for seed in (2027,2028):
                    run(sys.argv[1],path,world,seed,6)
            continue
        if len(sys.argv)>2 and path.stem not in sys.argv[2:]:
            continue
        for full in (False,True):
            run(sys.argv[1],path,full,2026,6)
