"""Replay against PYTHONPATH's checkout. Use an identical game/data directory."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch
from remake import session, survey_march, world_campaign
from remake.campaign import Campaign, Catalog, digest

parser = argparse.ArgumentParser()
parser.add_argument('--court-policy', action='store_true')
options = parser.parse_args()
path = Path('game/data/campaigns/184-02.json')
rows = {}
for opening, flags in [('original', {}), ('youzhou', dict(playable=True, previous_han=True)),
                       ('court', dict(playable=True))]:
    for full in [False, True]:
        catalog = Catalog(path, **flags)
        if full:
            catalog = world_campaign.expand(catalog, world_campaign.additions(catalog.data))
        game = Campaign(survey_march.apply(catalog), record_journal=False)
        game.command('new', dict(faction='han', seed=18402, full_world=full), 0)
        saved = game.export_save()
        target = session.CampaignSession([path], record_journal=False)
        with patch.object(session, 'Catalog', wraps=Catalog) as loads:
            view = target.load_save(saved, target.revision)
        assert target.export_save() == saved
        assert target.game.to_dict() == game.to_dict()
        row = dict(catalogs=loads.call_count, save=digest(saved), view=digest(view),
                   state=digest(target.game.to_dict()))
        if opening == 'court' and options.court_policy:
            # The earlier release had a null library entry for these three
            # policies. Validate every new value before comparing the rest.
            prior = deepcopy(view)
            ids = {'historical-han-' + name for name in ('ling', 'shao', 'xian')}
            for person in prior['catalog']['library']:
                if person['person_id'] in ids:
                    assert person['initialization'] == dict(schema='tk2-officer-initialization-v1',
                        health=80, default_loyalty=80, source_loyalty=None)
                    ids.remove(person['person_id'])
                    person['initialization'] = None
            assert not ids
            row['prior_view'] = digest(prior)
        rows[f'{opening}-{"world" if full else "core"}'] = row
print(json.dumps(dict(cases=rows,unmatched=[],stopped=[]), indent=2, sort_keys=True))
