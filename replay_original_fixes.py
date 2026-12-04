"""Run detector properties against the parent and fixing versions of two functions."""
import ast
import json
import subprocess
import unittest
from unittest.mock import patch
from remake import runan_campaign, siege
from test_remake_runtime_properties import RuntimeProperties

def function_at(module, revision, name, helpers=()):
    path = 'source/remake/' + module.__name__.split('.')[-1] + '.py'
    raw = subprocess.check_output(['git', 'show', f'{revision}:{path}'])
    tree = ast.parse(raw)
    body = [f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name in (name,*helpers)]
    namespace = dict(vars(module))
    from collections import deque
    namespace.update(deque=deque)
    exec(compile(ast.Module(body=body, type_ignores=[]), path, 'exec'), namespace)
    return namespace[name]

rows = []
for module, fix, name, prop in [
    (runan_campaign, 'da3879bc', 'configure_catalog', 'test_derived_catalog_idempotent_for_reordered_rosters'),
    (siege, '6a3a4f67', '_move_toward', 'test_shortest_first_step_and_frame')]:
    for rev in (fix+'^',fix):
        old = function_at(module,rev,name,('_occupied',) if module is siege else ())
        if rev == '6a3a4f67^':
            # The predecessor accepted no retreat keyword. Compare its ordinary
            # advance only; skip retreat examples at this adapter boundary.
            from test_remake_runtime_properties import scalar_step
            def adapter(battle,row,piece,goal,*,retreat=False):
                if not retreat:
                    return old(battle,row,piece,goal)
                return current(battle,row,piece,goal,retreat=True)
            current = siege._move_toward
            replace = adapter
        else:
            replace = old
        outcome = unittest.TestResult()
        with patch.object(module,name,replace):
            RuntimeProperties(prop).run(outcome)
        errors = [trace.splitlines()[-1] for _,trace in outcome.errors+outcome.failures]
        rows.append(dict(rev=rev,property=prop,passed=outcome.wasSuccessful(),details=errors))
print(json.dumps(rows,indent=2))
if [r['passed'] for r in rows] != [False,True,False,True]:
    raise SystemExit('Unexpected result')
