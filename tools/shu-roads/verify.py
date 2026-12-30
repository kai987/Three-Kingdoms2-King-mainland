"""Verify published openings, named roads and settlement data against actual catalogues."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, 'source')
from remake import city_development, shu_roads, world_campaign as world
from remake.campaign import Catalog
from remake.frontier_openings import OPENINGS, SEATS
from remake.map_presentation import city_names
from remake.session import CampaignSession

OUT = Path('docs/verification/frontier-seats')
DATA = Path('game/data')
BASE = '0825e9a4bb6f70451931570af4d4676f01227d39'
SEED = 2026
PAIRS = [('hanzhong','jiameng'), ('jiameng','zitong'), ('zitong','fuxian'),
         ('fuxian','guanghan'), ('guanghan','shujun'), ('hanzhong','wudu'), ('wudu','fufeng')]


def sha(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def write(name, text):
    if '--write' in sys.argv:
        (OUT/name).write_text(text)
    else:
        assert (OUT/name).read_text()==text, name


def inspect(file, owners, sources):
    session = CampaignSession([DATA/file], record_journal=False)
    core = session.game.catalog
    before = Catalog(DATA/file, playable=True, previous_roads=True)
    old = world.expand(core, session._world_pack, legacy=13)
    new = session.world_catalog(core)
    assert old.sha256 == world.identity(before.sha256, 13)
    for base in (core,new):
        routes = session.surveyed_catalog(base).data['travel_routes']
        assert sum(r['id']==shu_roads.ROAD for r in routes)==1
        edges = {frozenset((r['from'],r['to'])) for r in routes if r['mode']=='land'}
        missing = [pair for pair in PAIRS if frozenset(pair) not in edges]
        assert not missing, (file, missing)
    assert [r for r in core.data['travel_routes'] if r['id']!=shu_roads.ROAD]==before.data['travel_routes']
    data = new.data
    assert data['initial_owners']==old.data['initial_owners']
    names = city_names(new, data['start_year'], data['start_month'])
    factions = {f['id']: f['name'] for f in data['factions']}
    resources, troops = new.opening_garrisons
    garrisons = defaultdict(list)
    for r in data['initial_officers']:
        if r['city'] in OPENINGS:
            garrisons[r['city']].append(troops[r['person_id']])
    for key, record in OPENINGS.items():
        owner = data['initial_owners'][key]
        owners[key].add(factions.get(owner,owner))
        sources[key] = data['city_history'][key]['sources'][0]
        expected = SEATS[key][0] if key in SEATS else world.SITES[key][0]
        if key=='xiyu':
            expected = world.xiyu.STATIONS[data['xiyu_station']][0]
        assert names[key]==expected, (file,key,names[key],expected)
        actual = city_development.opening_view(new,key,seed=SEED)
        assert record.development().items()<=actual.items(), (file,key,actual)
        assert resources[key]==record.stocks(), (file,key,resources[key])
        assert garrisons[key]==[record.chief,record.guard], (file,key,garrisons[key])
        assert data['city_profiles'][key]['tier']==record.tier
        assert record.income()==data['city_income'][key]
    print(file, names['xiyu'], len(garrisons),flush=True)
    return dict(input=sha(DATA/file),before=old.sha256,after=new.sha256,station=names['xiyu'])


def table(owners, sources):
    result = ['# 全域據點逐項核對', '',
        '同一行的多個勢力涵蓋不同劇本。考古遺址、今地和候選地僅供定位。沿用的國名與部名仍是遊戲代表點。詳見[口徑與依據](../../frontier-openings.md)。',
        '', '資源按開局配置單位記錄，糧尚未換算顯示單位。駐兵合計兩員初始部隊。', '',
        '| 所屬 | 原名 | 城名 | 判斷與地望 | 人口 | 農牧整備 | 工坊 | 治理 | 金 | 糧 | 預備兵 | 駐兵 |',
        '|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key, (name,site,note,*_) in world.SITES.items():
        s=OPENINGS[key]
        label=SEATS[key][0] if key in SEATS else name
        reason=('治所' if key in SEATS else '沿用')+' · '+note
        if key=='xiyu':
            label,reason='柳中城／海頭城','分期 · 222 年二月為遊戲分界'
        if key=='okjeo':
            reason='郡治舊名，代表東沃沮諸邑'
        if key=='dongye':
            reason='東部都尉舊治，代表東濊諸邑'
        if key=='yanqi':
            reason='採《後漢書》，《漢書》作員渠城'
        row=['、'.join(sorted(owners[key])), name, f'[{label}]({sources[key]})', reason,
             *s[:7],s.chief+s.guard]
        result.append('| '+' | '.join(map(str,row))+' |')
    return '\n'.join(result)+'\n'


if __name__=='__main__':
    assert set(OPENINGS)==set(world.SITES) and len(set(OPENINGS.values()))==77
    owners,sources=defaultdict(set),{}
    files=[p for group in ('campaigns','supplements')
           for p in json.loads((DATA/group/'index.json').read_bytes())['catalogs']]
    assert len(files)==30
    results={file:inspect(file,owners,sources) for file in files}
    write('cities.md',table(owners,sources))
    write('openings.json',json.dumps(dict(base=BASE,seed=SEED,scenarios=results),
                                    ensure_ascii=False,indent=2)+'\n')
