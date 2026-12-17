"""Exercise the shipped rule selection in addition to the paired experiment."""
import json
import subprocess
from unittest.mock import patch

from sample import campaign, epidemics, historical_disasters, root


def web_rules():
    raw = subprocess.check_output(['node', '-e', """
const src = require('node:fs').readFileSync('game/app.js', 'utf8');
const start = src.indexOf('function newCampaignRules()');
const end = src.indexOf('function selectFaction()', start);
if (start < 0 || end < 0) throw Error('Missing new campaign setup');
const rules = require('node:vm').runInNewContext(src.slice(start,end)+';newCampaignRules()');
console.log(JSON.stringify(rules));
"""], cwd=root)
    return json.loads(raw)


if __name__ == '__main__':
    settings = web_rules()
    version = settings.pop('disaster_rules_version')
    assert version == 17
    case = campaign('217-07', 'wei', version=version, **settings)
    for turn, expected in ((13, 8), (16, 20), (19, 34), (22, 34), (25, 34)):
        game = case.session.game

        def settle_calendar(state, payload):
            game._complete_turn(state)
            game._reconcile_factions(state)

        # Use the actual command envelope for daily freight and payroll.
        # Only discretionary AI orders are held fixed in this check.
        with patch.object(game, '_expanded_ai', side_effect=settle_calendar):
            while game.state.turn < turn:
                case.order('end_turn')
                case.order('ai', turn=game.state.turn)
                if game.state.phase == 'arrivals':
                    case.order('arrivals')
        state = game.state
        assert state.turn == turn
        towns = historical_disasters.ledger(state)[-1]['basis']
        assert len(towns) == expected
        assert all(epidemics.active(state, key)['cause'] == 'jianan' for key in towns)
        if turn == 22:
            row = case.session.view()['catalog']['map_epidemics']['cities']['wei']
            assert row['phases'] == ['peak'] and row['duration']==18 and row['level']==4
            print('Wei peak', row['rate_percent'], row['crop'], row['trade'], row['spirit'])
        case.reload(True)
        print(f'v{version} shipped defaults, turn {turn}, {len(towns)} cities, compact save OK')
