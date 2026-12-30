"""Alternate before each command (outside the timer) to control background drift."""
import runpy, sys, os, subprocess, json
from pathlib import Path
from contextlib import ExitStack
bench=runpy.run_path('tools/relief43/speed.py')
config=bench['config']
if sys.argv[1]=='one':
    scope=bench['measure'].__globals__
    clock=scope['perf_counter_ns']
    count=0
    def sync():
        global count
        if not count%2:
            print('ready',flush=True)
            assert sys.stdin.readline()=='go\n'
        count+=1
        return clock()
    scope['perf_counter_ns']=sync
    bench['measure'](Path(sys.argv[2]),sys.argv[3])
else:
    _,base,subject,root,out=sys.argv
    for t in ('99','153'):
        series=dict(base=[],candidate=[])
        for rep in range(config['repeat']):
            with ExitStack() as stack:
                workers={}
                for key,loc in zip(series,(base,subject)):
                    env=dict(os.environ,PYTHONPATH=loc,MARCH_CORE_BACKEND='rust',PYTHONHASHSEED='0')
                    child=subprocess.Popen([sys.executable,'-B',__file__,'one',root,t],
                                           stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,env=env)
                    workers[key]=stack.enter_context(child)
                for worker in workers.values():
                    assert worker.stdout.readline().strip()=='ready'
                for turn in range(config['warmup']+config['turns']):
                    for key in list(series)[::(-1 if (turn+rep)%2 else 1)]:
                        worker=workers[key]
                        print('go',file=worker.stdin,flush=True)
                        line=worker.stdout.readline().strip()
                        if turn+1==config['warmup']+config['turns']:
                            series[key].append(json.loads(line))
                        else:
                            assert line=='ready',line
                for worker in workers.values():
                    assert worker.wait()==0
            print(t,rep,flush=True)
            (Path(out)/('paired-'+t+'.json')).write_text(json.dumps(series,indent=2)+'\n')
        print(bench['benchmark']['compare'](series),flush=True)
