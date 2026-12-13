"""Use Stage 5.6's serial macOS sampler and the original Chromium commands."""
import json
from pathlib import Path
import sys

from experiment import ARMS, HERE, RAW, REVS, check, campaigns, memory, workers, read
from blocks import analyze, confirm, matched, ready, screen
import measure


def run(out,base,port):
    check(memory(),'memory')
    measure.ARMS,measure.REVS,measure.RAW=ARMS,REVS,RAW
    measure.check,measure.read,measure.verify_workers,measure.campaigns=check,read,workers,campaigns
    urls,files=measure.verify(out,base,port)
    with (RAW/'sessions.jsonl').open('x') as stream:
        def collect(plan):
            measure.run(stream,plan,urls,files,before=ready,accept=matched)
            stream.flush()
        collect(screen())
        selected=analyze(interim=True)['screen']['selected']
        if selected:
            collect(confirm(selected))
    result=analyze()
    (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Retained',result['retained'],flush=True)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
