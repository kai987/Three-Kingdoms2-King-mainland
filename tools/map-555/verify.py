"""Check the installed transport code, renderer and paired regression evidence."""
import ast
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

work = Path('build/m555')
bundle = work/'web'
manifest = json.loads((bundle/'runtime/build.json').read_text())
files = manifest['files']
for key in ('app.js', 'style.css', 'map-gis.js', 'map-landscape.js', 'map-ice.js', 'map-ice-surfaces.js'):
    content = (bundle/key).read_bytes()
    expected = (Path('game')/key).read_bytes()
    if key == 'style.css':
        expected = expected.replace(b"url('/assets/unifont.woff')", b"url('assets/unifont.woff')")
    assert content == expected and sha256(content).hexdigest() == files[key]['sha256'], key
html = (bundle/'index.html').read_text()
assert html.index('map-gis-data.js') < html.index('map-ice-surfaces.js') < html.index('map-ice.js')
with ZipFile(bundle/'runtime/python.zip') as archive:
    modules = sorted(Path('source/remake').rglob('*.py'))
    for module in modules:
        assert archive.read(module.as_posix()) == module.read_bytes(), module
print('Packaged scripts, stylesheet and load order OK. Python modules checked', len(modules))
print('Files', len(files), 'content SHA-256', manifest['content_sha256'])

with (work/'openings.tsv').open() as src:
    cases = list(csv.DictReader(src, delimiter='\t'))
assert len(cases) == 30 and all(row['legacy_reload'] == row['new_reload'] == 'OK' for row in cases)
assert all(not row['unavailable'] and int(row['directions_checked']) == 78 for row in cases)
print('Openings', len(cases), 'reloads', len(cases)*2, 'directions', len(cases)*78)
shards = [json.loads(line) for line in (work/'scope.json').read_text().splitlines()]
paths = [name for shard in shards for name in shard['files']]
assert len(shards) == 6 and len(paths) == len(set(paths)) == shards[0]['all_file_count']
for key in ('coastal_ice','world_climate'):
    assert f'tests/test_remake_{key}.py' in paths
print('CI inventory', len(paths), 'files, 6 shards (listing only)')


def failures(path):
    # Compare the exact subtest identifiers and failed values. Set order in
    # Python tracebacks varies. No pass/fail outcome is reclassified.
    out = []
    report = path.read_text()
    print(path.name, re.search(r'Ran \d+ tests', report)[0], report.rstrip().splitlines()[-1])
    for block in re.split(r'(?m)^={30,}\n', report)[1:]:
        name = block.splitlines()[0]
        assert name.startswith(('FAIL:', 'ERROR:')), name
        changes = re.search(r'AssertionError: Unexpected historical ability corrections: (\{[^\n]+\})',block)
        if changes:
            value = ','.join(sorted(ast.literal_eval(changes[1])))
        else:
            values = re.findall(r"(?m)^[+-] +'state': '([0-9a-f]{64})'", block)
            assert len(values) == 2, name
            value = ' != '.join(values)
        out.append((name, value))
    return sorted(out)


before = failures(work/'control.log')
after = failures(work/'units.log')
assert before == after, 'Historical regression signatures changed'
print('Historical failures shared with dc897f77', len(before))
with (work/'historical.tsv').open('w') as log:
    writer = csv.writer(log, delimiter='\t', lineterminator='\n')
    writer.writerow(['shared_failure','mismatch'])
    writer.writerows(before)
paired = (work/'before.tsv').read_bytes()
assert paired == (work/'after.tsv').read_bytes() and len(paired.splitlines()) == 45
print('Paired checkpoints identical', 44, sha256(paired).hexdigest())
