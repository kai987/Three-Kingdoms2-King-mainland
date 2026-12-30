"""Write deterministic Disaster 1.6 route and battle receipts to stdout.

Optional --example PATH writes a new compact playable save just before the
player chooses a response. Refuse to overwrite a file. No network or AI rolls
are needed to generate the field examples.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
from test_remake_seismic_damage import FieldDamage
from remake import road_disasters as roads, seismic_field as field, treasures


def record(case, **observations):
    game = case.session.game
    state = game.state
    report = dict(seed=state.seed, turn=state.turn, version=state.extension[roads.POOL]['version'],
                  case=observations, blocked=sorted(roads.blocked(state)),
                  field=field.view(game,state) if field.enabled(state) else None)
    print(json.dumps(report,ensure_ascii=False,sort_keys=True,separators=(',',':')),flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--example', type=Path)
    options = parser.parse_args()
    FieldDamage.setUpClass()
    case = FieldDamage()
    session = case.session
    for version in (6,7):
        for convoy in (False,True):
            case.open(32853,version)
            case.until(13)
            case.send(convoy,'hanzhong','zitong',937)
            t = case.until(14)
            (kind,row,journey), = field.columns(t)
            record(case, kind=kind, troops=t.officers[937].troops, cargo=row.get('cargo'),
                   days=journey['supply']['route_days'])
            case.reload(True)
    for turn in (13,14,15):
        case.open(116863,7)
        case.until(turn)
        case.send(False,'shujun','zhuti',924)
        case.until(16)
        record(case, departure=turn)
        case.reload(True)
    for convoy in (False,True):
        t = case.blocked(convoy)
        saved = session.export_save(compact=True)
        if options.example and not convoy:
            with options.example.open('x', encoding='utf-8') as f:
                json.dump(saved,f,ensure_ascii=False,sort_keys=True,separators=(',',':'))
        unit, = field.view(session.game,t)['units']
        for action in ('wait','repair','detour','retreat'):
            session.load_save(saved,session.revision)
            case.order('field_response',kind=unit['kind'],unit=unit['unit'],action=action)
            case.reload(True)
            record(case, action=action, gold=session.game.state.cities['qianwei'].gold)
            delivery = None
            for turn in range(17,31):
                state = case.until(turn)
                rows = list(field.columns(state))
                if turn == 19 and not convoy and action == 'wait':
                    record(case, migration=True)
                if not rows:
                    break
                if convoy and rows[0][1]['delivery_done'] and delivery is None:
                    delivery = dict(turn=turn, cargo=rows[0][1]['delivered'])
            home, = [c.id for c in state.cities.values() if 924 in c.roster.officer_ids]
            record(case, kind=unit['kind'], action=action, delivery=delivery, home=home, remaining=len(rows))
            assert not rows and home == ('shujun' if convoy or action=='retreat' else 'zhuti')
            assert bool(delivery) == (convoy and action!='retreat')
            case.reload(True)
    case.open(24670,7,'ma_teng',public_granary_version=1)
    game = session.game
    state = game.state
    game._start_expanded_battle(state,state.cities['anding'],state.cities['jingzhao'],[968])
    treasures.synchronize(game,state)
    game._end_tactical_side(state)
    game._end_tactical_side(state)
    game.validate(state)
    record(case, tactical_day=state.battle['round'])
    case.reload(True)


if __name__ == '__main__':
    main()
