"""Compare state, colour and network contents across four campaign clients."""
import json
from pathlib import Path

reference = Path(__file__).parent.parent/'map-29/observations.json'

def observations(file):
    observed = json.loads(file.read_bytes())
    assert not observed['errors'] and not observed['network']
    # Winter is also the opening screen. A cached winter response can be
    # reused. Require all resources, status codes, seasons and observations.
    files = set()
    for name, status in observed.pop('responses'):
        assert status == 200
        files.add(name)
    assert files == {'map-land.png', 'map-summer.webp','map-autumn.webp',
                     'map-winter.webp','map-spring.webp'}
    for row in observed['measurements']:
        for name, status in row.pop('received'):
            assert status == 200 and name in {'map-land.png','map-'+row['season']+'.webp'}
    return observed

sample = observations(reference)
assert observations(Path(__file__).with_name('observations.json')) == sample
for source,n in [('local-desktop',1),('local-touch',1),('static',2)]:
    paths = list(Path('build/map210-'+source).glob('*/observations.json'))
    assert len(paths)==n
    for path in paths:
        assert sample == observations(path),path
print('Four clients matched for all four turns.')
