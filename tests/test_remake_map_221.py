"""Northern seats belong to the campaign. Map aliases only belong to the view."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake.campaign import Campaign, Catalog, GameError, digest
from remake.map_presentation import map_names
from remake.session import CampaignSession


SCENARIO = ROOT / 'game/data/campaigns/217-07.json'
# Published Map 2.20 catalog bytes, independent of the upgrade helper.
PREVIOUS = '397955e5e6d3a79e1dc8cf27d3f81048d20624f412b6e00e09f6572c6743bfe0'


class NorthernDistrictTests(unittest.TestCase):
    def test_opening_labels_reused_but_not_shared_with_callers(self):
        session = CampaignSession([SCENARIO])
        with patch('remake.session.map_names', wraps=map_names) as resolve:
            opening = session._scenario_previews()[0]
            opening['map_names']['shuofang'] = 'changed'
            fresh = session._scenario_previews()[0]
            self.assertEqual(resolve.call_count, 1)
            self.assertEqual(fresh['map_names']['shuofang'], '朔方')
            self.assertEqual(fresh['city_names']['shuofang'], '临戎')
            self.assertNotIn('wei', fresh['map_names'])
            self.assertEqual(fresh['city_names']['wei'], '邺')
            live = session.view()['catalog']
            self.assertEqual(live['map_names'], fresh['map_names'])
            self.assertEqual(resolve.call_count, 2)

    def test_legacy_records_added_only_on_first_upgrade(self):
        game = Campaign(Catalog(SCENARIO))
        game.state = game._new('wei', 221)
        old = game.export_save()
        old['catalog_sha256'] = PREVIOUS
        state = old['state']
        ext = state['extension']
        for key in ('dingxiang', 'shangjun'):
            state['soldiers']['initial'] -= state['cities'][key]['reserves']
            del state['cities'][key]
            del ext['grain_market'][key]
            for group in ('civil_staff', 'domestic', 'logistics', 'treasury', 'facilities', 'city_development'):
                del ext[group]['cities'][key]
        del old['checksum']
        with patch.object(game, '_add_northern_seats', wraps=game._add_northern_seats) as upgrade:
            game.load_save(dict(old, checksum=digest(old)), game.revision)
            for key in ('dingxiang', 'shangjun'):
                self.assertEqual(game.state.cities[key].owner, 'neutral')
                self.assertEqual(game.state.extension['treasury']['cities'][key]['treasure'], 0)
            current = game.export_save(compact=True)
            game.load_save(current, game.revision)
            self.assertEqual(current, game.export_save(compact=True))
            self.assertEqual(upgrade.call_count, 1)

    def test_missing_current_and_duplicate_legacy_city_are_rejected_atomically(self):
        game = Campaign(Catalog(SCENARIO))
        game.state = game._new('wei', 221)
        expected, revision = game.export_save(), game.revision
        for scenario in ('missing', 'duplicate', 'unknown'):
            with self.subTest(scenario=scenario):
                save = game.export_save()
                if scenario == 'missing':
                    del save['state']['cities']['shangjun']
                else:
                    save['catalog_sha256'] = PREVIOUS if scenario == 'duplicate' else '0' * 64
                del save['checksum']
                with self.assertRaises(GameError):
                    game.load_save(dict(save, checksum=digest(save)), revision)
                self.assertEqual(revision, game.revision)
                self.assertEqual(expected, game.export_save())
