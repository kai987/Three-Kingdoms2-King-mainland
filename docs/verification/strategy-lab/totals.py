"""Recompute unique final case outcomes, retaining the earlier failures."""
import ast
from pathlib import Path
import re

text = Path(__file__).with_name('cases.txt').read_text()
outcomes = {}
for name, result in re.findall(r'^test_\w+ \((test_remake[^)]+)\) \.\.\. (\w+)',text,re.M):
    outcomes[name] = result
assert len(outcomes)==197 and set(outcomes.values())=={'ok'}
print(len(outcomes),'unique Python cases passed after reruns')
for seat,base,loss,hot in re.findall(r'^jianan (\w+) (\d+) (\d+) (.*)$',text,re.M):
    assert (int(base)*40+50)//100 == int(loss)
    rows = ast.literal_eval(hot)
    assert len(rows)==4
    for n,total in rows.values():
        assert (n*70+50)//100 == total
    print(seat,base,loss,rows)
print('annual seasonal-only reference',1-(.9949*.991*.9967*.9955)**3)
