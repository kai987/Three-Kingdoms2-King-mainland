"""Retrieve only the unittest names and skip counts from the matching Actions jobs."""
from pathlib import Path
import sys,re,json,subprocess,time
root=Path(__file__).resolve().parent
def get(jid):
    for i in range(4):
        try:return subprocess.check_output(['gh','api',f'repos/kai987/Three-Kingdoms2-King-mainland/actions/jobs/{jid}/logs'],text=True)
        except subprocess.CalledProcessError:
            if i==3: raise
            time.sleep(4)
def parse(number):
    directory=root/number
    data=json.loads((directory/'jobs.json').read_text())
    skipped={}
    for job in data['jobs']:
        match=re.fullmatch(r'verify / campaign-rules \((python|rust), ([1-6])\)',job['name'])
        if not match: continue
        backend,shard=match.groups()
        report=json.loads((directory/(backend+'-'+shard+'.json')).read_text())
        out=directory/(backend+'-'+shard+'-cases.txt')
        if out.exists() and (directory/"skips.json").exists(): continue
        raw=get(job['id'])
        names=sorted(re.findall(r'\btest_\w+ \((test_remake_[\w.]+)\)',raw))
        expected=sum(w['cases'] for w in report['workers'])
        skips=re.findall(r'\btest_\w+ \((test_remake_[\w.]+)\) \.\.\. skipped ',raw)
        declared=sum(int(n) for n in re.findall(r'\bskipped=(\d+)',raw))
        if len(names)!=expected or len(skips)!=declared:
            raise ValueError((number,backend,shard,job['id'],len(names),expected,len(skips),declared))
        skipped[backend+'-'+shard]=skips
        out.write_text(''.join(n+'\n' for n in names))
    if skipped:
        assert len(skipped)==12
        (directory/'skips.json').write_text(json.dumps(skipped,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':
    for num in sys.argv[1:]:parse(num)
