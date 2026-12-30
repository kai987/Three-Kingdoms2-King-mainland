"""Open and restore each world from the shipped catalogs, then advance Chibi."""
import json
from pathlib import Path
from remake.session import CampaignSession
from remake import battle_survey, strategy
from unittest.mock import patch

base=Path('game/data').resolve()
count=total=0
for folder in ('campaigns','supplements'):
    for file in json.loads((base/folder/'index.json').read_text())['catalogs']:
        session=CampaignSession([base/file],record_journal=False)
        session.command('new',dict(faction='observer',full_world=True,seed=2026,
                        battle_rules_version=536,disaster_rules_version=18),0)
        state=session.game.state
        keys=state.cities
        assert battle_survey.enabled(state)
        for key in keys:
            assert battle_survey.identity(session.game.catalog,key).startswith('gis-')
        save=session.export_save(compact=True)
        session.load_save(save,session.revision)
        assert save==session.export_save(compact=True)
        print(file,len(keys),'restore ok',flush=True)
        if Path(file).stem=='208-10':
            assert strategy.KEY not in session.game.state.extension
            def command(operation,**args):
                session.command(operation,args,session.revision)
            command('observer_control',faction='shu')
            command('strategy',city='jiangxia',action='build',captain=999,hull='tower')
            command('strategy',city='jiangxia',action='sail',mission='blockade',
                    route='nanjun:jiangxia:river',formation='wedge',order='fire')
            command('observer_control',faction='observer')
            with patch.object(strategy,'navy',wraps=strategy.navy) as navy:
                session.command('observe_turn',{},session.revision)
                print('turn',session.game.state.turn,'navy calls',navy.call_count,flush=True)
                assert navy.call_count==1
                ships=session.game.state.extension[strategy.KEY]['fleets']
                assert ships['nanjun']['mission']=='patrol'
                print('patrol',ships['nanjun']['formation'],ships['nanjun']['order'])
                committed=session.export_save(compact=True)
                session.load_save(committed,session.revision)
                assert committed==session.export_save(compact=True) and navy.call_count==1
        total+=len(keys)
        count+=1
print(count,total)
assert (count,total)==(30,6310)
