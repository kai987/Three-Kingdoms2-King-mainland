"""From the release code checkout, replay RAW/paired/GROUP/CASE and emit true return-sea passages."""
import argparse
from collections import Counter
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd() / 'tools/economy-balance'))
from common import to_json
from remake import logistics, winter_travel
from remake.campaign import digest, verified_save_content
from v3081_observe import engine
from v3085_results import lines
from v3086_results import read
from v3087_results import METRICS


def replay(directory, output):
    opening=read(directory/'opening.json.gz')
    game=engine(opening['scenario'].removeprefix('mainland'))
    game.load_save(opening,0)
    passages=[]
    original=logistics.advance_supply

    def advance(g,state,row,*args,**kw):
        leg=row['journeys'][-1]
        bag=leg['supply']
        start=winter_travel.work(bag)
        returning=row['delivery_done'] and row['status']=='returning'
        result=original(g,state,row,*args,**kw)
        end=winter_travel.work(bag)
        if returning and end>start:
            left=0
            for piece in leg['quote']['routes']:
                right=left+piece['days']*winter_travel.QUANTA
                overlap=min(right,end)-max(left,start)
                if piece['mode']=='sea' and overlap>0:
                    passages.append(dict(convoy=row['id'],tick=kw['absolute_tick'],road=piece['id'],work=overlap))
                left=right
        return result

    rows=list(lines(directory/'turns.jsonl.gz'))
    with patch.object(logistics,'advance_supply',advance):
        for rec in rows:
            game.command('observe_turn',{},game.revision)
            world=game.to_dict()
            assert digest(world)==rec['world'] and world['rng']==rec['rng']
    active=verified_save_content(read(directory/'end.json.gz'))['state']['extension']['logistics']['convoys']
    ids={r['convoy'] for r in passages}
    amounts=Counter()
    for rec in rows:
        for key,values in rec['by_convoy'].items():
            if int(key) in ids:
                amounts.update(values)
    summary={k:amounts[k] for k in METRICS}
    summary.update(open_at_cutoff=sum(c['id'] in ids for c in active),
                   waiting_at_cutoff=sum(c['id'] in ids and c['status']=='waiting' for c in active))
    to_json(output,dict(checked_turns=len(rows),cohort='positive physical progress on a sea-coded leg after delivery and while returning',
                        ids=sorted(ids),whole_lifecycle=summary,passages=passages))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path);p.add_argument('output',type=Path)
    opts=p.parse_args()
    replay(opts.input,opts.output)
