"""Compare equal severity inputs and real front-line receipts with a fixed clock."""
import json

from remake import historical_disasters as history, regional_hazards as regional
from test_remake_historical_disasters import campaign

for month in (3, 10):
    for kind in regional.NAMES:
        old = regional.crop_rates(kind, month)
        new = regional.crop_rates(kind, month, True)
        assert all(a < b for a, b in zip(old, new))
        print(json.dumps(dict(month=month, kind=kind, old=old, new=new)))

for winter in (False, True):
    settings = dict(weather_rules_version=23, weather_forecast_version=231) if winter else {}
    for version in (12, 13):
        for depart in (False, True):
            case = campaign('208-10', version=version, **settings)
            case.at(6)
            if depart:
                case.order('depart', source='nanjun', target='jiangxia', officers=[100], route_mode='land')
            case.advance()
            state = case.session.game.state
            receipt, = history.ledger(state)
            troops = {k:v[2] for k,v in receipt['basis'].items() if v[2]}
            pct = 25 if version == 13 else 10
            loss = sum(min(n-1, (n*pct+99)//100) for army in troops.values() for n in army)
            assert history.details(receipt)['troops'] == loss
            assert sum(v['troops'] for v in history.view(state)[0]['cities'].values()) == loss
            case.reload(True)
            print(json.dumps(dict(version=version, seed=1, winter=winter, depart=depart,
                                  troops=troops, exposed=sum(map(sum, troops.values())), loss=loss)))
