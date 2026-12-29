"""One month of actual player orders using the web disaster settings."""
import json
import sys
from pathlib import Path

from pairs import PLAN, OUT, digest
from remake.session import CampaignSession
from remake import battle_placement, battle_reinforcements


def run(stage):
    trial = json.loads(Path(PLAN['stage12']).read_text())
    options = json.loads(Path(trial['rules']).read_text()) | trial['options'] | trial['change']
    options.update(faction='shu',disaster_cost_version=1)
    if stage:
        options.update(taxation=stage)
    session = CampaignSession([Path('game/data/campaigns/234-02.json')], record_journal=False)
    def command(kind, **payload):
        session.command(kind,payload,session.revision)
    command('new',**options)
    records = []
    for turn in range(1,5):
        if turn>1:
            command('end_turn')
            for _ in range(100):
                s = session.game.state
                if s.phase=='city':
                    break
                if s.phase=='ai':
                    command('ai',turn=s.turn)
                elif s.phase=='arrivals':
                    command('arrivals')
                else:
                    b = s.battle
                    if s.phase=='result':
                        command('settle',battle_id=b['id'])
                    elif battle_reinforcements.supporting_side(b):
                        command('battle_decline_support',battle_id=b['id'])
                    elif battle_placement.pending(b):
                        actor = battle_placement.view(session.game,s,b)['actor']
                        command('battle_place',battle_id=b['id'],actor=actor,
                                **b['extended']['tactical']['positions'][str(actor)])
                    else:
                        assert s.phase=='battle'
                        command('siege_withdraw' if b['extended'].get('siege') else 'retreat',battle_id=b['id'])
        s = session.game.state
        assert (s.phase,s.turn)==('city',turn),(s.phase,s.turn)
        saved = session.export_save(compact=True)
        records.append([s.turn,s.month,s.day,digest(session)])
        session.load_save(saved,session.revision)
        assert saved==session.export_save(compact=True)
        print(stage,records[-1],flush=True)
    (OUT/f'player{stage}.json').write_text(json.dumps(records)+'\n')


if __name__=='__main__':
    run(int(sys.argv[1]))
