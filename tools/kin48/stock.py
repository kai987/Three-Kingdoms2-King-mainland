"""Compare ordinary new campaigns. The archive's experimental arms remain off."""
import hashlib
import json
from pathlib import Path
from remake.session import CampaignSession

options = json.loads(Path("build/realm47/options.json").read_text())
print("scenario,full,cities,gold,grain,sha256")
for index in ("campaigns", "supplements"):
    for file in json.loads(Path(f"game/data/{index}/index.json").read_text())["catalogs"]:
        path = Path("game/data") / file
        leader = max(json.loads(path.read_text())["factions"], key=lambda r: r["initial_officers"])["id"]
        for full, rules in enumerate(options):
            assert not rules.get("opening_reserves") and not rules.get("district_relief")
            session = CampaignSession([path], record_journal=False)
            session.command("new", dict(faction=leader, seed=2026, **rules), 0)
            cities = session.game.state.cities
            values = sorted((k, c.owner, c.gold, c.grain, c.reserves) for k,c in cities.items())
            digest = hashlib.sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()
            print(path.stem,full,len(values),sum(r[2] for r in values),sum(r[3] for r in values),digest,sep=",",flush=True)
