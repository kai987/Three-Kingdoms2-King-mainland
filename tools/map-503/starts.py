"""Capture first-day receipts unchanged, then isolate the two Chibi choices."""
import json
from pathlib import Path
from test_remake_historical_campaigns import Catalog, Headless, civil_staff, using_backend
from remake import historical_campaigns as h, history_arc as arc

root = Path("game/data")
starts = {}
with using_backend("python"):
    for directory in ("campaigns", "supplements"):
        for path in json.loads((root/directory/"index.json").read_text())["catalogs"]:
            data = json.loads((root/path).read_text())
            if data["main_scenario"].get("fictional"):
                continue
            session = Headless(Catalog(root/path))
            session.command('new', dict(faction='observer',seed=2026,difficulty='normal'), 0)
            starts[data["id"]] = sorted(session.state.extension.get(h.RECEIPTS, {}))
    assert len(starts) == 24 and h.ALLIANCE in starts["mainland208-10"]
    for branch in ("record", "diverge"):
        g = Headless(Catalog(root/"campaigns/208-10.json"))
        g.command('new', dict(faction='wu',seed=2026,difficulty='normal'), 0)
        # Hold the opening front fixed. No intervening AI orders or captures.
        for _ in range(6):
            g._complete_turn(g.state)
            g._reconcile_factions(g.state)
            civil_staff.synchronize(g,g.state,monthly=g.state.day==1)
            h.process(g,g.state)
        def options():
            return [item['kind'] for item in arc.view(g,g.state) if item['can_record']]
        assert (g.state.year,g.state.month,g.state.day)==(208,12,1)
        assert h.SOUTH in g.state.extension[h.RECEIPTS]
        assert arc.kind('huang') in options()
        g.command(arc.COMMAND,dict(kind=arc.kind('huang'),branch=branch),g.revision)
        assert arc.decisions(g.state)[arc.kind('huang')]==branch
        # The fire decision belongs to Wei, so apply the normal non-player resolution.
        arc.finish(g,g.state)
        resolved = sorted(arc.decisions(g.state).items())
        assert (arc.decisions(g.state).get(arc.kind('fire'))=='record')==(branch=="record")
        starts[branch] = resolved
print(json.dumps(starts,indent=2))
