"""Check pinned exports and private inputs locally. Export only hashes and build identities."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
previous = here.parent/'observer-fresh-quotes'
root = here.parents[2]
base = '1d07cb91c8e9a7d8f72c750f9ca3448786cea1b3'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def git(*args):
    return check_output(['git', *args], cwd=root, text=True).strip()


def check_exports(sites):
    meta = json.loads((previous/'builds.json').read_text())
    identities = meta['builds']
    changed = git('diff','--name-only',identities['A']['commit'],base,'--','source','game','tests','crates')
    assert not changed,changed
    assets, packages = [], []
    for letter in 'AB':
        path = sites/('site-'+letter)
        pins = identities[letter]
        manifest = json.loads((path/'runtime/build.json').read_bytes())
        assert all(manifest[k] == pins[k] for k in ('commit','content_sha256'))
        files = {file.relative_to(path).as_posix(): digest(file)
                 for file in path.rglob('*') if file.is_file()}
        assert all(files[name] == h for name,h in pins['sha256'].items())
        assert {k:v for k,v in files.items() if k!='runtime/build.json'} == {
            k:v['sha256'] for k,v in manifest['files'].items()}
        assert len(files) == pins['files']+1
        with ZipFile(path/'runtime/python.zip') as archive:
            packages.append({k:sha256(archive.read(k)).hexdigest() for k in archive.namelist()})
        assets.append(files)
    def difference(a,b):
        return sorted(k for k in a.keys()|b.keys() if a.get(k)!=b.get(k))
    assert difference(*assets) == meta['changed_assets']
    assert difference(*packages) == meta['changed_modules']
    assert len(packages[0]) == len(packages[1])
    return dict(assets_per_build=len(assets[0]), commits={k:v['commit'] for k,v in identities.items()},
                changed_assets=meta['changed_assets'], changed_modules=meta['changed_modules'],
                pinned_build_sha256=digest(previous/'builds.json'))


def check_native():
    results = json.loads((previous/'campaigns.json').read_text())
    for name,n,loads in [('long',720,21),('cold',180,6)]:
        raw = gzip.decompress((previous/'raw'/(name+'-paired.jsonl.gz')).read_bytes())
        rows = list(map(json.loads,raw.splitlines()))
        row = results[name]
        assert row['completed'] == n == rows[-1]['completed'] == len(rows)-2
        assert row['reloads'] == loads == sum('state_checksum' in r for r in rows)
        assert row['sha256'] == sha256(raw).hexdigest() and row['final_checksum'] == rows[-1]['final_checksum']
        assert rows == list(map(json.loads,gzip.decompress(
            (here.parent/'observer-physical'/(name+'-control.jsonl.gz')).read_bytes()).splitlines()))
    return results


if __name__=='__main__':
    sites, saves, other = map(Path,sys.argv[1:])
    pins = json.loads((here.parent/'observer-negative-lane-optimization/identity.json').read_text())['inputs']
    for t in (1,181,721,736):
        assert digest(saves/('735.json' if t==736 else f'inputs/{t-1:03d}.json')) == pins[str(t)]
    assert digest(other) == '3597697ebd4763260e1579517628d0bea8d413495411f5d15385346ee356e0d9'
    print(json.dumps(dict(base=base, exports=check_exports(sites), checkpoints=pins, other=digest(other),
                          archived_native=check_native()),indent=2))
