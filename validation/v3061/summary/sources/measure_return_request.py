"""Measure the same formal query in two fresh, sequential Rust-backed processes."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import platform
import resource
from statistics import median
import subprocess
import sys
import time
from unittest.mock import patch

LANES = ('primary', 'fastest', 'minimum')


def head(repo):
    return subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'], text=True).strip()


def worker(repo, input_path, plan_path, expected):
    sys.path.insert(0, str(repo/'source'))
    from remake import army_ration_budget
    from remake.campaign import digest
    from remake.march_core import backend_status
    from remake.session import CampaignSession

    plan = json.loads(plan_path.read_bytes())
    state = CampaignSession([repo/'game/data/campaigns/208-10.json'])
    source_save = input_path.read_bytes()
    state.load_save(json.loads(source_save), 0)
    assert state.revision == plan['request']['revision']
    assert backend_status()['engine']=='rust'
    before = state.game.export_save()
    request = json.dumps(plan['request'])

    def call():
        return json.dumps(state.preview_logistics(json.loads(request)),ensure_ascii=False,separators=(',',':'))

    for _ in range(plan['warmup']):
        call()
    samples = []
    for index in range(1, plan['samples']+1):
        cpu, wall = time.process_time(),time.monotonic()
        encoded_result = call()
        samples.append(dict(index=index,wall_seconds=time.monotonic()-wall,cpu_seconds=time.process_time()-cpu,
                            result_bytes=len(encoded_result.encode())))
    view = json.loads(encoded_result)
    check = plan['request']
    reverse = check['target'], check['source']
    with patch.object(state.game,'_travel_path',wraps=state.game._travel_path) as path_requests, \
            patch.object(army_ration_budget,'plan',wraps=army_ration_budget.plan) as forecast_calls:
        assert encoded_result == call()
    paths = [x.args[1:3] for x in path_requests.call_args_list]
    plans = [tuple(x.args[2]['path'][i] for i in (0,-1)) for x in forecast_calls.call_args_list]
    protected = deepcopy(view)
    for lane in LANES:
        assert protected[lane]['logistics'].pop('return_grain') == expected
        assert protected[lane]['logistics']['weather']['outlook']['return_grain']==1728
    assert state.game.export_save()==before
    revision = state.revision
    source_hash = digest(state.game.to_dict())
    return dict(head=head(repo), platform=platform.platform(), python=sys.version.split()[0], backend=backend_status()['engine'],
                fixture_sha256=sha256(source_save).hexdigest(), protocol_sha256=sha256(plan_path.read_bytes()).hexdigest(),
                revision=revision, state_sha256=source_hash, protected_response_sha256=digest(protected),
                return_grain=expected, season_return_grain=1728, paths=paths, plans=plans,
                reverse_path_calls=paths.count(reverse), reverse_budget_calls=plans.count(reverse),
                samples=samples, cpu_median=median(x['cpu_seconds'] for x in samples),
                wall_median=median(x['wall_seconds'] for x in samples), peak_rss_raw=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                rss_unit='bytes' if sys.platform=='darwin' else 'KiB')


def measure(old, new, fixture, out):
    receipt = new/'docs/return-preview-causal-v3061/request-validation.json'
    plan = json.loads(receipt.read_bytes())
    arms = []
    for checkout, expected in ((old,1515),(new,1717)):
        run = subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'sample',str(checkout),str(fixture),
                              str(receipt),str(expected)], cwd=checkout,check=True,capture_output=True,text=True)
        arms.append(json.loads(run.stdout))
    prior, final = arms
    for key in ('fixture_sha256','protocol_sha256','state_sha256','protected_response_sha256','platform','backend','rss_unit'):
        assert prior[key]==final[key], key
    assert prior['head']==plan['base']
    assert final['reverse_path_calls']==prior['reverse_path_calls']==plan['max_reverse_path_calls']
    assert final['reverse_budget_calls']==plan['max_reverse_budget_calls'] and prior['reverse_budget_calls']==0
    allowed_cpu = max(prior['cpu_median']*plan['max_cpu_median_ratio'],
                      prior['cpu_median']+plan['max_cpu_median_increment_seconds'])
    rss_mib = (final['peak_rss_raw']-prior['peak_rss_raw'])/(2**20 if final['rss_unit']=='bytes' else 2**10)
    assert final['cpu_median']<=allowed_cpu and rss_mib<=plan['max_rss_increase_mib']
    out.write_text(json.dumps(dict(status='passed', allowed_cpu=allowed_cpu, increase_rss_mib=rss_mib,
                independent=dict(units=10100, basic_weight=750000, ordinary_weight=850000, divisor=5000000,
                                 legacy=(10100*750000+4999999)//5000000, ordinary=(10100*850000+4999999)//5000000),
                baseline=prior, final=final),indent=2)+'\n')
    print(f"CPU median {1000*prior['cpu_median']:.3f} → {1000*final['cpu_median']:.3f} ms; RSS delta {rss_mib:.3f} MiB")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('measure','sample'))
    parser.add_argument('a',type=Path)
    parser.add_argument('b',type=Path)
    parser.add_argument('c',type=Path)
    parser.add_argument('d')
    args = parser.parse_args()
    if args.mode=='sample':
        print(json.dumps(worker(args.a,args.b,args.c,int(args.d))))
    else:
        measure(args.a,args.b,args.c,Path(args.d))


if __name__=='__main__':
    main()
