"""Stream full projection and daily meal receipts for physical preparation experiments."""
import argparse
import json
from pathlib import Path

from remake import route_hazards, winter_forecast as forecast, winter_travel as travel, winter_weather as weather
from remake.campaign import Campaign, Catalog


def examples(game):
    state = game.state
    selected = {}
    for row in sorted(game._known_routes(state), key=lambda route: route["id"]):
        a, b = row["from"], row["to"]
        if not all(route_hazards.route_allowed(game.catalog.data, row, x, y) for x, y in ((a,b),(b,a))):
            continue
        leg = route_hazards.evaluate_leg(game.catalog.data, row, a, b, state.month)
        parts = travel._parts_for_leg(game, leg)
        icy = any(p.reach in game.catalog.climate.frozen_reaches for p in parts)
        kind = "freeze" if icy else row["mode"]
        if kind in selected:
            continue
        back = route_hazards.evaluate_leg(game.catalog.data, row, b, a, state.month)
        selected[kind] = (game._quote([a,b,a], [leg,back]), game._quote([b,a,b], [back,leg]))
    if not {"freeze", "sea", "land"} <= selected.keys():
        raise ValueError(f"Missing route modes: {selected.keys()}")
    return selected


def main(path):
    saved = json.loads(path.read_bytes())
    scenario = saved["scenario"].removeprefix("mainland")
    game = Campaign(Catalog(Path("game/data/campaigns")/(scenario+".json")), record_journal=False)
    game.load_save(saved, 0)
    state = game.state
    state.phase = "ai"
    pool = state.extension[weather.POOL]
    routes = examples(game)
    rng = state.rng.state, state.rng.draws
    with game._strategy_routes():
        for change in ("published", "freeze"):
            if change == "freeze":
                for cell in pool["ice"].values():
                    cell.update(index=10_000, state=3)
            ordinal = weather.ordinal((state.year, state.month, state.day)) % 360
            with travel.candidate_quotes(game, state):
                for mode, pair in sorted(routes.items()):
                    for index, route in enumerate(pair):
                        node = route["routes"][0]["days"] * travel.QUANTA
                        for position, stop in ((0,None), (1,None), (node,None), (0,node), (node-1,node+1)):
                            for offset in (0,9,20,31):
                                args = dict(position=position, stop=stop, start_in=offset)
                                normal = forecast.estimate(game, state, route, **args)
                                cautious = forecast.estimate(game, state, route, conservative=True, **args)
                                daily = forecast.ration_profile(game, state, route, ordinal=ordinal, **args)
                                cargo = [forecast.net_cargo(1379, normal, remainder)
                                         for remainder in (0, 17, 999)]
                                print(json.dumps([change, mode, index, position, stop, offset,
                                                  normal, cautious, daily, cargo], sort_keys=True))
        # More physical checkpoints than the projection horizon, each paying its last meal.
        first = routes["land"][0]
        repeat = forecast.MAX_DAYS // first["days"] + 2
        route = game._quote(first["path"][:1] + first["path"][1:]*repeat, first["routes"]*repeat)
        bounded = forecast.estimate(game, state, route)
        if not bounded["bounded"]:
            raise AssertionError("Expected exhaustion of the forecast horizon")
        print(json.dumps(bounded, sort_keys=True))
    if rng != (state.rng.state, state.rng.draws):
        raise ValueError("Projection consumed randomness")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("save", type=Path)
    main(parser.parse_args().save)
