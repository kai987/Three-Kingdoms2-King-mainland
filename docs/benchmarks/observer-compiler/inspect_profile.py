"""Emit LLVM IR using the actual PGO compile invocation for the Python evaluation loop."""
from pathlib import Path
import json
import re
import shlex
import subprocess

d=Path('build/pyodide-43')
p=Path('build/pyodide-42/P')
invocations=(d/'P.log').read_text().splitlines()
cmd,=[shlex.split(line) for line in invocations if ' -o Python/ceval.o Python/ceval.c' in line]
assert any(x.startswith('-fprofile-instr-use=') for x in cmd) and '-flto' not in cmd
ir=(d/'ceval.ll').resolve()
cmd.remove('-c')
cmd[cmd.index('-o')+1]=str(ir)
subprocess.run(cmd+['-S','-emit-llvm'],cwd=p,check=True)
text=ir.read_text()
idx=re.search(r'^define .*?@_PyEval_EvalFrameDefault\(.*?!prof !(\d+)',text,re.M)[1]
count=int(re.search(r'^!'+idx+r' = !\{!"function_entry_count", i64 (\d+)',text,re.M)[1])
raw=int(re.search(r'Function count: (\d+)',(d/'eval.txt').read_text())[1])
assert count==raw and count>0
print(json.dumps(dict(interpreter_entry_count=count,profile_count=raw,
                      branch_weight_metadata=text.count('!"branch_weights"')),indent=2))
