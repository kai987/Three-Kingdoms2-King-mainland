"""Run from a campaign checkout, using its own modules and opening preset."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

sys.path[:0] = [str(Path.cwd()/p) for p in ('tests','source','game')]
from test_remake_historical_disasters import campaign
from remake import city_development as dev, command_books as books, facilities, grain_units

preset = json.loads(subprocess.check_output(['node','-e',r"""
const source=require('fs').readFileSync('game/app.js','utf8');
const code=source.match(/function newCampaignRules\(\)\{[\s\S]*?\n\}/)[0];
console.log(JSON.stringify(Function(code+';return newCampaignRules()')()));
"""]))
version=preset.pop('disaster_rules_version')
for seat in ('wei','observer'):
    case = campaign('208-10', seat, version=version, **preset)
    case.open(2026,version,seat,lifespan='none',**preset)
    game = case.session.game
    owner = 'wu'
    for mode in ('risk','development','legacy','ordinary'):
        state = deepcopy(game.state)
        state.phase = 'ai'
        if mode=='legacy':
            state.extension['road_disasters']['version']=17
        city = state.cities['danyang']
        rows = state.extension['city_development']['cities']
        if mode=='risk':
            rows[city.id]['governance']=49
            city.gold=0
            while books.remaining(state, owner)>1:
                books.spend(state,city,'develop_land')
        if mode=='development':
            for k,town in state.cities.items():
                if town.owner==owner:
                    town.gold=5000
                    town.grain=20000
        before = state.rng.draws
        with grain_units.using(state),patch.object(game,'_march_ids',wraps=game._march_ids) as marches, \
                patch.object(facilities,'_battle_ids',wraps=facilities._battle_ids) as battles, \
                patch.object(dev,'synchronize',wraps=dev.synchronize) as sync:
            result=dev.auto_turn(game,state,owner)
            scans=[marches.call_count,battles.call_count,sync.call_count]
            assert not dev.auto_turn(game,state,owner)
        print(json.dumps(dict(seat=seat,mode=mode,governance=rows[city.id]['governance'],scans=scans,
            draws=state.rng.draws-before,books_left=books.remaining(state,owner),
            decisions=[[r['city'],r['development'],r['gain'],r['gold']] for r in result]),sort_keys=True))
    for turn in range(1,4):
        s=game.state
        assert s.turn==turn
        rows=s.extension['city_development']['cities']
        rows['danyang']['governance']=49 if turn==1 else rows['danyang']['governance']
        if seat=='observer':
            case.order('observe_turn')
        else:
            case.order('end_turn')
            case.order('ai',turn=turn)
        if game.state.phase=='arrivals':
            case.order('arrivals')
        print(json.dumps(dict(seat=seat,mode='campaign',turn=game.state.turn,
              phase=game.state.phase,governance=game.state.extension['city_development']['cities']['danyang']['governance'],
              draws=game.state.rng.draws)))
        if game.state.phase=='battle':
            break
    case.reload(True)
