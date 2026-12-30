"""Run from the repo root. Point PYTHONPATH at the chosen source tree."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

from remake import starting_garrisons
from remake.campaign import Catalog
from remake.officers import OFFICER_TROOP_CAP
from remake.session import CampaignSession


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def fingerprint(catalog, opening):
    return dict(scenario=catalog.data['id'], catalog=catalog.sha256, opening=digest(opening))


def audit(path, reference):
    from remake.historical_fronts import FRONTS

    session = CampaignSession([path], record_journal=False)
    catalog = session.game.catalog
    data = catalog.data
    key = data['id']
    with patch.dict(FRONTS, clear=True):
        base = starting_garrisons.resolve(catalog)
    assert fingerprint(catalog, base) == reference, key
    stocks, troops = catalog.opening_garrisons
    assert stocks == base[0] and troops.keys() == base[1].keys()
    plans = FRONTS.get(key, {})
    fictional = data['main_scenario'].get('fictional', False)
    if fictional or not plans:
        assert troops == base[1] and not plans
    before, after, net = Counter(), Counter(), Counter()
    members = defaultdict(dict)
    for row in data['initial_officers']:
        person, city = row['person_id'], row['city']
        owner = data['initial_owners'][city]
        old, new = base[1][person], troops[person]
        assert old <= 3 * new and 0 <= new <= OFFICER_TROOP_CAP
        before[city] += old
        after[city] += new
        net[owner] += new - old
        members[city][person] = new
        if old != new:
            targets, sources = plans[owner]
            assert city in (targets if new > old else sources)
    assert not any(net.values())
    view = session.command('new', dict(scenario=key, faction='observer', seed=2026), 0)['catalog']
    state = session.game.state
    session.game.validate(state)
    report = session.military_map(str(session.revision))['cities']
    assert state.cities.keys() == report.keys() == set(data['active_cities'])
    changes, supplies = {}, {}
    for city, town in state.cities.items():
        assert town.owner == data['initial_owners'][city]
        assert {state.officers[i].person_id: state.officers[i].troops
                for i in town.roster.officer_ids} == members[city]
        assert (report[city]['active'], report[city]['reserves']) == (after[city], stocks[city]['reserves'])
        if before[city] != after[city]:
            changes[city] = [town.owner, before[city], after[city]]
    for owner, (targets, sources) in plans.items():
        for city, target in targets.items():
            preview = session.preview_city(key, city)['city']
            assert preview['owner'] == owner and before[city] < after[city] == target
            assert {r['person_id']: r['troops'] for r in preview['officers']} == members[city]
            bill = view['city_agriculture'][city]
            costs = [bill[k] for k in ('active_grain', 'reserve_grain', 'civilian_grain', 'wage_grain')]
            grain = state.cities[city].grain
            supplies[city] = [grain, *costs, grain - sum(costs)]
            assert grain >= sum(costs), (key, city, supplies[city])
    return dict(reference, candidate=digest((stocks, troops)), fictional=fictional,
                cities=len(report), officers=len(troops), changes=changes, supplies=supplies)


def main():
    assert __debug__, 'Enable assertions'
    root = Path('game/data')
    paths = [root / f for f in json.loads((root / 'campaigns/index.json').read_bytes())['catalogs']]
    assert len(paths) == len(set(paths)) == 29
    if sys.argv[1:] == ['--reference']:
        for path in paths:
            catalog = Catalog(path)
            print(json.dumps(fingerprint(catalog, catalog.opening_garrisons), sort_keys=True), flush=True)
        return
    reference = Path(__file__).with_name('reference.jsonl').read_text().splitlines()
    assert len(reference) == len(paths)
    for path, line in zip(paths, reference):
        print(json.dumps(audit(path, json.loads(line)), sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
