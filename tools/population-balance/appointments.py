"""Detect a fillable but vacant military office in the 184 opening."""
import json
from pathlib import Path

from remake import operations, domestic
from remake.session import CampaignSession
from run import PLAN

options = (json.loads(Path(PLAN['rules']).read_text())
           | json.loads(Path(PLAN['options']).read_text())['options']
           | PLAN['override'] | dict(seed=18402, operational_rules=23))
session = CampaignSession([Path('game/data/campaigns/184-02.json')],record_journal=False)
session.command('new',options,0)
game = session.game
game.view = lambda: {}
for step in range(1,25):
    game.command('observe_turn',{},game.revision)
    state = game.state
    away = domestic._away_officers(game,state)
    for owner,post in state.extension['domestic']['factions'].items():
        if (post['military'] is None and type(post['civil']) is int
                and owner not in state.extension['ended_factions']):
            people = domestic._available(state,owner,domestic._owned_ids(state,owner),away)
            if len(people)>=2:
                print(step,owner,len(people),post['civil'],sum(operations.command_id(state,k) for k in people))
