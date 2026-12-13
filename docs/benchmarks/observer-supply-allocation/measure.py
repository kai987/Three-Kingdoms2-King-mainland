"""Serial Chromium driver. Reuse the exact Stage 5.4 macOS counters and browser harnesses."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import urlopen

from study import HERE, RAW, PRIOR, ARMS, REVS, TURNS, campaigns, check, read, verify_workers
from schedule import ATTEMPTS, TIMEOUT, analyze, confirm, plan
from analysis import qualified, ready, verify_sample
from benchmark import sampler


def primary(hosts):
    return all(map(qualified, hosts))


def run(stream, schedule, urls, files, *, precheck=ready, accept=primary):
    sample = sampler()
    for kind,t,block,order in schedule:
        for index in range(ATTEMPTS):
            hosts = []
            print(time.strftime('%H:%M:%S'),kind,t,block,order,'attempt',index+1,flush=True)
            for arm in order:
                args = (['node', PRIOR/'window.mjs',urls[arm],files[t]] if kind=='window' else
                        ['node','tools/browser-tests/measure-saved-turn.mjs',urls[arm],files[t],'3'])
                pre = []
                row = dict(kind=kind,turn=t,block=block,arm=arm,attempt=index,preflight=pre)
                while True:
                    start = sample()
                    time.sleep(2)
                    end = sample()
                    pre.append(dict(start=start,end=end))
                    if precheck(pre[-1]):
                        break
                    if end['ns']-pre[0]['start']['ns']>=TIMEOUT*10**9:
                        stream.write(json.dumps(dict(row,timeout=True))+'\n')
                        print('Preflight timeout',flush=True)
                        return
                loads = []
                with subprocess.Popen(args,stdout=subprocess.PIPE) as proc:
                    while True:
                        try:
                            data = proc.communicate(timeout=.5)[0]
                            break
                        except subprocess.TimeoutExpired:
                            loads.append(os.getloadavg()[0])
                    host = dict(start=end,loads=loads,end=sample())
                    if proc.returncode:
                        raise RuntimeError(f'Browser command failed for {arm}')
                hosts.append(host)
                row.update(host=host,data=json.loads(data))
                stream.write(json.dumps(row,separators=(',',':'))+'\n')
                stream.flush()
                verify_sample(row)
            if accept(hosts):
                break
            print('Whole block failed the host guard',flush=True)
        else:
            print('Block exhausted. Continue for diagnosis only.',flush=True)


def verify(out,base,first_port):
    assert sys.platform=='darwin' and os.cpu_count()==10
    check(verify_workers(),'parity')
    check(campaigns(out),'campaigns')
    urls = {a:f'http://127.0.0.1:{first_port+i}/' for i,a in enumerate(ARMS)}
    for arm,url in urls.items():
        meta = json.load(urlopen(url+'runtime/build.json'))
        assert meta['commit']==REVS[arm] and meta['content_sha256']==read('exports')[arm]['content']
    files = {t:base/('735.json' if t==736 else f'inputs/{t-1:03d}.json') for t in TURNS}
    for turn,path in files.items():
        assert sha256(path.read_bytes()).hexdigest()==read(f'{turn}-A',RAW)['input']
    return urls, files


def main(out,base,first_port):
    urls, files = verify(out,base,first_port)
    with (RAW/'sessions.jsonl').open('x') as rows:
        run(rows,plan(),urls,files)
        rows.flush()
        if analyze(interim=True)['screen']['decision']['passed']:
            run(rows,confirm(),urls,files)
    result = analyze()
    (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Latency accepted:',result['latency_passed'],flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
