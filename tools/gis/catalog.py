"""Reproduce the V1 inventory from the original survey receipts, never game output."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / 'docs/verification'
LOCK = ROOT / 'gis/baselines/physical-v1/sources.tsv'
PIN = 'ab43bdb545475cf28746019ad1f8faf2ddd0fc74fb60f9eed7bb32d56a1be614'


def receipt(path):
    for row in (EVIDENCE / path).read_text().splitlines():
        digest, name = row.split('  ', 1)
        yield name, digest


def inventory():
    files = {}

    def add(source, path, digest, url):
        if source in files:
            prior, paths, link = files[source]
            if prior != digest or link != url:
                raise ValueError(f'Inconsistent sources for {source}')
            paths.add(path)
        else:
            files[source] = (digest, {path}, url)

    for name, digest in json.loads((EVIDENCE / 'map-410/tiles.json').read_bytes()).items():
        add(f'glo30/{name}.tif', f'build/m410/raw/{name}.tif', digest,
            f'https://copernicus-dem-30m.s3.amazonaws.com/{name}/{name}.tif')

    for record, zoom in [('map-426/dem.sha256', 8), ('map-507/terrain.sha256', 6),
                         ('map-422/inputs.sha256', 0), ('map-548/inputs.sha256', 0)]:
        for path, digest in receipt(record):
            name = Path(path).stem
            if zoom and path.endswith('.png'):
                x, y = name.split('-')
                add(f'terrarium/{zoom}/{name}.png', path, digest,
                    f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{zoom}/{x}/{y}.png')
            elif path.endswith('.zip') and name in ('land', 'lakes', 'rivers_lake_centerlines'):
                scale = '50m' if zoom == 6 else '10m'
                add(f'natural-earth/{scale}/{name}.zip', path, digest,
                    f'https://naturalearth.s3.amazonaws.com/{scale}_physical/ne_{scale}_{name}.zip')
            elif path.endswith('.zip') and name in ('asia', 'eu', 'si', 'au'):
                key = 'as' if name == 'asia' else name
                filename = f'HydroRIVERS_v10_{key}_shp.zip'
                add('hydrorivers/' + filename, path, digest,
                    'https://data.hydrosheds.org/file/HydroRIVERS/' + filename)
            elif path == 'build/m422/width.zip':
                add('grwl/GRWL_summaryStats_V01.01.zip', path, digest,
                    'https://zenodo.org/records/1297434/files/GRWL_summaryStats_V01.01.zip')
            elif path == 'build/m506/Ecoregions2017.zip':
                add('resolve/Ecoregions2017.zip', path, digest,
                    'https://storage.googleapis.com/teow2016/Ecoregions2017.zip')

    rows = ['sha256\tobject\tcache_paths\torigin\n']
    for source, (digest, paths, url) in sorted(files.items()):
        rows.append(f'{digest}\t{source}\t{"|".join(sorted(paths))}\t{url}\n')
    return ''.join(rows).encode()


def check_pin(data):
    if hashlib.sha256(data).hexdigest() != PIN:
        raise ValueError('Physical V1 differs from its locked inventory. Use a new version.')


if __name__ == '__main__':
    expected = inventory()
    check_pin(expected)
    if LOCK.read_bytes() != expected:
        raise ValueError('V1 inventory mismatch')
    print('Verified physical-v1 from survey receipts:', len(expected.splitlines()) - 1)
