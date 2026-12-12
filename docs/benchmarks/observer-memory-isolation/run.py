"""Run the fixed sequence once from the repository root. Never overwrite a trial."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from verify import HERE, RAW, parity, require, read

HOST = RAW/'host.jsonl'
TIMING = HERE.parent/'observer-native-faction-recovery'/'gate.sh'
PROBE = 'tools/browser-tests/measure-supply-memory.mjs'


def host(event, label):
    available = subprocess.check_output(['memory_pressure','-Q'],text=True)
    free = int(re.search(r'free percentage: (\d+)%', available).group(1))
    swap = subprocess.check_output(['sysctl','-n','vm.swapusage'],text=True)
    used = re.search(r'used =\s*([0-9.]+)M',swap)
    row = dict(event=event,label=label,at_ms=time.time_ns()//1000000,load=os.getloadavg(),
               cpu=os.cpu_count(),available_pct=free,swap_used_mib=float(used.group(1)) if used else None)
    with HOST.open('a') as output:
        print(json.dumps(row,separators=(',',':')),file=output)
    return row


def wait_quiet(label):
    while True:
        m = host('preflight',label)
        if m['load'][0] <= m['cpu'] and m['available_pct'] >= 20:
            return
        print('Waiting for quiet host',label,round(m['load'][0],2),m['available_pct'],flush=True)
        time.sleep(20)


def run(label, args, output=None):
    print('Starting', label, flush=True)
    host('begin',label)
    try:
        if output:
            with (RAW/output).open('x') as f:
                subprocess.run(args,stdout=f,check=True)
        else:
            subprocess.run(args,check=True)
    except BaseException:
        host('incomplete',label)
        raise
    host('end',label)
    print('Complete',label,flush=True)


def main():
    base, other, control, candidate, phase = sys.argv[1:]
    urls = dict(A=control,B=candidate)
    july = Path(base)/'735.json'
    parity()
    from preflight import digest
    inputs = read(HERE/'inputs.json')
    require(inputs['other']==digest(Path(other)), 'Other scenario changed')
    require(inputs['checkpoints']['736']==digest(july), 'July save changed')
    if phase in ('startup','memory'):
        count = 1 if phase=='startup' else 100
        order = ('AA','BB','BB','AA') if count==1 else ('AB','BA','BA','AB')
        for i,pair in enumerate(order,1):
            wait_quiet(f'{phase}-{i}')
            for j,arm in enumerate(pair,1):
                name=f'{phase}-{i}-{j}-{arm}'
                run(name,['node',PROBE,urls[arm],july,other,'desktop',str(count),'--process-detail'],name+'.json')
                data=read(RAW/(name+'.json'))
                require(data['browser']=='156.0.8078.4' and len(data['peaks'])==count, 'Incomplete browser run')
    elif phase=='timing':
        wait_quiet('windows')
        files = [Path(base)/'inputs'/f'{n:03d}.json' for n in (0,180,720)]+[july]
        for t,path in zip((1,181,721,736),files,strict=True):
            require(inputs['checkpoints'][str(t)]==digest(path),'Window input changed')
        run('windows',['node','tools/browser-tests/compare-supply-windows.mjs',control,candidate,*files],
            'windows.jsonl')
        for label in ('screen','confirm'):
            wait_quiet(label)
            run(label,['sh',TIMING,label,july,RAW,control,candidate])
            if not read(RAW/(label+'.json'))['passed']:
                break
    elif phase=='recovery':
        for device in ('desktop','touch'):
            for arm,url in urls.items():
                name=f'recovery-{device}-{arm}'
                run(name,['node','tools/browser-tests/smoke-supply-view.mjs',url,july,device],name+'.json')
    else:
        raise SystemExit('Expected startup, memory, timing or recovery')


if __name__=='__main__':
    main()
