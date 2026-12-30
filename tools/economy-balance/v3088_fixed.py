"""Compare actual across-sea, waiting, funded and empty-return saves on all three read paths."""
import argparse
from pathlib import Path
import shutil

from common import to_json
from remake.campaign import digest, verified_save_content
from v3081_observe import engine
from v3086_results import read
from v3087_results import browser_inputs, movement


def reconcile(folder, ident, turns, mode, reference=None):
    old=read(folder/'before.json.gz')
    scenario=old['scenario'].removeprefix('mainland')
    game=engine(scenario)
    game.load_save(old,0)
    found=dict(after=[],movement=[],rng=[],worlds=[],checksums=[],posted=[])
    for index in range(turns):
        game.command('observe_turn',{},game.revision)
        state=game.to_dict()
        h=digest(state)
        active,move=movement(state,ident)
        found['after'].append(active)
        found['movement'].append(move)
        found['worlds'].append(h)
        found['rng'].append(state['rng'])
        found['checksums'].append(game.export_save()['checksum'])
        if reference:
            assert h==reference[index]['world'] and state['rng']==reference[index]['rng']
        if mode!='continuous':
            blob=game.export_save(compact=mode=='compact')
            game=engine(scenario)
            game.load_save(blob,0)
            assert digest(game.to_dict())==h
    return found


def prepare(previous, inputs, out):
    out.mkdir(parents=True,exist_ok=False)
    browser_inputs(previous/'raw',out)
    legacy=read(out/'samples.json')
    own=[]
    original={r['step']:r for r in read(inputs/'matched.json')}
    for step, count in [(126,3),(133,4),(179,1)]:
        name=f'260-{step}'
        folder=out/name
        folder.mkdir()
        shutil.copyfile(inputs/f'turn-{step}.json.gz',folder/'before.json.gz')
        expected=[original[step+i] for i in range(1,count+1)]
        facts=reconcile(folder,260,count,'continuous',expected)
        to_json(folder/'result.json',facts)
        to_json(folder/'browser.json',dict(checksum=facts['checksums'][0]))
        own.append([name,260,count])
    rows=[]
    for name,ident,count in own+legacy:
        folder=out/name
        expected=read(folder/'result.json')
        for mode in ('continuous','compact','plain'):
            result=reconcile(folder,ident,count,mode)
            assert result['worlds']==expected['worlds'][:count] and result['rng']==expected['rng'][:count]
        rows.append(dict(sample=name,turns=count,formats=['continuous','compact','plain']))
    to_json(out/'native.json',rows)
    to_json(out/'samples.json',own+legacy)


def verify_browser(suite, downloaded):
    matrix=read(suite/'samples.json')
    checks=read(downloaded/'checks.json')
    assert [(r['name'],r['id'],len(r['steps'])) for r in checks]==[tuple(m) for m in matrix]
    for row in checks:
        expected=read(suite/row['name']/'result.json')
        assert not row['errors']
        for i,step in enumerate(row['steps']):
            blob=read(downloaded/f"{row['name']}-step-{i+1}.json")
            assert digest(verified_save_content(blob)['state'])==expected['worlds'][i]
            assert step['rng']==expected['rng'][i]
    return checks


if __name__=='__main__':
    import sys
    if len(sys.argv)>1 and sys.argv[1]=='browser':
        verify_browser(Path(sys.argv[2]),Path(sys.argv[3]))
    else:
        p=argparse.ArgumentParser(description=__doc__)
        for k in ('previous','inputs','output'):p.add_argument(k,type=Path)
        a=p.parse_args()
        prepare(a.previous,a.inputs,a.output)
