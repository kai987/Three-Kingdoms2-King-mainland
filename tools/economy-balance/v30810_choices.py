"""Reconcile naturally selected alternatives with the real commit and every recorded world."""
import argparse
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from common import to_json
from remake import monsoon_followup, transport_coordination
from v3089_books import verify


def audit(folder, out):
    proposals, selections = [], Counter()
    pending = {}
    choose, commit = monsoon_followup.alternative, transport_coordination._commit

    def observed(first, candidates, *, efficient):
        chosen = choose(first, candidates, efficient=efficient)
        if first.followup_bounds and first.followup_bounds[0]:
            selections['additional_sea_quotes_selected'] += 1
        if chosen is not first:
            pending[id(chosen)] = (first,chosen)
        return chosen

    def actual(game,state,row):
        item = pending.pop(id(row),None)
        result = commit(game,state,row)
        if item:
            first,selected = item
            proposals.append(dict(turn=state.turn, owner=row.demand.owner, city=row.target,
                original=transport_coordination._row_view(first), original_bounds=first.followup_bounds,
                substitute=transport_coordination._row_view(selected), substitute_bounds=selected.followup_bounds,
                accepted=result[0], spent=result[1], rejection=result[2]))
        return result

    with patch.object(monsoon_followup,'alternative',observed), patch.object(transport_coordination,'_commit',actual):
        verify(folder,out/'books')
    to_json(out/'decisions.json',dict(selections=dict(selections),changes=proposals,
                                     uncommitted=len(pending)))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    audit(args.folder,args.out)
