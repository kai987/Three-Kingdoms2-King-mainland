"""Replay against PYTHONPATH's checkout. Use an identical game/data directory."""
import json
from pathlib import Path
from unittest.mock import patch
from remake import session, survey_march, world_campaign
from remake.campaign import Campaign, Catalog, digest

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
        rows[f'{opening}-{"world" if full else "core"}'] = dict(catalogs=loads.call_count,
            save=digest(saved), view=digest(view), state=digest(target.game.to_dict()))
print(json.dumps(dict(cases=rows,unmatched=[],stopped=[]), indent=2, sort_keys=True))
