"""Build the read-only genealogy supplement. Never interpret a runtime slot as a person."""
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
import json
from remake import historical_women, households, marriage_register, officer_relations, succession
from remake.session import CampaignSession


def roster():
    session = CampaignSession([Path('game/data/campaigns/184-02.json')], record_journal=False)
    session.command('new', dict(faction='observer', seed=18402, full_world=True, historical_women=True), 0)
    return {p['person_id']: p for p in session.game.view()['catalog']['library']}


def build():
    people = roster()
    names = defaultdict(list)
    for pid, item in people.items():
        names[item['name']].append(pid)

    def resolve(value):
        if value.startswith('@'):
            return value
        if value.isdecimal():
            return f'san14-candidate-{int(value):04d}'
        assert len(names[value]) == 1, value
        return names[value][0]

    edges = {}
    def add(kind, left, right, source):
        assert kind in 'pwafsguc' and left != right, (kind, left, right)
        for key in left, right:
            assert key in people or key.startswith('@'), key
        if kind in 'swc' and right < left:
            left, right = right, left
        edges[kind, left, right] = source

    kinds = dict(parent_child='p', sibling='s', cousin='c', grandparent='g')
    for kind, a, b in [*succession._family_rows(), *historical_women.family()]:
        if kind == 'uncle_nephew':
            # Allegiance policy is indexed by ruler, not by generation.
            if people[a]['name'] in ('孙策', '孙权', '公孙渊'):
                a,b = b,a
            add('u', a, b, 'R')
        else:
            add(kinds[kind], a, b, 'R')
    for row in officer_relations.policy()['records']:
        if row['kind'] == 'adopted':
            add('a', row['ruler_id'], row['person_id'], 'R')
    parents, _, _ = households._kin(True)
    for child, relatives in parents.items():
        for parent in relatives:
            if ('a',parent,child) not in edges:
                add('p',parent,child,'R')
    # The campaign register alone determines ranks for pairs of actual officers.
    ranks = {}
    dated = set()
    for line in Path('tools/kin37/relations.txt').read_text().splitlines():
        if not line or line.startswith('#'):
            continue
        source, kind, *refs = line.split()
        refs = list(map(resolve,refs))
        pairs = combinations(refs,2) if kind=='s' else ((refs[0],k) for k in refs[1:])
        for a,b in pairs:
            if kind in ('wife', 'side'):
                assert a.startswith('@') or b.startswith('@')
                ranks[tuple(sorted((a,b)))] = (a,b,kind)
                add('w',a,b,source)
            else:
                if kind == 'w' and source != 'L':
                    dated.add(tuple(sorted((a,b))))
                add(kind,a,b,source)
    dates = {}
    for union in marriage_register.DATED:
        a,b = union.husband,union.wife
        key = tuple(sorted((a,b)))
        dates[key] = [union.start, union.end]
        dated.remove(key)
        assert a not in households.WOMEN and b in households.WOMEN
        ranks[key] = (a,b,'side' if union.primary is None else 'promoted' if union.primary else 'wife')
    assert not dated, dated
    upward = defaultdict(set)
    for kind, a, b in edges:
        if kind in 'pafg':
            upward[b].add(a)
        if kind == 'p':
            assert ('a',a,b) not in edges
    nodes = sorted({x for k,a,b in edges for x in (a,b)})
    finished = set()
    def check(key, path):
        assert key not in path, path + [key]
        if key in finished:
            return
        for parent in upward[key]:
            check(parent, path+[key])
        finished.add(key)
    for key in nodes:
        check(key,[])
        blood = [a for a in upward[key] if ('p',a,key) in edges]
        assert len(blood) <= 2, (key,blood)
        if len(blood)==2:
            assert len({a in households.WOMEN for a in blood})==2 or any(a.startswith('@') for a in blood),blood
        for a in blood:
            if key in people and a in people and people[key]['birth'] and people[a]['birth'] and people[key]['birth']-people[a]['birth'] < 11:
                raise ValueError((people[key]['name'],people[a]['name']))
    index = {key:i for i,key in enumerate(nodes)}
    # The minor catalogue is for kin outside a specific scenario only.
    women = {b for a,b,_ in ranks.values()} | {'@南陽公主'}
    assert not women.intersection(a for a,b,_ in ranks.values())
    def card(key):
        if key not in people:
            return [key, key[1:], 'female' if key in women else 'male']
        p = people[key]
        return [key, p['name'], 'female' if key in households.WOMEN else 'male',
                [p[attr] for attr in ('leadership', 'martial', 'base_intellect', 'politics', 'virtue')], p['birth']]

    data = dict(people=[card(k) for k in nodes],
                edges=[[kind,index[a],index[b],src,*([ranks[a,b][2],*dates.get((a,b),())] if kind=='w' and src!='L' else [])]
                       for (kind,a,b),src in sorted(edges.items())])
    print(len(nodes), 'persons,',len(set(nodes)&people.keys()), 'officers,',len(edges),'ties',Counter(k for k,a,b in edges))
    return data


if __name__ == '__main__':
    result = build()
    js = '// Generated by tools/kin37/build.py from reviewed person identities.\n'
    js += 'globalThis.GameLineageData=' + json.dumps(result,ensure_ascii=False,separators=(',',':')) + ';\n'
    Path('game/lineage-data.js').write_text(js)
