"""Hot reads may share modules, never answers from an earlier action."""
import builtins
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import battle_grid, city_economy, facilities, march_core, route_hazards, troop_types


class HotLookups(unittest.TestCase):
    def test_standalone_travel_import(self):
        # Importing envoys too early loops back to travel.reading_marches.
        subprocess.run([sys.executable, '-B', '-c', 'import remake.travel; import remake.campaign'],
                       cwd=ROOT / 'source', check=True)

    def test_live_levels_affinity_and_backend_without_repeat_imports(self):
        city = {'town': 1}
        officer = SimpleNamespace(person_id='test', profile=SimpleNamespace(terrain_affinity=0))
        state = SimpleNamespace(extension={'facilities': {'cities': {'x': city}}}, officers={1: officer})
        data, leg = {'travel_hazards': {}}, {'from': 'x', 'to': 'y', 'one_way': True}
        imported = []
        original = builtins.__import__

        def watch(name, globals=None, locals=None, fromlist=(), level=0):
            if globals and globals.get('__name__') in (city_economy.__name__, battle_grid.__name__,
                                                       route_hazards.__name__):
                imported.append((name, fromlist))
            return original(name, globals, locals, fromlist, level)

        with (patch.object(troop_types, 'effective_affinity', side_effect=[0, 2]) as affinity,
              patch.object(march_core, 'enabled', side_effect=[False, True]) as enabled,
              patch.object(march_core, 'invoke', return_value=True) as invoke,
              patch.object(builtins, '__import__', watch)):
            for i in range(2):
                city['town'] = i + 1
                self.assertEqual(city_economy.town_level(None, state, 'x'), i + 1)
                cost = battle_grid.movement_cost(state, {'id': 1, 'troops': 600}, 1)
                self.assertEqual(cost, battle_grid.MOVEMENT_COSTS[2*i][1][1])
                self.assertEqual(route_hazards.route_allowed(data, leg, 'y', 'x'), bool(i))
        self.assertEqual(imported, [])
        self.assertEqual(affinity.call_count, 2)
        self.assertEqual(enabled.call_count, 2)
        invoke.assert_called_once_with('allowed', data=data, route=leg, source='y', target='x')

    def test_missing_town_still_uses_opening_data(self):
        game = SimpleNamespace(catalog=SimpleNamespace(data={}))
        with patch.object(facilities, 'opening_view', return_value={'town': 3}) as opening:
            for state in (None, SimpleNamespace(extension={})):
                self.assertEqual(city_economy.town_level(game, state, 'x'), 3)
        self.assertEqual(opening.call_count, 2)
