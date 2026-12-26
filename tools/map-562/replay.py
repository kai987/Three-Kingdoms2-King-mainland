"""Keep the real 221 roster, calendar, AI and battles. Save just before the choice."""
from pathlib import Path
import json
import test_remake_historical_campaigns as fixtures
from remake import history_arc as arc
from remake.session import CampaignSession

out = Path('build/m562')
case = fixtures.HistoricalCampaignTests()
s = CampaignSession([Path('game/data/campaigns/221-07.json')], record_journal=False)
s.command('new', dict(faction='wei', full_world=True, seed=562), 0)
g = s.game
kind = arc.kind('xiyu')
# Avoid constructing a redundant browser view on every intermediate command.
g.view = lambda: {'revision': g.revision}
for _ in range(21):
    assert not any(r['kind']==kind for r in arc.view(g, g.state))
    case.advance(g)
    case.arrivals(g)
    case.finish_pending_battles(g)
    print(g.state.turn, g.state.year, g.state.month, g.state.day, g.state.phase, g.state.cities['xiyu'].owner, flush=True)
del g.view
assert (g.state.year, g.state.month, g.state.day) == (222, 2, 1)
assert any(r['kind']==kind and r['can_record'] for r in arc.view(g, g.state))
save = s.export_save(compact=True)
(out/'before.json').write_text(json.dumps(save, ensure_ascii=False, separators=(',', ':')))
s.load_save(save, s.revision)
before = {k:c.owner for k,c in s.game.state.cities.items()}
s.command(arc.COMMAND, dict(kind=kind, branch='record'), s.revision)
s.load_save(s.export_save(compact=True), s.revision)
assert before == {k:c.owner for k,c in s.game.state.cities.items()}
event, = case.events(s.game, kind)
assert event['details']['branch']=='record' and event['person_ids']==[arc.pid(526)]
print(json.dumps(event, ensure_ascii=False, sort_keys=True))
