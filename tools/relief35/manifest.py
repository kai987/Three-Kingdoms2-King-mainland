"""Run from the project root after the evidence is staged locally."""
from hashlib import sha256
from pathlib import Path
import subprocess

root = Path('docs/verification/relief35')
archive = root / 'archive'


def write(target, inputs):
    paths = sorted(set(p for p in inputs if p.is_file() and p != target))
    assert paths
    target.write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p}\n' for p in paths))
    print(target, len(paths))


write(root/'archive.sha256', archive.rglob('*'))
inputs = [Path(p) for p in subprocess.check_output([
    'git', 'ls-files', 'source/remake/*.py', 'game/data/campaigns/*.json',
    'game/build_march_core.py', 'game/serve.py', 'tools/browser-tests/package*.json',
    'tools/population-balance/*.py', 'tools/perf31/*.py', 'tools/perf31/check.sh',
    'tools/map-545/check.sh', 'tools/grain33/check_legacy.py',
    'docs/verification/grain33/archive.sha256', 'docs/verification/perf31/plan.json',
    'docs/verification/population-balance/*.json','docs/verification/tax-long/scenarios.txt',
    'docs/testing.md', 'docs/map-development.md', 'tests/test_remake_map*.cjs',
    'tests/test_remake_strategy.cjs', 'tests/test_remake_*.py',
    'crates/march-core/src/*.rs','crates/march-core/Cargo.*', 'game/march-worker.js', 'game/wasm/march_core.wasm', 'tests/march_wasm_parity.cjs',
    'game/data/supplements/279-11.json', 'tools/winter-supply/speed.py', 'docs/verification/winter-supply/plan.json',
    'docs/verification/map-567/rules.json','docs/verification/tax-long/plan.json',
    'docs/verification/trade34/plan.json','docs/verification/trade34/results.json',
    'docs/verification/trade34/archive.sha256', 'tools/trade34/*.py',
    'game/app.js', 'game/campaign-ui.js', 'game/map-commerce.js',
    'game/map-topics.js', 'game/strategy.js', 'game/style.css'],text=True).splitlines()]
write(root/'SHA256SUMS', [*inputs,*root.glob('*'),*Path('tools/relief35').glob('*')])
