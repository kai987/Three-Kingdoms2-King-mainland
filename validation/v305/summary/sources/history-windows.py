"""Recompute the original and extended historical windows from V305 raw events."""
from argparse import ArgumentParser
from pathlib import Path

from v305_verify import csv_file, events, read_json, read_save, verify_run


def inspect(state, key):
    kind, ident, owner=key
    units=state['extension']['logistics']['convoys'] if kind=='convoy' else state['extension']['travel']['marches']
    row=next((row for row in units if (row['owner'],row['id'])==(owner,ident)),None)
    if row is None:
        return dict(active_unit=False,troops=None,city=None,route=None,rations=None,cargo=None,officers=None)
    journey=row['journeys'][-1] if kind=='convoy' else row
    supply=journey['supply']
    city=journey['quote']['path'][0] if not supply['route_days'] else None
    distance=0
    for leg in journey['quote']['routes']:
        distance+=leg['days']
        if supply['route_days']==distance:
            city=leg['to']
    return dict(active_unit=True,troops=sum(state['officers'][str(ident)]['troops'] for ident in row['officers'])
                       +(row['cargo']['reserves'] if kind=='convoy' else 0),
            city=city,route=journey['quote']['path'],rations=supply['remaining'],
            cargo=row['cargo']['grain'] if kind=='convoy' else 0,officers=row['officers'])


def main(raw,output):
    rows=[]
    for meta in read_json(raw/'completed.json'):
        verify_run(raw,meta)
        case=meta['case']
        label=case['id']
        path=raw/label
        opening,_,_=read_save(path/'opening.save.json.gz')
        terminal,_,_=read_save(path/'terminal.save.json.gz')
        focus=tuple(case['focus'])
        relevant=[row for row in events(path/'events.jsonl.gz') if
                  (row.get('unit_kind'),row.get('unit_id'),row.get('owner'))==focus]
        for label, snapshot in [('original',path/'original-window-end.save.json.gz'),
                                ('extended',path/'terminal.save.json.gz')]:
            if label=='extended' and terminal['turn']==case['raw_window_stop']:
                continue
            final,_,_=read_save(snapshot)
            stop=(final['turn']-1)*10
            meals=[r for r in relevant if r['kind']=='unit_meal_settled' and r['tick']<=stop]
            receipt=[r for r in relevant if r['kind']=='convoy_event' and r['event']=='transport_returned'
                     and r['reason']=='returned' and r['clock']<=stop]
            rows.append(dict(case=case['id'],window=label,unit_kind=focus[0],unit_id=focus[1],owner=focus[2],
                opening_turn=opening['turn'],closing_turn=final['turn'],sha256=case['input_sha256'],
                original_people=inspect(opening,focus)['troops'],
                original_rations=inspect(opening,focus)['rations'],
                due=sum(r['required_grain'] for r in meals),paid=sum(r['paid_grain'] for r in meals),
                missing=sum(r['missing_grain'] for r in meals),hunger_days=sum(r['hunger_day'] for r in meals),
                losses=sum(r['losses'] for r in meals),
                actual_city_grain=sum((r['refill'] or {}).get('actual_received_grain',0) for r in meals),
                actual_received_city=receipt[-1]['city'] if receipt else None,terminal=inspect(final,focus)))
    csv_file(output,rows)


if __name__=='__main__':
    reader=ArgumentParser(description=__doc__)
    reader.add_argument('evidence',type=Path)
    reader.add_argument('output',type=Path)
    args=reader.parse_args()
    main(args.evidence,args.output)
