"""Produce game-derived acceptance data from a clean checkout."""
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'source'))
from remake import family_portraits as art, history_arc as arc
from remake.session import CampaignSession

out=ROOT/'docs/verification/youzhou-kin'
folder=ROOT/'game/data'
catalogs=[path for group in ('campaigns','supplements')
          for path in json.loads((folder/group/'index.json').read_bytes())['catalogs']]
session=CampaignSession([folder/f for f in catalogs],record_journal=False)
result=dict(labels=[],opening=[],turns=[],portraits={},examples=[])
for row in session._scenario_previews():
    date=(row['year'],row['month'])
    expected='廣陽郡' if date<(221,1) else '燕國' if date<(222,3) or date>=(232,2) else '燕郡'
    preview=session.preview_city(row['id'],'yan')['city']
    label=next(r['zh'] for r in reversed(preview['history']['administrative_names']) if tuple(r['from_date'])<=date)
    assert label==expected and row['city_names']['yan']=='蓟'
    assert row['map_names']['yan']==('廣陽' if label=='廣陽郡' else label)
    assert next(c for c in row['map_cities'] if c['id']=='yan')['name']==expected
    assert session.catalogs[row['id']].map_cities['yan']['name']==expected
    assert row['city_history']['yan']['administrative_names']==preview['history']['administrative_names']
    result['labels'].append([row['id'],label,row['map_names']['yan']])
    if date==(184,2):
        opening=row
for full,player in [(False,'shu'),(True,'observer')]:
    session.command('new',dict(faction=player,full_world=full,scenario=opening['id'],seed=18402),session.revision)
    g=session.game
    v=session.view()['catalog']
    for key,owner in [('yan','han'),('fanyang','shu')]:
        c=g.state.cities[key]
        assert owner==opening['initial_owners'][key]==c.owner
        assert opening['map_names'][key]==v['map_names'][key]
        result['opening'].append(dict(map='world' if full else 'core',city=key,owner=owner,
             seat=opening['city_names'][key],map_alias=v['map_names'][key],
             ruler=g.catalog.by_id[g.state.extension['leaders'][owner]]['name'],
             roster=[g.catalog.by_id[i]['name'] for i in c.roster.officer_ids],
             basis=v['city_history'][key]['opening']['basis']))
    for _ in range(9):
        if full:
            g.command('observe_turn',{},g.revision)
        else:
            for row in arc.view(g,g.state):
                g.command('history_choice',dict(kind=row['kind'],branch='record'),g.revision)
            g.command('end_turn',{},g.revision)
            g.command('ai',dict(turn=g.state.turn),g.revision)
            if g.state.phase=='arrivals':
                g.command('arrivals',{},g.revision)
    saved=session.export_save()
    session.load_save(saved,session.revision)
    state=session.game.state
    ledger=state.extension[arc.RECEIPTS]
    for k,t in [('zhuo',1),('zoujing',4),('guangyang',7)]:
        kind=arc.kind(k)
        assert ledger[kind]==t and arc.decisions(state)[kind]=='record'
        result['turns'].append([player,kind,t,state.cities['yan'].owner])

for n in [2,3,4]:
    keys=set()
    for combo in combinations(art.REGIONS,n):
        shares={2:(512,512),3:(512,256,256),4:(256,)*4}[n]
        w=dict(zip(combo,shares))
        for gender in ('male','female'):
            face=art.descendant(w,gender,1,set())
            assert face in art.KEYS
            assert (int(face[4:])%2==1)==(gender=='male')
            keys.add(face)
    result['portraits'][n]=dict(combinations=len(list(combinations(art.REGIONS,n))),
                                 primary_faces=len(keys))
for title,weights,roll in [
    ('各半 · 一',dict(plain=512,steppe=512),0),
    ('各半 · 二',dict(plain=512,steppe=512),1),
    ('中原 75%',dict(plain=768,steppe=256),0),
    ('草原 75%',dict(plain=256,steppe=768),0),
    ('中原 87.5%',dict(plain=896,steppe=128),0),
    ('三方 · 一',dict(plain=512,steppe=256,persia=256),0),
    ('三方 · 二',dict(plain=512,india=256,funan=256),0),
    ('四方 · 一',dict(plain=256,steppe=256,persia=256,india=256),0),
    ('四方 · 二',dict(plain=256,wa=256,steppe=256,funan=256),0),
    ('四方 · 三',dict(tarim=256,wa=256,india=256,funan=256),0)]:
    result['examples'].append(dict(title=title,origin=weights,
       faces=[art.descendant(weights,gender,roll,set()) for gender in ('male','female')]))
assert len({sha256((ROOT/f'game/assets/frontier/{key}.webp').read_bytes()).digest() for key in art.KEYS})==360
(out/'verified.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(len(result['labels']),'catalogs,',len(result['turns']),'receipts,',result['portraits'])
