"""Discover expected cases and work from the exact source tree selected by GitHub."""
import argparse
import ast
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import subprocess

from yaml import safe_load


def read(repo, head, member):
    return subprocess.check_output(['git','-C',str(repo),'show',f'{head}:{member}'])


def job_names(family, matrix, keys):
    if 'include' in matrix:
        return {f'verify / {family} ('+', '.join(str(row[key]) for key in keys)+')' for row in matrix['include']}
    return {f'verify / {family} ('+', '.join(map(str,args))+')'
            for args in product(*(matrix[key] for key in keys))}


def discover(repo,head):
    workflow=read(repo,head,'.github/workflows/web-checks.yml')
    jobs=safe_load(workflow)['jobs']
    requirements={f'verify / {k}' for k in jobs['gate']['needs'] if 'strategy' not in jobs[k]}
    guarded={'verify / docs-check','verify / scoped-tests'}
    assert 'verify / scope' in requirements and guarded=={'verify / '+name for name in jobs['gate']['needs']
        if name in ('docs-check','scoped-tests')}
    required=sorted(requirements-guarded | {'verify / gate'})
    families = {'campaign-rules':('backend','shard'),'browser-ui':('project','shard'),
                'campaign-soak-replay':('case','seed','backend')}
    assert set(families)=={k for k in jobs['gate']['needs'] if 'strategy' in jobs[k] and k!='scoped-tests'} | {
                            k for k in jobs['campaign-soak']['needs'] if 'strategy' in jobs[k]}
    matrix={family:sorted(job_names(family,jobs[family]['strategy']['matrix'],keys)) for family,keys in families.items()}
    module='test_remake_node_wait'
    test_name='NodeWaitTest'
    tests=read(repo,head,f'tests/{module}.py')
    test_class=next(n for n in ast.parse(tests).body if isinstance(n,ast.ClassDef) and n.name==test_name)
    feature=sorted(f'{module}.{test_name}.'+n.name for n in test_class.body
                   if isinstance(n,ast.FunctionDef) and n.name.startswith('test_'))
    all_paths=subprocess.check_output(['git','-C',str(repo),'ls-tree','-r','--name-only',head,'tests/'],text=True)
    node=sorted(path for path in all_paths.splitlines() if re.fullmatch(r'tests/test_remake_[\w-]+\.cjs',path))
    catalog_files = sorted(p for p in all_paths.splitlines() if re.fullmatch(r'tests/test_remake_[\w-]+\.py',p))
    browser_registry = read(repo,head,'tools/browser-tests/cases.json')
    browser_cases = {row['id']:row['title'] for row in json.loads(browser_registry)['cases']}
    browser_config=read(repo,head,'tools/browser-tests/playwright.config.mjs')
    dimensions={project:{'width':int(width),'height':int(height)} for project,width,height in re.findall(
        r"name:'([\w-]+)'.*?viewport:\{width:(\d+),height:(\d+)\}",browser_config.decode())}
    assert set(dimensions)=={'desktop-chromium','touch-chromium'}
    wasm_manifest=json.loads(read(repo,head,'game/wasm/manifest.json'))
    wasm=read(repo,head,'game/wasm/march_core.wasm')
    assert (len(wasm),sha256(wasm).hexdigest())==(wasm_manifest['bytes'],wasm_manifest['sha256'])
    parity=read(repo,head,'tests/march_wasm_parity.cjs')
    assert b"MARCH_WASM_PATH||'game/wasm/march_core.wasm'" in parity and b'MARCH_WASM_PATH' not in workflow
    return dict(committed_wasm={'bytes':len(wasm),'sha256':wasm_manifest['sha256']},workflow_sha256=sha256(workflow).hexdigest(), head=head, required_jobs=required, matrix=matrix,
                policy_skip_families=sorted(guarded), feature_on_test_ids=feature,node_test_paths=node,
                python_registered_paths=catalog_files,browser_cases=browser_cases,
                browser_registry_sha256=sha256(browser_registry).hexdigest(),
                browser_dimensions=dimensions,browser_config_sha256=sha256(browser_config).hexdigest())


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('head')
    args=p.parse_args()
    print(json.dumps(discover(args.repo,args.head),indent=2))
