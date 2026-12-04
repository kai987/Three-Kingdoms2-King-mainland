"""Index explicit local Python predicates as starting points for invariant review."""
import ast
import csv
import sys
from pathlib import Path

def scan(statements, scope):
    for node in statements:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield from scan(node.body, (*scope, node.name))
            continue
        if isinstance(node, ast.Assert):
            yield node, scope, 'assert', node.test
        if isinstance(node, ast.If) and any(isinstance(child, ast.Raise) for child in node.body):
            yield node, scope, 'rejected when true', node.test
        if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name) and node.value.func.id == 'require'
                and len(node.value.args) > 1):
            yield node, scope, 'require call (review contract)', node.value.args[0]
        yield from scan(ast.iter_child_nodes(node), scope)

writer = csv.writer(sys.stdout, delimiter='\t', lineterminator='\n')
writer.writerow(['path','line','scope','kind','expression'])
for path in sorted(Path('source/remake').rglob('*.py')):
    for node, scope, kind, condition in scan(ast.parse(path.read_bytes()).body, ()):
        writer.writerow([path,node.lineno,'.'.join(scope),kind,ast.unparse(condition)])
