"""Run from the repository root with PYTHONPATH=source:tests."""
from copy import deepcopy
from types import SimpleNamespace
import json, unittest
from pathlib import Path
from unittest.mock import patch
from remake import battle_grid as grid, battle_survey as survey
from remake.campaign import Campaign, Catalog
from remake.world_campaign import additions
from campaign_fixtures import controlled_catalog


def fresh(manual=False):
    game=Campaign(controlled_catalog())
    game.command('new',dict(seed=2026,faction='shu',battle_rules_version=536),0)
    s=game.state
    game._start_expanded_battle(s,s.cities['xiangyang'],s.cities['nanyang'],[146],manual_deployment=manual)
    return game


class Checks(unittest.TestCase):
    def test_531_atlas(self):
        for city in ('hanzhong','nanjun','jiangxia','selenga','kabul'):
            i=survey.atlas()['dates']['20810'][city]
            t=survey.field('gis-'+str(i))['survey']
            print(city,i,t['climate'],[t['tiles'].count(str(c)) for c in range(6)],len(t['roads']))
        count=total=0
        ids=set()
        for folder in ('campaigns','supplements'):
            base=Path('game/data')
            for file in json.loads((base/folder/'index.json').read_text())['catalogs']:
                data=json.loads((base/file).read_text())
                keys=set(data['active_cities'])|{c['id'] for c in additions(data)['cities']}
                ids.update(keys)
                catalog=SimpleNamespace(data=data)
                for city in keys:
                    key=survey.identity(catalog,city)
                    f=survey.field(key)
                    self.assertEqual(f['survey']['tiles'].count('5'),1)
                    self.assertEqual(len(f['survey']['tiles']),589)
                    for direction in ('north','south','east','west'):
                        group=[p for side in survey.SIDES for p in survey._zone(key,direction,side)[:10]]
                        self.assertEqual(len(set(group)),20,(key,city))
                    total+=1
                count+=1
        print(count,total,len(ids))
        self.assertEqual((count,total,len(ids)),(30,6310,228))

    def test_531_deployment(self):
        for manual in (False,True):
            g=fresh(manual)
            b=g.state.battle
            ctx=grid.view(g,g.state,b)
            self.assertEqual(ctx['deployment']['policy'],'survey')
            self.assertIn('survey',ctx)
            self.assertEqual(bool(ctx['placement'] and ctx['placement']['pending']),manual)
            before=g.export_save()
            other=Campaign(g.catalog)
            other.load_save(before,0)
            self.assertEqual(other.export_save(),before)
            grid.validate(g,g.state,b)

if __name__=='__main__':unittest.main(verbosity=2)
