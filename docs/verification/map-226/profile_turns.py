"""Print counts only. Run with the desired checkout as the working directory."""
import cProfile
from pathlib import Path
import pstats
import sys

sys.path.insert(0, str(Path.cwd() / 'source'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'map-225'))
from check import CampaignSession, SEED, RULES
from turns import CASES

profile = cProfile.Profile()
for scenario, full in CASES:
    session = CampaignSession([Path('game/data/campaigns') / (scenario+'.json')], record_journal=False)
    session.command('new', dict(seed=SEED, faction='observer', full_world=full, **RULES), 0)
    with profile:
        for _ in range(3):
            session.command('observe_turn', {}, session.revision)
            session.export_save(compact=True)
for (path, _, method), stats in sorted(pstats.Stats(profile).strip_dirs().stats.items()):
    if (path, method) in {
        ('battle_grid.py', '_paths'), ('battle_grid.py', 'movement_cost'),
        ('battle_grid.py', 'movement_costs'), ('route_network.py', 'denied'),
        ('route_network.py', 'attack_denied'), ('campaign.py', 'to_dict'),
        ('compact_save.py', 'pack'),
    }:
        print(path, method, stats[1])
