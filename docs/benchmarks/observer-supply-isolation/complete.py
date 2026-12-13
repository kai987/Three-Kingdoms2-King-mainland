"""Finish the remaining prescheduled blocks for description only after the primary stop."""
import json
from pathlib import Path
import sys
from urllib.request import urlopen
from analysis import analyze, screen_plan, extract
from parity import ARMS, TURNS, RAW, HERE, read
from benchmark import run
from builds import REVISIONS


def main(base,first_port):
    primary = analyze()
    assert json.loads(json.dumps(primary))==read('results',HERE)
    assert primary['host_stop']=='two load breaches in one matched block'
    assert not primary['latency_passed']
    original = [json.loads(r) for r in (RAW/'sessions.jsonl').read_text().splitlines()]
    plan = list(screen_plan())
    it = iter(original)
    assert extract(it,plan[:4])[2]==primary['host_stop'] and next(it,None) is None
    urls = {a:f'http://127.0.0.1:{first_port+i}/' for i,a in enumerate(ARMS)}
    for arm,url in urls.items():
        meta = json.load(urlopen(url+'runtime/build.json'))
        assert meta['commit']==REVISIONS[arm] and meta['content_sha256']==read('builds',HERE)['builds'][arm]['content']
    files = {t:base/('735.json' if t==736 else f'inputs/{t-1:03d}.json') for t in TURNS}
    with (RAW/'remaining.jsonl').open('x') as rows:
        for case in plan[4:]:
            if not run(rows,[case],urls,files):
                rows.flush()
                tail = (RAW/'remaining.jsonl').read_text().splitlines()[-1]
                if json.loads(tail).get('timeout'):
                    print('Preflight timeout. Stopping.',flush=True)
                    return
    print('Diagnostic schedule complete.',flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]),int(sys.argv[2]))
