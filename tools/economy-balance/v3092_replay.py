"""Run exact return checkpoints and independent opening pairs, preserving all unreached receivers."""
import argparse
import hashlib
from contextlib import ExitStack
from pathlib import Path

from common import ROOT, to_json
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3092_inputs import SPEC
from v3092_watch import ReturnWatch


def run(out, game, stop, policy, *, case=None, reference=(), selected_order=None):
    out.mkdir(parents=True,exist_ok=True)
    historical={r['turn']:r for r in reference}
    watch=ReturnWatch(game,policy,case=case,selected_order=selected_order)
    turns=[]
    with ExitStack() as hooks:
        if policy!='plain':
            watch.install(hooks)
        while game.state.turn<=stop:
            watch.turn=game.state.turn
            game.command('observe_turn',{},game.revision)
            s=game.to_dict()
            current=dict(turn=s['turn'],world=digest(s),rng=s['rng'])
            old=historical.get(s['turn'])
            if old and not watch.changes:
                assert (current['world'],s['rng'])==(old['world'],old['rng']),s['turn']
            turns.append(current)
            if case and policy=='normal' and (s['turn'] in (case['decision'],case['decision']+1)
                   or s['turn'] in (67,72) and case['id']==221 or s['turn'] in (97,113,114) and case['id']==346):
                write(out/('turn-'+str(s['turn'])+'.json.gz'),game.export_save(compact=True))
            if game.state.phase=='finished':break
    if case and policy!='plain':
        assert len(watch.quotes)==1,(case,policy,len(watch.quotes))
    write(out/'terminal.json.gz',game.export_save(compact=True))
    write(out/'events.json.gz',watch.events)
    write(out/'quotes.json.gz',watch.quotes)
    to_json(out/'run.json',dict(policy=policy,case=case,turns=turns,changes=watch.changes,
                                battles=game.state.battle_counter))


def fixed(inputs,out,case,policy):
    folder=inputs/case['name']
    ref=read(folder/'prefix.json')
    assert hashlib.sha256((folder/'checkpoint.json.gz').read_bytes()).hexdigest()==ref['checkpoint_sha256']
    g=engine(case['scenario'])
    g.load_save(read(folder/'checkpoint.json.gz'),0)
    run(out/case['name']/policy,g,case['end'],policy,case=case,reference=ref['replay'])


def holdout(out,index,policy,selected_order=None):
    case=SPEC['independent'][index]
    folder=out/(case['scenario']+'-'+str(case['seed']))
    folder.mkdir(parents=True,exist_ok=True)
    g=engine(case['scenario'])
    file=folder/'opening.json.gz'
    if policy=='prepare':
        rules=read(ROOT/'docs/personnel-competition-v3075/opening.json')
        g.command('new',dict(rules,seed=case['seed']),0)
        write(file,g.export_save(compact=True))
        return
    g.load_save(read(file),0)
    label=policy if not selected_order else f'{policy}-{selected_order[0]}-{selected_order[1]}'
    run(folder/label,g,case['turns'],policy,selected_order=selected_order)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest='cmd',required=True)
    fix=subs.add_parser('fixed')
    fix.add_argument('inputs',type=Path)
    fix.add_argument('out',type=Path)
    fix.add_argument('case',choices=[r['name'] for r in SPEC['cases']])
    natural=subs.add_parser('holdout')
    natural.add_argument('out',type=Path)
    natural.add_argument('index',type=int,choices=[0,1])
    natural.add_argument('--order',nargs=2,type=int,metavar=('TURN','UNIT'))
    for sub in (fix,natural):
        sub.add_argument('policy',choices=['normal','refill','route','route-only','primary-load','all-routes','plain']+(['prepare'] if sub is natural else []))
    a=parser.parse_args()
    if a.cmd=='fixed':
        fixed(a.inputs,a.out,next(r for r in SPEC['cases'] if r['name']==a.case),a.policy)
    else:holdout(a.out,a.index,a.policy,tuple(a.order) if a.order else None)
