"""Create compact test views with the real campaign and military-map builders."""
import json
from pathlib import Path

from remake.session import CampaignSession

OUT = Path("build/realm47")
DATA = Path("game/data")
CATALOG = (
    "names treasury civil_staff city_grain_balance city_agriculture city_development "
    "city_labor domestic strategic_granary facilities mineral_sites local_products rules "
    "recruitable persuadable command_books"
).split()


def opening(path, rules):
    faction = max(json.loads(path.read_text())["factions"], key=lambda f: f["initial_officers"])["id"]
    session = CampaignSession([path], record_journal=False)
    view = session.command("new", dict(faction=faction, seed=2026, **rules), 0)
    report = session.military_map(str(session.revision))
    game, catalog = view["game"], view["catalog"]
    view = dict(revision=view["revision"], game={k: game[k] for k in ("player", "phase", "cities", "officers", "turn")},
                catalog={k: catalog[k] for k in CATALOG if k in catalog})
    view["game"]["extension"] = {k: game["extension"].get(k) for k in ("leaders", "strategy_council", "payroll")}
    return [view, {"cities": report["cities"], "council": {
        k: report["council"].get(k) for k in ("construction", "industry", "freight", "road_posts")
    }}]


if __name__ == "__main__":
    modes = json.loads((OUT / "options.json").read_text())
    for index in ("campaigns", "supplements"):
        for item in json.loads((DATA / index / "index.json").read_text())["catalogs"]:
            for full, options in enumerate(modes):
                dest = OUT / f"opening-{Path(item).stem}-{full}.json"
                data = opening(DATA / item, options)
                dest.write_text(json.dumps(data, ensure_ascii=False, default=str, separators=(",", ":")))
                print(dest, flush=True)
