"""Replay the archived legacy convoy and southern checkpoints on the exact V305 source."""
from concurrent.futures import ProcessPoolExecutor, as_completed
import gzip
import json
from pathlib import Path
import sys

from common import to_json
from remake.campaign import verified_save_content
from v30411_replays import HISTORICAL_WINDOWS
from v305_observe import execute_case, identity
from v305_verify import sha, verify_run


def main(reference, output):
    inputs=reference/'inputs/original-v3042'
    samples=[]
    for group, identifier, name in (
        ('historical','2','2'),('historical','45','45'),('historical','77','77'),
        ('historical','2170','2170'),('south',None,'0158-badong'),
        ('south',None,'0257-jianan'),('south',None,'0266-changsha'),('south',None,'0269-wuling')):
        path=inputs/group/(name+'.json.gz')
        with gzip.open(path,'rt',encoding='utf-8') as stream:
            raw=json.load(stream)
        envelope=verified_save_content(raw.get('save',raw))
        case=dict(scenario=envelope['scenario'].removeprefix('mainland'),seed=envelope['state']['seed'],
            strategy=envelope['state']['extension']['ai_logistics_strategy_version'],start=envelope['state']['turn'],
            turns=HISTORICAL_WINDOWS[identifier] if identifier else 9,input=str(path),input_sha256=sha(path))
        if identifier is not None:
            row=next(row for row in envelope['state']['extension']['logistics']['convoys'] if row['id']==int(identifier))
            case['focus']=['convoy',int(identifier),row['owner']]
        samples.extend(dict(case,id=f'{mode}-{name}',group=mode) for mode in ('B0','B2'))
    source=identity()
    to_json(output/'plan.json',dict(source=source,cases=samples,phase='legacy-fixed'))
    completed=[]
    with ProcessPoolExecutor(max_workers=3) as pool:
        jobs=[pool.submit(execute_case,(output,case,source,True)) for case in samples]
        for job in as_completed(jobs):
            meta=job.result()
            verify_run(output,meta)
            completed.append(meta)
    to_json(output/'completed.json',sorted(completed,key=lambda row:row['case']['id']))


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
