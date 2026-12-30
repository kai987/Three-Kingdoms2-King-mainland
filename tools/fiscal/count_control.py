"""Replay the five control prefixes to recover command costs absent from old frames."""
from collections import Counter
import gzip
import json
from pathlib import Path
from report import SPEC, STAGE, TINY, compare, write
import run
from remake import command_books, tax_service, taxation

assert not Path(tax_service.__file__).resolve().is_relative_to(Path('source').resolve())
plan,spend,order = tax_service.plan,command_books.spend,taxation.order
planning = reducing = False
counts = Counter()


def close(game,state):
    global planning
    planning = True
    try:
        return plan(game,state)
    finally:
        planning = False


def levy(game,state,city,data):
    global reducing
    if not planning or data['action']!='levy':
        return order(game,state,city,data)
    old = state.extension['taxation']['cities'][city.id]['policy']
    new = data['policy']
    reducing = (new['relief']>=old['relief'] and new['cloth']==old['cloth'] and
                all(new[k]<=old[k] for k in ('land','household','service')))
    try:
        return order(game,state,city,data)
    finally:
        reducing = False


def charge(*args,**kwargs):
    cost = spend(*args,**kwargs)
    if planning:
        counts['policyBooks'] += cost
        if reducing:
            counts['routineBooks'] += cost
    return cost


def main():
    tax_service.plan,command_books.spend,taxation.order = close,charge,levy
    run.OUT = Path('build/fiscal/control-prefix')
    run.PLAN['turns'] = TINY['turns']
    assert run.PLAN['options']['seed']==TINY['seed']==SPEC['seeds'][0]
    result = {}
    for key in TINY['keys']:
        counts.clear()
        assert not run.run(STAGE,Path('game/data/campaigns')/(key+'.json'))
        name = Path(str(STAGE))/(key+'.json.gz')
        trial,base = [json.loads(gzip.decompress((path/name).read_bytes()))
                      for path in (run.OUT,compare.DOC/'raw')]
        assert trial['rows']==base['rows'][:TINY['turns']+1] and trial['status']=='complete'
        result[key] = dict(counts,frames=len(trial['rows']),save=trial['save'])
    write(run.OUT/'counts.json',result)


if __name__=='__main__':
    main()
