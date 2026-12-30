"""Full-state browser replay of both food accounts and the Cao Ren transfer."""
import argparse
import gzip
import json
from pathlib import Path
from common import to_json
from remake import monsoon_cargo, monsoon_followup
from remake.campaign import verified_save_content
from v3081_observe import engine
from v3086_results import read
from v309_browser import snapshot
from v3091_quotes import CITIES
from v3091_replay import load_archive


def observed(payload):
    state = verified_save_content(payload)['state']
    warehouses = {key:dict(grain=state['cities'][key]['grain'],gold=state['cities'][key]['gold'],
                    market=state['extension']['grain_market'][key]['stock']) for key in CITIES}
    return dict(snapshot(payload,337),warehouses=warehouses)


def make(archive, fixed, out):
    samples = []
    checkpoint = load_archive(archive,'raw/checkpoints/208-10-890902/release/before-113.json.gz')
    for lane in ('official','3089','30810'):
        folder=out/lane
        folder.mkdir(parents=True,exist_ok=True)
        game=engine('208-10')
        game.load_save(checkpoint,0)
        if lane!='official':
            monsoon_cargo.configure(game.state,3089)
        if lane=='30810':
            monsoon_followup.configure(game.state,30810)
        before=game.export_save(compact=lane=='3089')
        file=folder/'before.json.gz'
        file.write_bytes(gzip.compress(json.dumps(before,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
        game.load_save(read(file),game.revision)
        expected=[observed(read(file))]
        reference=read(fixed/(lane+'-normal-113')/'report.json')['turns']
        for historical in reference:
            game.command('observe_turn',{},game.revision)
            save=game.export_save(compact=True)
            current=observed(save)
            assert current['world']==historical['world'] and current['rng']==historical['rng']
            expected.append(current)
            game.load_save(save,game.revision)
            if current['turn']==122:
                break
        assert len(expected)==10 and expected[-1]['troops']==10000 and expected[-1]['received']
        samples.append(dict(name=lane,march=337,cities=CITIES,input_version=before['version'],expected=expected))
    to_json(out/'samples.json',samples)


def verify(suite, browser):
    receipts=read(browser/'checks.json')
    samples=read(suite/'samples.json')
    assert len(samples)==len(receipts)==3
    result=[]
    for sample,receipt in zip(samples,receipts):
        assert receipt['name']==sample['name'] and not receipt['errors']
        for ref in sample['expected'][1:]:
            path=browser/f"{sample['name']}-{ref['turn']}.json"
            actual=observed(read(path))
            assert actual==ref, (sample['name'],ref['turn'],[k for k in ref if actual[k]!=ref[k]])
            result.append(dict(lane=sample['name'],turn=ref['turn'],world=actual['world'],rng=actual['rng'],
                               warehouses=actual['warehouses']))
    assert len(result)==27
    to_json(browser/'native-readback.json',result)
    print('Verified',len(result),'downloaded states and three city accounts')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    sp=p.add_subparsers(dest='cmd',required=True)
    for name,args in [('make',['archive','fixed','out']),('verify',['suite','browser'])]:
        sub=sp.add_parser(name)
        for key in args:
            sub.add_argument(key,type=Path)
    a=p.parse_args()
    if a.cmd=='make':
        make(a.archive,a.fixed,a.out)
    else:
        verify(a.suite,a.browser)
