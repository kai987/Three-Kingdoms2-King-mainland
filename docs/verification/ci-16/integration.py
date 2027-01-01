"""Verify coverage against PR 172's actual tested tree. Exclude both runs from the benchmark."""
from compare import inspect, ROOT
from pathlib import Path
import json
import subprocess as sp

def git(*args):
    return sp.check_output(['git',*args],text=True).strip()

base='acd27f0cd24091e7b1e06c92305900ce8134afe5'
head='74271cca99ce0c94ce13e8e51998d2e6053e1a55'
control='e85f0c48bfe41cba012987cf220665e9bd1dc4bf'
candidate='0dddb47a59ce8532343bb32ba5b2ce74e6627c76'
def files(a,b):
    return git('diff','--name-only',a,b).splitlines()
assert git('rev-parse',head+'^1')==base and git('rev-parse',head+'^2')==candidate
names=files(base,head)
assert names==files(control,candidate) and len(names)==6
for name in names:
    for x,y in [(control,base),(candidate,head)]:
        assert git('rev-parse',x+':'+name)==git('rev-parse',y+':'+name)
earlier,old=inspect('A','428119b72925af01d7e86c2fdcb63ec2b18cf60e','53137526802',integration=True)
assert earlier['tree']==git('rev-parse',base+'^{tree}')
current,new=inspect('B',head,'53141791616',integration=True)
assert current['tree']==git('rev-parse',head+'^{tree}') and old==new
print(json.dumps(dict(main=base,files=names,baseline=earlier,validation=current,
                      identical_prior_coverage_and_replays=True),indent=2))
