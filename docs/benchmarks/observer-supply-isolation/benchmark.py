"""Run an isolated, serial four-arm benchmark on macOS. No browser instrumentation."""
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
from subprocess import Popen, PIPE
import sys
import time
from urllib.request import urlopen

from analysis import ready, qualified, screen_plan, confirmation_plan, analyze, verify_sample
from parity import HERE, RAW, ARMS, TURNS, read, parity
from builds import REVISIONS
from native import campaigns


def sampler():
    lib = ctypes.CDLL(None)
    host = lib.mach_host_self()
    def sample():
        # Darwin HOST_CPU_LOAD_INFO. Aggregate user, system, idle and nice ticks.
        values = (ctypes.c_uint32*4)()
        n = ctypes.c_uint(4)
        if lib.host_statistics(host,3,values,ctypes.byref(n)) or n.value!=4:
            raise OSError('Host counters unavailable')
        return dict(ns=time.monotonic_ns(),ticks=list(values),load=os.getloadavg()[0])
    return sample


def run(rows, plan, urls, files):
    sample = sampler()
    for kind,t,i,order in plan:
        for attempt in range(2):
            block=[]
            print(time.strftime('%H:%M:%S'),kind,t,i,order,'attempt',attempt+1,flush=True)
            for arm in order:
                pre = []
                row = dict(kind=kind,turn=t,block=i,arm=arm,attempt=attempt,preflight=pre)
                args = (['node',HERE/'window.mjs',urls[arm],files[t]] if kind=='window'
                        else ['node','tools/browser-tests/measure-saved-turn.mjs',urls[arm],files[t],'3'])
                while True:
                    start = sample()
                    time.sleep(2)
                    end = sample()
                    pre.append(dict(start=start,end=end))
                    if ready(pre[-1]):
                        break
                    if end['ns']-pre[0]['start']['ns']>=600_000_000_000:
                        rows.write(json.dumps({**row,'timeout':True})+'\n')
                        return False
                loads = []
                with Popen(args,stdout=PIPE) as task:
                    while task.poll() is None:
                        time.sleep(.5)
                        loads.append(os.getloadavg()[0])
                    data = task.stdout.read()
                    host = dict(start=end,loads=loads,end=sample())
                    if task.returncode:
                        raise RuntimeError(f'{arm} browser failed with status {task.returncode}')
                row.update(host=host,data=json.loads(data))
                rows.write(json.dumps(row,separators=(',',':'))+'\n')
                rows.flush()
                verify_sample(row)
                block.append(host)
            if all(map(qualified, block)):
                break
            print('Host guard exceeded for this block.',flush=True)
        else:
            return False
    return True


def main(out,base,first_port):
    assert sys.platform=='darwin' and os.cpu_count()==10
    assert json.loads(json.dumps(parity()))==read('parity',HERE)
    assert campaigns(out)==read('campaigns',HERE)
    urls = {a:f'http://127.0.0.1:{first_port+i}/' for i,a in enumerate(ARMS)}
    for arm,url in urls.items():
        meta = json.load(urlopen(url+'runtime/build.json'))
        assert meta['commit']==REVISIONS[arm] and meta['content_sha256']==read('builds',HERE)['builds'][arm]['content']
    files = {t:base/('735.json' if t==736 else f'inputs/{t-1:03d}.json') for t in TURNS}
    for t,file in files.items():
        assert sha256(file.read_bytes()).hexdigest()==read(f'{t}-A')['input']
    with (RAW/'sessions.jsonl').open('x') as rows:
        if run(rows,screen_plan(),urls,files):
            winner = analyze(interim=True)['selected']
            if winner:
                run(rows,confirmation_plan(winner),urls,files)
    results = analyze()
    (HERE/'results.json').write_text(json.dumps(results,indent=2)+'\n')
    print('Latency accepted:',results['latency_passed'],results.get('host_stop',''),flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
