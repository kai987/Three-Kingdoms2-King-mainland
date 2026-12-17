"""Compare deterministic inputs, then sample three real turns without AI orders."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT/'source'), str(ROOT/'tests')]
from remake import historical_disasters as history, seismic_damage as damage, seismic_cascades as cascades
from remake import quake_losses as quake, seismic_recovery as recovery
from test_remake_historical_disasters import campaign


def show(kind, **data):
    print(json.dumps(dict(kind=kind, **data), sort_keys=True, separators=(',',':')))


for version in [13,14]:
    revised = version == 14
    state = SimpleNamespace(extension={'road_disasters':{'version':version}})
    for name in ['jianan','luoyang']:
        rate = history.mortality(state, name)
        n = history.losses(name,[100000,0,[]],rate=rate)[0]
        assert n == {'jianan': [2000,6000], 'luoyang':[5000,15000]}[name][revised]
        show(name, version=version, population=100000, debit=n)
    for preparedness in (0,99,100):
        for wet in [False,True]:
            rate = cascades.illness_risk(wet, preparedness, revised)
            assert rate == (55 if wet else 30)*(100-preparedness) + (
                (5 if wet else 3)*preparedness if revised else 0)
            show('risk', version=version, preparedness=preparedness, wet=wet, basis_points=rate)
    before = dict(damage.MAXIMUM, population=100000,reserves=10000,preparedness=0)
    loss, staff, _ = damage.estimate(0,0,{'illness'},before,
        dict(monthly='',grain=0,damage=0,people=0,level=0),[(10000,80)],revised=revised)
    show('illness',version=version,baseline=before,roster=[[10000,80]],loss=loss,staff=staff)
    with patch.object(quake,'secondary',return_value='none'):
        for degree in range(6,10):
            impact = quake.estimate(None,2,'fixed',10,1,'henan',degree,stock=10000,
                residents=100000,preparedness=0,prior_damage=0,level=0,revised=revised)
            expected = ([200,1200,4000,9000] if revised else [0,600,2000,5000])[degree-6]
            assert impact['population_loss']==expected
            show('evacuation',version=version,intensity=degree,**impact)

for seat in ('wei','observer'):
    case = campaign('208-10',seat,version=14)
    case.open(2,14,seat)
    for turn in (1,2,3):
        state = case.at(turn)
        camp = recovery.sites(state)['hepu']
        journey = camp['flight']['transit']
        assert (camp['waiting'],(journey or {}).get('people',0),camp['moved'].get('cangwu',0)) == (
            (200,0,0),(0,200,0),(0,0,200))[turn-1]
        show('hepu',version=14,seat=seat,sample_turn=turn,seed=2,**camp)
        case.reload(True)
