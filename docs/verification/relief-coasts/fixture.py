"""Generate only synthetic campaign data. Run from the repository root."""
import json
from pathlib import Path

from remake.session import CampaignSession

output = Path('build/relief-smoke')
output.mkdir(parents=True, exist_ok=True)
rules = json.loads(Path(__file__).with_name('rules.json').read_text())
session = CampaignSession([Path('game/data/campaigns/208-10.json')], record_journal=False)


def command(name, **params):
    session.command(name, params, session.revision)


def write(filename):
    snapshot = session.export_save(compact=True)
    (output/filename).write_text(json.dumps(snapshot, ensure_ascii=False, separators=(',', ':')))
    session.load_save(snapshot, session.revision)
    assert snapshot == session.export_save(compact=True)


command('new', faction='observer', full_world=True, seed=228, **rules)
command('observer_control', faction='wu')
state = session.game.state
actor = next(i for i in state.cities['xindu'].roster.officer_ids if state.officers[i].troops)
command('depart', source='xindu', target='hepu', officers=[actor], route_mode='sea')
command('observer_control', faction='observer')
write('sim.json')
for turn in range(2, 5):
    command('observe_turn')
    write(f'turn{turn}.json')
state = session.game.state
unit = next(m for m in state.extension['travel']['marches'] if actor in m['officers'])
call, = (r for r in unit['supply']['refills'] if r['kind'] == 'coast')
raid, = unit['supply']['coastal_raids']
assert (call['source'],call['grain'],call['tick']) == ('kuaiji',30,13)
assert (raid['coast'],raid['lost'],state.officers[actor].troops) == ('gaoliang',8,391)
