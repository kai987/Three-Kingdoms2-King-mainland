"""Check runtime values, effects, menus and migration in the two public game modes."""
import base64
import csv
import json
import sys
import zlib
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, 'tools/map-547')
import audit as first
from observe import CampaignSession, cases, rules
from remake import battle_command as command, domestic
from remake.ability_review import ADJUSTMENTS
from remake.campaign_expansion import TACTICS
from remake.officers import OfficerProfile

docs = Path('docs/verification/map-550')
work = Path('build/m550')
with open('docs/verification/map-547-b/values.tsv') as f:
    votes = {r['人物ID']: r for r in csv.DictReader(f, delimiter='\t')}
assert len(votes) == 36
expected = first.expected.copy()
for pid, row in votes.items():
    values = [int(row[k]) for k in '统武智政魅']
    if row['编号'] == 'B01':
        values = [3, 5, 38, 50, 68]
    expected[pid] = dict(zip(first.fields, values, strict=True))
changed = {pid: {k: [first.sources[pid][k], v] for k, v in values.items() if first.sources[pid][k] != v}
           for pid, values in expected.items() if first.sources[pid] != values}
assert set(changed) == set(ADJUSTMENTS) and len(changed) == 70
assert sum(len(changed.get(p, {})) for p in votes) == 35


def table(name, rows):
    with (docs/name).open('w') as f:
        csv.writer(f, delimiter='\t', lineterminator='\n').writerows(rows)


def panel(p):
    unit = dict(id=1)
    state = NS(officers={1: NS(profile=p)}, extension=dict(treasury=dict(cities={'x': dict(governor=1)})))
    battle = dict(target='x', defenders=[unit])
    field = command.panels(state, battle, [unit])[1]
    fort = command.panels(state, battle, [unit], fort=1)[1]
    scale = 700 + 6 * p.leadership
    assert field.power == fort.power == command.resistance(state, 'x') == scale
    assert field.counter == 1000 and fort.counter == (scale+1000)//2
    basic = command.Panel()
    damage = [command.losses(1000, pair) for pair in ((field, basic), (basic, field), (fort, basic))]
    assert damage == [scale, (1000000+scale//2)//scale, (scale*fort.counter+500)//1000]
    state.cities = {'x': NS(id='x', owner='f', reserves=1000, gold=100, grain=1000, roster=NS(officer_ids=[]))}
    state.extension['domestic'] = dict(cities={'x': dict(morale=50)},
        factions={'f': dict(military=1, policy=dict(gold_floor=0, grain_floor=0))})
    state.extension['city_development'] = dict(cities={'x': dict(garrison_spirit=50)})
    q = domestic.training_preview(NS(_march_ids=lambda state: set()), state, 'x', eligible={1})
    assert q['gain'] == q['spirit_gain'] == 2 + (3*p.leadership + 2*p.martial_strength)//125
    burst = command.burst(p)
    assert burst == (6*p.martial_strength+4*p.intellect)//5
    return [scale, fort.counter, *damage, q['gain'], burst]


def effects(game):
    header = ['编号','姓名','取值','统','武','智','政','魅','战术上限','修学金/低/高','农业','商业',
              '600旬农业','600旬商业','每3000粮','亲善%','同盟%','送100金增加关系','每万月收入加成',
              '攻防与耐久‰','太守反击‰','对中性伤害','受中性伤害','据点反击伤害','训练与士气','战法基础伤害','新增可学']
    rows = [header]
    cross = []
    for pid, vote in votes.items():
        ident = game.catalog.ids[pid]
        raw = game.catalog.by_id[ident]['profile']
        old = OfficerProfile.from_catalog(raw)
        new = game.catalog.profiles[ident]
        variants = [('基线', old)]
        if vote['编号'] == 'B01':
            variants.append(('初定', replace(old, intellect=32, source_stats=dict(old.source_stats, politics=38))))
        variants.append(('实机', new))
        for label, p in variants:
            values = first.effects(game, ident, p)
            if label == '基线':
                start = values[0]
            added = [t[0] for t in TACTICS[start+1:values[0]+1]]
            if added:
                cross.append(vote['编号'])
            rows.append([vote['编号'], vote['姓名'], label, *[getattr(p, k) for k in first.fields],
                         *values, *panel(p), '、'.join(added) or '—'])
    assert cross == ['B05', 'B09', 'B15', 'B35', 'B36']
    table('effects.tsv', rows)


def audit():
    rows = [['剧本','地图','核对转录','B组','B组已生成','已生成且调整','原转录外','存档复读']]
    missing, saves = set(), []
    for path in cases:
        for full in (False, True):
            mode = 'world' if full else 'regional'
            session = CampaignSession([path], record_journal=False)
            view = session.command('new', dict(faction='observer', seed=2026, full_world=full,
                                   difficulty='normal', lifespan='historical', **rules), 0)
            game, cat = session.game, session.game.catalog
            if len(rows) == 1:
                effects(game)
            lib = {r['person_id']: r for r in view['catalog']['library']}
            assert len(lib) == len(cat.ids) and set(expected) <= lib.keys()
            active = set()
            for pid, i in cat.ids.items():
                p, raw = cat.profiles[i], cat.by_id[i]['profile']
                assert lib[pid].get('review_547', {}) == changed.get(pid, {}), pid
                assert (lib[pid].get('review_version') == '5.50') == (pid in votes and pid in changed)
                if pid not in expected:
                    assert p == OfficerProfile.from_catalog(raw)
                    missing.add(pid)
                    continue
                assert p.source_stats == raw['source_stats'] == first.sources[pid]
                for k, v in expected[pid].items():
                    assert getattr(p, k) == lib[pid]['martial' if k == 'martial_strength' else k] == v, (pid,k)
                if i in game.state.officers:
                    active.add(pid)
                    wire = view['game']['officers'][str(i)]['profile']
                    assert all(wire[k] == v for k,v in expected[pid].items()), pid
            name = f'{path.stem}-{mode}.json'
            save = json.loads((work/'saves'/name).read_text())
            prior = json.loads(zlib.decompress(base64.b64decode(save['deflate'])))
            saves.append(f"{sha256(json.dumps(prior,sort_keys=True,separators=(',',':')).encode()).hexdigest()}  {name}")
            session.load_save(save, session.revision)
            current = session.game.to_dict()
            for key in ('rng','cities','soldiers'):
                assert current[key] == prior[key], (name,key)
            for i, o in session.game.state.officers.items():
                assert o.profile == game.state.officers[i].profile, (name,i)
            compact = session.export_save(compact=True)
            session.load_save(compact, session.revision)
            assert session.export_save(compact=True) == compact
            rows.append([path.stem, mode, len(expected), len(votes), len(active & votes.keys()),
                         len(active & votes.keys() & changed.keys()), len(lib)-len(expected), 'ok'])
            print(*rows[-1],flush=True)
    assert len(rows) == 61
    table('openings.tsv',rows)
    (docs/'saves.sha256').write_text('\n'.join(saves)+'\n')
    (docs/'outside.txt').write_text('\n'.join(sorted(missing))+'\n')
    print('Totals', *[sum(r[k] for r in rows[1:]) for k in range(2, 7)], 'outside', len(missing))


if __name__ == '__main__':
    audit()
