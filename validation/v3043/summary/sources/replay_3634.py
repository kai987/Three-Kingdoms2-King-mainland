"""Read-only replay of convoy 3634 after it lost permission to return to Wudu."""
from argparse import ArgumentParser
import gzip
import json
from pathlib import Path

from common import Catalog, HeadlessCampaign, ROOT, git, to_json
from remake import convoy_relief, faction_economy, grain_units, logistics, strategic_granary
from remake import transport_capacity, transport_emergency, transport_infrastructure as wharf
from remake.campaign import digest
from v3031_replays import convoy_snapshot
from v3043_verify import check, read_json, sha


def replay(input_file, reference, version):
    with gzip.open(input_file, 'rt', encoding='utf-8') as stream:
        payload = json.load(stream)
    game = HeadlessCampaign(Catalog(ROOT/'game/data/campaigns/208-10.json'), record_journal=False)
    game.load_save(payload, 0)
    state = game.state
    check(digest(game.to_dict()) == reference['state_sha256'], input_file)
    if version:
        with grain_units.using(state):
            wharf.initialize(game, state, version)
    game.validate(state)
    opening = digest(game.to_dict())
    facts = convoy_snapshot(game, 3634)
    row = next(r for r in logistics._pool(state)['convoys'] if r['id'] == 3634)
    options = []
    with grain_units.using(state):
        rejected = not transport_emergency.can_receive(game, state, row, state.cities[row['source']])
        for using in (False, True):
            planner = convoy_relief.Planner(game, state, row['owner'], coordinated=using)
            plan = faction_economy.plan(game, state, row['owner'], granary=strategic_granary.enabled(state),
                                        coordinated=using)
            for city, budget in plan.budgets.items():
                point = state.cities[city]
                quote, reason = planner.quote(point, planner.targets.get(3634), budget=budget)
                options.append(dict(city=city, coordinated=using, available_grain=point.grain, reason=reason,
                                    quote=quote))
    check(rejected and not facts['receives_here'] and not facts['relief_eligible'] and
          not any(o['quote'] for o in options), facts)
    check(digest(game.to_dict()) == opening, ('observer changed the original state', version))
    for key in ('owner', 'node', 'status', 'bag', 'cargo', 'city_owner', 'receives_here', 'best_receiving_options'):
        check(facts[key] == reference['snapshot'][key], (version, key, facts[key], reference['snapshot'][key]))
    return dict(version=version, same_state=facts, quote_attempts=options, former_home_rejected=rejected,
                initial_engine_digest=opening, capacity=state.extension[transport_capacity.POOL]['features'])


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('reference', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    reference = read_json(args.reference)[0]
    checksum = sha(args.input)
    check(checksum == reference['save_sha256'], args.input)
    results = [replay(args.input, reference, version) for version in (0, wharf.VERSION, wharf.COST_VERSION)]
    to_json(args.output, dict(status='pass', scope='historical physical capacity, retain original failure',
            source=git('rev-parse', 'HEAD').decode().strip(), input_sha256=checksum,
            control_concurrency_only='blocked', results=results))


if __name__ == '__main__':
    main()
