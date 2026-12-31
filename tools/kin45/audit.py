"""Compare the game's real diplomatic register to an independent genealogy query."""
from collections import defaultdict
from pathlib import Path
import json
from remake import households, marriage_negotiation, officer_relations
from remake.session import CampaignSession

plan = json.loads(Path('docs/verification/kin45/plan.json').read_text())
data = json.loads(Path(plan['source']).read_text().split('=', 1)[1].strip().rstrip(';'))
ids = [p[0] for p in data['people']]
names = {p[0]:p[1] for p in data['people']}
parents, siblings, explicit = (defaultdict(set) for _ in range(3))
adoptions = set()
for relation, a, b, *_ in data['edges']:
    a, b = ids[a], ids[b]
    if relation == 'a':
        adoptions.add((a,b))
    if relation == 'p':
        parents[b].add(a)
    if relation == 's':
        siblings[a].add(b)
        siblings[b].add(a)
    if relation in 'ugc':
        explicit[a].add(b)
        explicit[b].add(a)


def relatives(a, b):
    def sib(i, j):
        return i != j and (j in siblings[i] or bool(parents[i] & parents[j]))
    def collateral(i, j):
        return any(i in parents[p] or sib(i, p) for p in parents[j])
    if a == b:
        return None
    if a in parents[b] or b in parents[a] or sib(a, b):
        return 'close'
    if (a in explicit[b] or collateral(a, b) or collateral(b, a)
            or any(sib(i, j) for i in parents[a] for j in parents[b])):
        return 'kin'
    return None


def check(path, mode):
    session = CampaignSession([Path('game/data')/path], record_journal=False)
    session.command('new', dict(faction='observer', full_world=mode=='full', seed=plan['seed'],
        historical_women=True, households=True, officer_bonds=True, opening_marriages=1), 0)
    game = session.game
    s = game.state
    before = session.export_save(compact=True)
    homes, locations, _ = households._household_index(s)
    roles = marriage_negotiation.dynasties(game, s, set(homes), locations)
    assert session.export_save(compact=True) == before
    active = adoptions.copy()
    policy = officer_relations.policy()
    for record in (*policy['records'], *policy['exceptions']):
        if record['kind'] == 'adopted':
            pair = (record['ruler_id'], record['person_id'])
            active.discard(pair)
            if record.get('start_year', 1) <= s.year <= record.get('end_year', 400):
                active.add(pair)
    seen, found, missing, mismatch, registered = 0, 0, [], [], []
    unknown, adoption_gaps = [], []
    voters = {k for city in s.cities.values() for k in city.roster.officer_ids}
    voters.update(map(int, s.extension['women_debut']))
    for key in sorted(voters, key=str):
        if key not in locations or not locations[key]:
            continue
        leader = s.extension['leaders'].get(locations[key].owner)
        if leader not in s.officers or leader == key:
            continue
        seen += 1
        a, b = (s.officers[i].person_id for i in (leader,key))
        rank = relatives(a,b)
        if key in roles:
            registered.append([leader, key, roles[key][0]])
        if not rank and (a,b) in active and key not in roles:
            adoption_gaps.append([names[a], names[b]])
        if not rank and key in roles and roles[key][0] in ('kin','close'):
            if {a,b} != {'san14-candidate-0771','san14-candidate-0766'}:
                unknown.append([names[a], names[b]])
        if rank:
            found += 1
            if key not in roles:
                missing.append([names[a],names[b],rank])
            elif roles[key][0] not in (rank, 'heir'):
                mismatch.append([names[a], names[b], rank, roles[key][0]])
    return dict(samples=seen, blood=found, missing=missing, mismatch=mismatch, registered=registered,
                adoption_gaps=adoption_gaps, unknown=unknown)


if __name__ == '__main__':
    paths = [p for idx in ('index','additional_index') for p in json.loads(Path(plan[idx]).read_text())['catalogs']]
    for path in paths:
        for mode in plan['modes']:
            print(json.dumps(dict(scenario=Path(path).stem, mode=mode, **check(path,mode)),
                             ensure_ascii=False, separators=(',',':')), flush=True)
