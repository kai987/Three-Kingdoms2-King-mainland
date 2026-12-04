"""Stream comparable natural observer receipts. Set PYTHONPATH to each revision's source."""
import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from remake.campaign import Campaign, Catalog, digest


class Observer(Campaign):
    def view(self):
        # This check covers domain commands. Browser view parity is tested separately.
        return {}


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("save", type=Path)
    args.add_argument("--opening-options", type=Path, help="Generate the starting save from a catalog and these new-campaign options")
    args.add_argument("--turns", type=int, default=720)
    config = args.parse_args()
    raw = config.save.read_bytes()
    if config.opening_options:
        opening = Observer(Catalog(config.save), record_journal=False)
        opening.command("new", json.loads(config.opening_options.read_bytes()), 0)
        raw = json.dumps(opening.export_save(), ensure_ascii=False, sort_keys=True).encode("utf-8")
    original = json.loads(raw)
    scenario = original["scenario"].removeprefix("mainland")
    game = Observer(Catalog(Path("game/data/campaigns") / (scenario + ".json")), record_journal=False)
    game.load_save(original, 0)
    start = game.state.turn
    if game.state.player != "observer" or config.turns < 1:
        raise ValueError("Expected an observer save and positive turn count")
    print(json.dumps(dict(input=sha256(raw).hexdigest(), first=start, turns=config.turns)), flush=True)
    previous_year = game.state.year
    phases = Counter()
    for _ in range(config.turns):
        if game.state.phase == "finished":
            break
        game.command("observe_turn", {}, game.revision)
        state = game.state
        phases[state.phase] += 1
        receipt = dict(turn=state.turn, year=state.year, month=state.month,
                       rng=[state.rng.state, state.rng.draws], ended=state.extension["ended_factions"],
                       ai=digest(state.extension["ai_strategy"]))
        if config.opening_options:
            fields = state.extension
            weather = fields.get("winter_weather", {})
            convoys = fields.get("logistics", {}).get("convoys", ())
            leads = Counter((row["owner"], row["source"]) for row in convoys)
            receipt["coverage"] = dict(
                battles=state.battle_counter, owners=sorted({c.owner for c in state.cities.values()}-{"neutral"}),
                transfers=sum(r["kind"] == "transfer" for r in fields["travel"]["marches"]),
                armies=len(fields["travel"]["marches"]), convoys=len(convoys),
                simultaneous=max(leads.values(), default=0), relief=sum(
                    r.get("target_march") is not None or "convoy_relief" in r for r in convoys),
                active_relays=sum(r["status"] == "active" for r in fields.get("transshipment", {}).get("plans", {}).values()),
                worst_snow=max((r["severity"] for r in weather.get("regions", {}).values()), default=0),
                worst_ice=max((r["state"] for r in weather.get("ice", {}).values()), default=0),
                empty_markets=sum(r.get("stock")==0 for r in fields.get("grain_market", {}).values()))
        if state.year != previous_year or state.phase == "finished" or state.turn - start == config.turns:
            saved = game.export_save()
            receipt["state_checksum"] = saved["checksum"]
            game.load_save(saved, game.revision)
            if game.export_save()["checksum"] != saved["checksum"]:
                raise AssertionError("Annual save roundtrip changed state")
        previous_year = state.year
        print(json.dumps(receipt), flush=True)
    print(json.dumps(dict(completed=sum(phases.values()), final_phase=game.state.phase,
                          final_checksum=game.export_save()["checksum"])), flush=True)


if __name__ == "__main__":
    main()
