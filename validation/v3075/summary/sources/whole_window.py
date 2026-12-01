"""Run from a matching code checkout with PYTHONPATH=tools/economy-balance."""
import argparse
import json
from pathlib import Path

from v3075_screen import opening, write
from remake import personnel_reservation, transport_coordination
from remake.campaign import digest
from remake.march_core import backend_status

p=argparse.ArgumentParser()
p.add_argument('baseline', type=Path)
p.add_argument('output', type=Path)
args=p.parse_args()
reference=json.loads((args.baseline/'result.json').read_text())
game=opening(reference['date'],reference['seed'])
personnel_reservation.configure(game.state,personnel_reservation.VERSION)
game.validate(game.state)
turns=[]
decisions=[]
def record(event,row):
    if event=='personnel_reservation':
        decisions.append(row)
with transport_coordination.observing(record):
    for expected in json.loads((args.baseline/'turns.json').read_text()):
        game.command('observe_turn',{},game.revision)
        state=game.to_dict()
        assert state['extension'].pop(personnel_reservation.FIELD)==3075
        row=dict(turn=game.state.turn,world=digest(state),rng=[game.state.rng.state,game.state.rng.draws])
        turns.append(dict(**row,equal=row==expected))
write(args.output,dict(scenario=reference['date'],seed=reference['seed'],backend=backend_status()['engine'],
                       decisions=decisions,turns=turns))
