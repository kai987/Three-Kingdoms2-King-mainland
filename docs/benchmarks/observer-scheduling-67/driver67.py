"""Serial, loopback-only collection. Instrumentation runs in other processes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from study67 import ARMS,HERE,RAW,REVS,PRIOR,campaigns,workers,check,read,memory,profiles
from timing import ready,samples,analyze,screen,confirm,collect
from benchmark import sampler
import measure


def trial(stream,urls,files):
    sample=sampler()
    ends={}
    def run(key,cycle,attempt,arm):
        kind,t,i,order=key
        if arm==order[0]:
            print(time.strftime('%H:%M:%S'),kind,t,i,order,'pass',cycle+1,'attempt',attempt+1,flush=True)
        args=(['node',HERE.parent/'observer-stability-66'/'extra.mjs',urls[arm],files[t],kind] if kind in ('cold','continuous') else
              ['node',PRIOR/'window.mjs',urls[arm],files[t]] if kind=='window' else
              ['node','tools/browser-tests/measure-saved-turn.mjs',urls[arm],files[t],
               '3' if kind=='confirm' else '4'])
        pre=[]
        row=dict(kind=kind,turn=t,block=i,arm=arm,cycle=cycle,attempt=attempt,preflight=pre)
        while True:
            start=sample()
            time.sleep(2)
            end=sample()
            pre.append(dict(start=start,end=end))
            if ready(pre[-1]):
                break
        loads=[]
        with subprocess.Popen(args,stdout=subprocess.PIPE) as proc:
            while True:
                try:
                    data=proc.communicate(timeout=.5)[0]
                    break
                except subprocess.TimeoutExpired:
                    loads.append(os.getloadavg()[0])
            host=dict(start=end,loads=loads,end=sample())
            if proc.returncode:
                raise RuntimeError(f'Browser command failed for {arm}')
        row.update(host=host,data=json.loads(data))
        print(json.dumps(row,separators=(',',':')),file=stream,flush=True)
        samples(row)
        if kind in ('cold','continuous'):
            end=row['data']['end']
            assert ends.setdefault((kind,t),end)==end,(kind,t,arm)
        return row
    return run


def main(out,base):
    check(memory(),'memory')
    check(profiles(),'profiles')
    measure.ARMS,measure.REVS,measure.RAW=ARMS,REVS,RAW
    measure.check,measure.read,measure.verify_workers,measure.campaigns=check,read,workers,campaigns
    urls,files=measure.verify(out,base,18970)
    with (RAW/'sessions.jsonl').open('x') as stream:
        run=trial(stream,urls,files)
        collect(screen(),run)
        selected=analyze(interim=True)['screen']['selected']
        if selected:
            collect(confirm(selected),run)
    result=analyze()
    (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Retained',result['retained'],flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
