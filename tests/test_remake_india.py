"""South Asian campaign dates, old saves and the late Kanchi report."""
from pathlib import Path
from unittest import TestCase

from remake import historical_campaigns, history_arc, india, survey_march, world_campaign as world
from remake.campaign import Campaign
from remake.session import CampaignSession

DATA = Path(__file__).resolve().parents[1]/'game/data/campaigns'
KEY = history_arc.kind('pallava')


class SouthAsia(TestCase):
    def session(self, date):
        return CampaignSession([DATA/(date+'.json')],record_journal=False)

    def test_full_openings_and_saves(self):
        for date,realm in [('208-10','realm_paithan'),('225-07','realm_vijayapuri'),('249-01','realm_ujjain')]:
            s=self.session(date)
            s.command('new',dict(faction=realm,full_world=True,seed=563),0)
            t=s.game.state
            self.assertNotIn('realm_pallava',s.game.catalog.factions)
            self.assertEqual(t.cities['vijayapuri'].owner,
                             'realm_paithan' if date=='208-10' else 'realm_vijayapuri')
            self.assertEqual(t.cities['ujjain'].owner,'realm_ujjain')
            self.assertEqual(t.cities['paithan'].owner,'realm_paithan')
            self.assertEqual(len({tuple(p['profile'][k] for k in ('martial_strength','intellect','virtue'))
                                  for p in s.game.catalog.data['people'] if p['person_id'].startswith('world-')}),
                             144 + int(date in ('208-10','225-07')))
            save=s.export_save(compact=True)
            s.load_save(save,s.revision)
            self.assertEqual(save,s.export_save(compact=True))

    def test_v9_identity_and_legacy_load(self):
        self.assertEqual(world.identity('563',9),'8f5b44a588e819fcec65acb308db636fa811931fb2d6204094408c3fc8f0206a')
        s=self.session('225-07')
        original=world.expand(s.game.catalog,s._world_pack,legacy=9)
        for catalog in (original,survey_march.apply(original)):
            old=Campaign(catalog,record_journal=False)
            old.command('new',dict(faction='realm_taxila',seed=563),0)
            save=old.export_save(compact=True)
            s.load_save(save,s.revision)
            self.assertEqual(save,s.export_save(compact=True))
            self.assertEqual(s.game.catalog.data['xiyu_station'],'haitou')
            self.assertFalse(s.game.state.cities.keys() & india.SITES.keys())

    def test_no_report_in_core_world_or_after_loss(self):
        for full in (False,True):
            s=self.session('225-07')
            s.command('new',dict(faction='observer',full_world=full,seed=563),0)
            t=s.game.state
            t.year,t.month=300,1
            if full:
                t.cities['vijayapuri'].owner='realm_ujjain'
            history_arc.finish(s.game,t)
            self.assertNotIn(KEY,t.extension.get(history_arc.RECEIPTS,{}))

    def test_kanchi_in_both_successions_and_observer(self):
        # Isolate the event clock without simulating a century of conquests.
        for date,player in [('208-10','observer'),('225-07','realm_vijayapuri'),('249-01','realm_taxila')]:
            s=self.session(date)
            s.command('new',dict(faction=player,full_world=True,seed=563),0)
            g=s.game
            t=g.state
            before={k:c.owner for k,c in t.cities.items()}
            t.year,t.month=299,12
            self.assertNotIn(KEY,[r.kind for r in history_arc._due(g,t)])
            t.year,t.month=300,1
            t.turn=1+((300-int(date[:3]))*12+1-int(date[-2:]))*3
            if player=='realm_vijayapuri':
                self.assertIn(KEY,[r['kind'] for r in history_arc.view(g,t)])
                history_arc.execute(g,t,dict(kind=KEY,branch='record'))
            history_arc.finish(g,t)
            history_arc.finish(g,t)
            rows=[r for r in t.extension['events']['items'] if r['kind']==KEY]
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['factions'],[before['vijayapuri']])
            self.assertEqual(before,{k:c.owner for k,c in t.cities.items()})
            historical_campaigns.validate_event(g.catalog,t,rows[0])
            history_arc.validate(g.catalog,t,t.extension[history_arc.RECEIPTS])
            t.year=301
            self.assertNotIn(KEY,[r.kind for r in history_arc._due(g,t)])
