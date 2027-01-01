"""Keep the failing case name and timeout, never browser state or entire logs."""
from pathlib import Path
import subprocess,json,re
root=Path(__file__).resolve().parent
report=[]
for line in (root/'unmatched.tsv').read_text().splitlines():
    arm,sha,number=line.split()
    data=json.loads((root/number/'jobs.json').read_text())
    assert data['head_sha']==sha and data['conclusion']=='failure'
    for job in data['jobs']:
        if job['conclusion']!='failure' or job['name']=='verify / gate': continue
        raw=subprocess.check_output(['gh','api',f'repos/kai987/Three-Kingdoms2-King-mainland/actions/jobs/{job["id"]}/logs'],text=True)
        tests=re.findall(r'\d+\) \[(?:desktop|touch)-chromium\] › (tests/browser[^\r\n]+)',raw)
        errors=sorted(set(re.findall(r'Test timeout of \d+ms exceeded\.',raw)))
        assert tests and errors
        report.append(dict(run=number,arm=arm,job_id=job['id'],job=job['name'],tests=[s.rstrip() for s in tests],errors=errors))
print(json.dumps(report,indent=2,ensure_ascii=False))
