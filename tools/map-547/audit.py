"""Cross-check all live profiles, legacy saves and ability-dependent formulas."""
import csv
import json
from collections import Counter
from types import SimpleNamespace as NS
from pathlib import Path

from remake import city_development, diplomacy, domestic, facilities, tactical_ai
from remake.campaign_expansion import TACTICS
from remake.officers import OfficerProfile
from observe import CampaignSession, cases, cohort, out, rules

docs = Path('docs/verification/map-547')
fields = ('leadership','martial_strength','intellect','politics','charisma')
with (docs/'review.tsv').open() as f:
    votes = list(csv.DictReader(f, delimiter='\t'))
assert len(votes) == len({r['id'] for r in votes}) == 72
sources = {r['person_id']:r['stats'] for kind in ('san14-abilities','san14-dlc-abilities')
           for r in json.loads(Path('game/config/references',kind+'.json').read_text())['abilities']}
assert len(sources)==1004
expected = {pid:dict(stats) for pid,stats in sources.items()}
for r in votes:
    assert list(map(int,r['original'].split()))==list(sources[r['id']][k] for k in fields)
    if r['id'] in cohort:
        expected[r['id']] = dict(zip(fields,map(int,r['reviewed'].split()),strict=True))
assert len(cohort)==36
assert sum(expected[pid][key]!=val for pid,d in sources.items() for key,val in d.items())==43


def table(name, rows):
    with (docs/name).open('w') as stream:
        csv.writer(stream, delimiter='\t',lineterminator='\n').writerows(rows)


def effects(game, ident, p):
    """Hold the city, work status, experience, and relations fixed."""
    state=game.state
    i,v,g=p.intellect,p.virtue,p.politics
    person=NS(runtime_id=ident,profile=p,person_id=game.catalog.by_id[ident]['person_id'])
    for tier in range(8):
        person.tier=tier
        maxid=tactical_ai.maximum_tactic(person)
        assert maxid==1+2*sum(i>=k for k in [40,60,75,85])
    study=facilities._study_quote(game,state,person)
    quote=[study[k] for k in ('gold','after_min','after_max')] if study else []
    assert quote==([30,i+5,i+9] if i<=30 else [20,i+8,i+12] if i<=60 else [10,i+6,min(89,i+10)] if i<=79 else [])
    skills=[city_development.development_skill(p,k) for k in ('land','industry')]
    assert skills==[(3*g+i+2)//4,(3*i+g+2)//4]
    # Full duty over one complete cycle of the staggered work schedule.
    city=NS(id='probe',grain=0)
    probe=NS(extension={'city_development':{'cities':{'probe':dict(land=1,industry=1)}},
                        'domestic':{'cities':{'probe':dict(last_work_turn=0)}},'officer_actions':{}})
    total=Counter()
    for t in range(1,601):
        probe.turn=t
        total.update(domestic.civil_turn(game,probe,city,person,dict(grain=3000),{}))
    assert total==dict(land=2*g,industry=(3*i+g)//4,grain=600*g)
    units = domestic._civil_income_units(i) * 6
    bonus = domestic._income_bonus(dict(gold=10000,grain=10000),units)
    rate = 500*i//59 if i<60 else 100*(i-55) if i<95 else 4000+250*(i-95)
    assert bonus==dict(gold=rate,grain=rate)
    w=i+v+2*g
    for rel in range(201):
        assert diplomacy.alliance_chance(rel,i,v,g)==(0 if rel<50 else min(100,14+(rel-50)//2+w//5))
        assert diplomacy.gift_chance(state,rel,i,v,g)==min(100,34+rel//3+w//8)
    gain=diplomacy.gift_gain('gold',100,i,v,state=state,politics=g)
    return [maxid,('/'.join(map(str,quote)) or '-'),*skills,total['land'],total['industry'],g,
            diplomacy.gift_chance(state,50,i,v,g),diplomacy.alliance_chance(50,i,v,g),gain,rate]


def individual(game):
    names=('tactic','school(gold/min/max)','agriculture','commerce','land_per_600','trade_per_600',
           'grain_per_3000','gift_pct','pact_pct','gold100_gain','monthly_per_10000')
    result=[['id','name',*names,'new_tactics']]
    crossed=[]
    for v in votes:
        if v['id'] not in cohort:
            continue
        ident=game.catalog.ids[v['id']]
        old=OfficerProfile.from_catalog(game.catalog.by_id[ident]['profile'])
        new=game.catalog.profiles[ident]
        a,b=effects(game,ident,old),effects(game,ident,new)
        if a[0]!=b[0]:
            crossed.append(v['name'])
        result.append([v['id'],v['name'],*[str(x)+'→'+str(y) if x!=y else str(x) for x,y in zip(a,b)],
                       '、'.join(x[0] for x in TACTICS[a[0]+1:b[0]+1]) or '-'])
    assert crossed==['张郃','张飞','曹仁','皇甫嵩','夏侯渊','杨洪','蹋顿','田畴']
    table('effects.tsv',result)
    print('Tactic shifts',crossed,flush=True)


def audit():
    rows=[['scenario','mode','verified','live','reviewed_live','unmatched','upgraded_save']]
    missing=set()
    for path in cases:
        for full in (False, True):
            mode='world' if full else 'regional'
            session=CampaignSession([path],record_journal=False)
            view=session.command('new',dict(faction='observer',seed=2026,full_world=full,**rules),0)
            game=session.game
            if len(rows)==1:
                individual(game)
            cat=game.catalog
            lib={r['person_id']:r for r in view['catalog']['library']}
            assert len(lib)==len(cat.by_id)
            found=active=reviewed=0
            for pid,ident in cat.ids.items():
                raw=cat.by_id[ident]['profile']
                p=cat.profiles[ident]
                if pid not in sources:
                    assert not p.reviewed and p==OfficerProfile.from_catalog(raw)
                    missing.add((pid,cat.by_id[ident]['name']))
                    continue
                assert raw['source_stats']==sources[pid]==p.source_stats
                assert (pid in cohort)==('review_547' in lib[pid])
                assert p.virtue==lib[pid]['virtue']==expected[pid]['charisma']
                found+=1
                for k,val in expected[pid].items():
                    assert getattr(p,k)==lib[pid]['martial' if k=='martial_strength' else k]==val,(pid,k)
                if ident in game.state.officers:
                    active+=1
                    reviewed+=pid in cohort
                    wire=view['game']['officers'][str(ident)]['profile']
                    assert all(wire[k]==val for k,val in expected[pid].items())
            assert found==1004
            # Load the *actual* unedited opening including its original appointments.
            save=json.loads((out/'saves'/f'{path.stem}-{mode}.json').read_text())
            session.load_save(save,session.revision)
            assert session.game.state.rng==game.state.rng
            for ident,o in session.game.state.officers.items():
                assert o.profile==game.state.officers[ident].profile
            compact=session.export_save(compact=True)
            session.load_save(compact,session.revision)
            assert session.export_save(compact=True)==compact
            rows.append([path.stem,mode,found,active,reviewed,len(lib)-found,'ok'])
            print(*rows[-1],flush=True)
    table('openings.tsv',rows)
    table('unmatched.tsv',[['id','name'],*sorted(missing)])
    print('Opening totals',len(rows)-1,*[sum(r[k] for r in rows[1:]) for k in [2,3,4]],'unmatched ids',len(missing))


if __name__=='__main__':
    audit()
