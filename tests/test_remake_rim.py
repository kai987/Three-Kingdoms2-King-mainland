"""Live towns, late openings and immutable pre-expansion saves."""
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from remake import civil_staff, world_campaign as world
from remake.campaign import Campaign
from remake.session import CampaignSession

DATA = Path(__file__).resolve().parents[1]/'game/data/campaigns'


class RimCampaign(TestCase):
    def test_runan_officer_and_territories_change_only_on_new_game(self):
        s = CampaignSession([DATA/'200-01.json',DATA/'249-01.json'],record_journal=False)
        with patch.object(world,'expand',wraps=world.expand) as expanded:
            for i,(key,leader) in enumerate((('mainland200-01','realm_taxila'),('mainland249-01','realm_balkh'),
                                              ('mainland200-01','realm_taxila')),1):
                raw=s.world_catalog(s.catalogs[key])
                c=s.surveyed_catalog(raw)
                s.command('new',dict(faction=leader,full_world=True,scenario=key,seed=207),s.revision)
                self.assertIs(raw,s.world_catalog(s.catalogs[key]))
                self.assertIs(c,s.game.catalog)
                self.assertEqual(expanded.call_count,i)
                self.assertEqual(s.game.state.cities['balkh'].owner,leader)
                self.assertEqual('realm_balkh' in c.factions,leader=='realm_balkh')
                has_qubei = key == 'mainland200-01'
                self.assertEqual('world-xiongnu-guard' in c.ids, has_qubei)
                self.assertEqual(len(c.by_id),len(s.catalogs[key].by_id)+154+int(has_qubei))
                if key=='mainland200-01':
                    self.assertEqual(c.by_id[1199]['name'],'蔡阳')
                self.assertNotIn('balkh',s.catalogs[key].map_cities)

    def test_offers_hire_depart_and_reload(self):
        s=CampaignSession([DATA/'208-10.json'],record_journal=False)
        with patch.object(civil_staff,'_offer',wraps=civil_staff._offer) as offer:
            s.command('new',dict(faction='realm_selenga',full_world=True,seed=2026),0)
            t=s.game.state
            s.view()
            civil_staff.synchronize(s.game,t,opening=True)
            calls=[c.args[2].id for c in offer.call_args_list if c.args[2].id in world.RIM]
            self.assertCountEqual(calls,world.RIM)
        row=t.extension['civil_staff']['cities']['selenga']
        clerk=row['candidate']['id']
        gold=t.cities['selenga'].gold
        guard=t.cities['selenga'].roster.officer_ids[1]
        s.command('hire_staff',dict(city='selenga',candidate=clerk),s.revision)
        self.assertEqual(s.game.state.cities['selenga'].gold,gold-civil_staff.RULES['hire_gold'])
        s.command('depart',dict(source='selenga',target='tuul',officers=[guard]),s.revision)
        save=s.export_save(compact=True)
        s.load_save(save,s.revision)
        self.assertEqual(save,s.export_save(compact=True))
        self.assertIn(clerk,s.game.state.cities['selenga'].roster.officer_ids)
        # A marching army reserves its home roster slot until arrival.
        self.assertIn(guard,s.game.state.cities['selenga'].roster.officer_ids)
        self.assertEqual(s.game.state.extension['travel']['marches'][0]['officers'],[guard])
        self.assertEqual(s.game.state.extension['travel']['marches'][0]['target'],'tuul')

    def test_v6_uses_its_own_geography_and_people(self):
        s=CampaignSession([DATA/'208-10.json'],record_journal=False)
        v6=Campaign(world.expand(s.game.catalog,s._world_pack,legacy=6),record_journal=False)
        v6.command('new',dict(faction='realm_taxila',seed=2026),0)
        save=v6.export_save(compact=True)
        s.load_save(save,s.revision)
        self.assertEqual(save,s.export_save(compact=True))
        self.assertFalse(world.RIM & s.game.state.cities.keys())
        self.assertEqual(s.game.catalog.rules.runtime_capacity,1200)
