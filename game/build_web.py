#!/usr/bin/env python3
"""Build a self-contained or CDN-backed GitHub Pages game without rebuilding its catalogs.

Install the pinned core first: npm ci --prefix tools/web-runtime --ignore-scripts
Then: python3 -B game/build_web.py [--output build/web]
"""
from __future__ import annotations

import argparse
import ast
import gzip
import hashlib
from html import escape, unescape
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import zipfile

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / 'game'
PYODIDE_VERSION = '314.0.7'
APPROVED_PRODUCTION_REDIRECT = 'https://kai987.github.io/Three-Kingdoms2-King-mainland/'
PYODIDE_HASHES = {
    'pyodide.js': '3141b814715a72e59b51b1b18b9ceae5bf19f7c852417e431bb0a34feadf825c',
    'pyodide.mjs': '6f1d60f7bf529beb300f0f47983c921d3982363640ba20af0e38efdddbc66109',
    'pyodide.asm.mjs': 'f7cdc8ece80678ceb712f8e65ebe6d3a83203a180c399865f49612a051693635',
    'pyodide.asm.wasm': 'cc36e3cab04fdfc9a63ff13eb52eae2b911bf46c025cc7b281f394bd3de1d5e6',
    'python_stdlib.zip': 'fa1957e5777068fc4f7437f96d860ae2fbe9c19732ba06c84e004ec16dd7dd7a',
    'pyodide-lock.json': '5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010',
}
LICENSE_HASH = '1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5'
REGIONAL_MAP = 'assets/map-regions.webp'
DETAIL_MAPS = tuple(f'assets/map-detail/{projection}-{x}-{y}.webp'
                    for projection, count in [('eqc', 6), ('laea', 4)]
                    for x in range(count) for y in range(count))
EXTENT_MAPS = DETAIL_MAPS + ('assets/map-wide.webp', 'assets/map-wide-land.png') + tuple(
    f'assets/map-wide-{s}.webp' for s in ('spring', 'summer', 'autumn', 'winter'))
MARINE_MAPS = tuple(f'assets/map-{name}.webp' for name in (
    'river-boat', 'sea-junk', 'river-guard', 'sea-tower',
    'quay-ferry', 'quay-river', 'quay-sea', 'canal-ripples'))
FORT_PAINTINGS = tuple(f'art/map-400-forts/{s}.png' for s in ('towns/normal', 'towns/large', 'axis/giant'))
FORT_MAPS = tuple(f'assets/map-fort-{s}.webp' for s in ('normal', 'large', 'giant', 'outpost'))
SEASON_MAPS = tuple(f'assets/map-{s}.webp' for s in ('spring', 'summer', 'autumn', 'winter')) + ('assets/map-land.png',)
EXTRA_ASSETS = ('paths.js', 'browser-engine.js', 'browser-engine-worker.js')
BUILD_SCHEMA = 'tk2-static-build-v1'


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False,
                       separators=(',', ':')) + '\n').encode('utf-8')


def safe_read(root, name):
    """Only regular files inside a source root; never follow asset symlinks."""
    relative = PurePosixPath(name)
    if relative.is_absolute() or not relative.parts or '..' in relative.parts:
        raise ValueError('Invalid source path: ' + name)
    target = root
    for part in relative.parts:
        target = target / part
        if target.is_symlink():
            raise ValueError('Symlink cannot be published: ' + name)
    target.resolve().relative_to(root.resolve())
    return target.read_bytes()


def verify_regional_map(raw, assets=None):
    """Reject stale artwork without needing a browser to package the site."""
    record = json.loads(safe_read(HERE, 'map-source/regional-render.json'))
    water = json.loads(safe_read(HERE, 'map-source/atlas-water.json'))
    for name in ('config/river-bends-29.json', 'config/river-network.json',
                 'map-source/historic-water.svg', 'config/southern-29.json'):
        if water.get('inputs',{}).get(name) != sha256(safe_read(HERE, name)):
            raise ValueError('Stale atlas water. Run game/build_atlas_water.py')
    sources = ('campaign_crop.cjs', 'map-extent.js', 'assets/map-wide.webp',
               'render_regional_map.cjs', 'config/southern-29.json', 'build_map_relief.py', 'config/atlas-28.json', 'map-source/atlas-water.json',
               'build_atlas_water.py', 'map-source/regional-land.png',
               'map-source/ridges.png', 'map-source/forts.png',
               'map-source/hydrology-ground.png', 'map-relief.js', 'map-source/geographic-metres.zlib',
               'build_regional_relief.py', 'map-source/elevation-tiles.sha256', 'config/water-corrections.json',
               'map-geography.js','build_geography.py','geographic_routes.py','geographic_grid.py',
               'config/geographic-216.json','map-source/geographic-vectors.json','map-source/geographic-tiles.sha256')
    campaign = json.loads(safe_read(HERE, 'data/campaigns/200-01.json'))
    anchors = [[c['id'], c['position'], [round(v*1e6) for v in campaign['city_coordinates'][c['id']]]]
               for c in campaign['cities']]
    forts = {key: safe_read(HERE, key) if assets is None else assets.get(key, b'') for key in FORT_MAPS}
    tiles = {name: sha256(safe_read(HERE, name)) for name in DETAIL_MAPS if '/laea-' in name}
    if (record.get('schema') != 'regional-map-v2'
            or record.get('sourceTiles') != tiles
            or record.get('portraits') != {name: sha256(safe_read(ROOT, name)) for name in FORT_PAINTINGS}
            or record.get('forts') != {name: sha256(body) for name, body in forts.items()}
            or any(body[8:12] != b'WEBP' or len(body) > 512*1024 for body in forts.values())
            or record.get('output') != REGIONAL_MAP
            or record.get('preview') != sha256(safe_read(HERE, 'assets/map-geographic-preview.webp'))
            or record.get('anchors') != sha256(json_bytes(anchors))
            or record.get('pixels') != [5408, 4096] or len(raw) > 16*1024*1024
            or raw[8:12] != b'WEBP' or record.get('sha256') != sha256(raw)
            or record.get('inputs') != {name: sha256(safe_read(HERE, name)) for name in sources}):
        raise ValueError('Stale regional map. Run node game/render_regional_map.cjs')


def verify_world_surface(chart):
    # A current painting alone cannot certify the district water mask.
    data = json.loads(chart.partition(b'=')[2].rstrip(b';\n'))
    if data.get('reliefSha256') != sha256(safe_read(HERE, 'map-source/road-relief.zlib')):
        raise ValueError('Stale district water classification. Run game/build_world_chart.py')


def verify_extent(assets):
    verify_world_surface(assets['world-chart.js'])
    digest = sha256(safe_read(HERE, 'map-source/road-relief.zlib') + assets['assets/map-wide.webp'])
    if not assets['map-road-field.js'].partition(b'\n')[0].endswith(digest.encode()):
        raise ValueError('Stale road terrain. Run game/build_road_field.py')
    extent = safe_read(HERE, 'map-source/extent.json')
    if not assets['map-bridge-banks.js'].partition(b'\n')[0].endswith(sha256(extent).encode()):
        raise ValueError('Stale bridge banks. Run game/build_bridge_banks.py')
    pigment = json.loads(safe_read(HERE, 'map-source/estuary-render.json'))
    inputs = ('render_estuaries.cjs', 'map-source/extent.json', 'map-bridge-banks.js',
              'map-bridge-fit.js', 'project-map.js')
    outputs = ('map-estuaries.js', 'assets/map-estuaries.webp')
    if (pigment.get('inputs') != {name: sha256(safe_read(HERE, name)) for name in inputs}
            or pigment.get('outputs') != {name: sha256(assets.get(name, b'')) for name in outputs}):
        raise ValueError('Stale estuary art. Run node game/render_estuaries.cjs')
    record = json.loads(extent)
    sources = ('build_extent.py', 'render_extent.cjs', 'geographic_grid.py', 'geographic_routes.py',
               'river_widths.py', 'river_curves.py', 'map-river-curves.js', 'config/river-network.json', 'config/river-bends-29.json', 'config/atlas-28.json',
               'config/southern-29.json', 'config/maritime-211.json', 'build_map_bridges.cjs', 'map-source/atlas-water.json',
               'build_geography.py', 'render_regional_map.cjs', 'render_seasons.cjs', 'map-geography.js',
               'config/geographic-216.json', 'map-source/extent-tiles.sha256', 'map-source/geographic-vectors.json',
               'map-source/regional-land.png', 'map-source/valleys.png', 'map-source/woodlands.png', 'map-extent.js', 'world-chart.js', 'land-chart.js', 'map-geo-bridges.js', 'map-source/ridges.png','map-source/riparian.png')
    if (record.get('schema') != 'map-extent-v1' or record.get('bounds') != [72, -10, 144, 50]
            or record.get('inputs') != {name: sha256(safe_read(HERE, name)) for name in sources}
            or record.get('outputs') != {name: sha256(assets.get(name, b'')) for name in EXTENT_MAPS}
            or max(len(assets[name]) for name in EXTENT_MAPS) > 16*1024*1024):
        raise ValueError('Stale cylindrical map. Rebuild the elevation grid and run game/render_extent.cjs')


def verify_canal_art(assets):
    record = json.loads(safe_read(HERE, 'map-source/canal-render.json'))
    extent = json.loads(safe_read(HERE, 'map-source/extent.json'))
    files = {name: sha256(body) for name, body in assets.items()
             if name == 'map-canal-art.js' or name.startswith('assets/map-canals/')}
    if (not record.get('inputs') or record.get('grid') != extent['grid']
            or any(sha256(safe_read(HERE, name)) != digest for name, digest in record['inputs'].items())
            or record.get('outputs') != files or len(files) != 21):
        raise ValueError('Stale canal art. Run node game/render_canals.cjs with the current extent grid')

    beds = json.loads(safe_read(HERE, 'map-source/canal-beds.json'))
    rendered = {name: sha256(body) for name, body in assets.items()
                if name == 'map-canal-beds.js' or name.startswith('assets/map-waterworks/')}
    if (beds.get('inputs') != {name: sha256(assets[name]) for name in ('map-canal-data.js', 'map-gis-data.js')}
            or len(rendered) != 41 or beds.get('outputs') != rendered):
        raise ValueError('Stale seasonal canal beds. Run node tools/rain36/render.cjs with the 5.54 atlas')


def verify_seasons(assets):
    record = json.loads(safe_read(HERE, 'map-source/seasons.json'))
    sources = ('campaign_crop.cjs', 'map-extent.js', *(name.replace('map-', 'map-wide-') for name in SEASON_MAPS),
               'render_seasons.cjs', 'map-relief.js', 'map-source/hydrology-ground.png',
               'map-source/geographic-metres.zlib', 'map-source/atlas-water.json', 'map-geography.js')
    if (record.get('schema') != 'map-seasons-v1'
            or record.get('inputs') != {name: sha256(safe_read(HERE, name)) for name in sources}
            or record.get('outputs') != {name: sha256(assets.get(name, b'')) for name in SEASON_MAPS}
            or max(len(assets[name]) for name in SEASON_MAPS) >= 2*1024*1024
            or sum(len(assets[name]) for name in SEASON_MAPS) >= 6*1024*1024):
        raise ValueError('Stale seasonal layers. Run node game/render_seasons.cjs')


def static_allowlist():
    """Reuse the server's literal allowlist and its validated manifest expansion.

    Parsing the assignment avoids starting an HTTP server or copying all of
    game/. A new allowed asset automatically joins the next static release.
    """
    source = HERE / 'serve.py'
    tree = ast.parse(source.read_text(encoding='utf-8'))
    main = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'main')
    assignments = [node for node in main.body if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == 'static' for target in node.targets)]
    if len(assignments) != 1:
        raise ValueError('Expected one explicit server static allowlist')
    assets = ast.literal_eval(assignments[0].value)
    spec = importlib.util.spec_from_file_location('tk2_static_allowlist', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for helper in ('painted_portrait_static_assets', 'frontier_portrait_static_assets',
                   'audio_effect_static_assets', 'original_ui_static_assets', 'equipment_icon_static_assets',
                   'event_scene_static_assets', 'historical_cover_static_assets', 'court_ruler_static_assets',
                   'regional_art_static_assets',
                   'battle_static_assets', 'battlefield_static_assets', 'siege_static_assets', 'battle_marker_static_assets',
                   'soldier_combat_static_assets', 'map_detail_static_assets', 'map_canal_static_assets', 'enhanced_battle_static_assets'):
        assets.update(getattr(module, helper)())
    # The game uses one full painting per identity, including compact crops.
    if any(url.startswith(('/assets/portraits/', '/assets/civil-staff/')) for url in assets):
        raise ValueError('Archived portraits must not ship')
    for name in EXTRA_ASSETS:
        assets['/' + name] = (name, 'text/javascript; charset=utf-8')
    return {('index.html' if url == '/' else url.lstrip('/')): name
            for url, (name, unused_mime) in assets.items()}


def rewrite_html(raw, assets=None):
    html = raw.decode('utf-8')
    html = re.sub(r'\b(src|href)=([\"\'])/(?!/)', r'\1=\2', html)
    first_script = html.find('  <script ')
    if first_script < 0:
        raise ValueError('Missing game script entry')
    worker = (assets or {}).get('browser-engine-worker.js')
    if worker is None:
        worker = safe_read(HERE, 'browser-engine-worker.js')
    html = (html[:first_script] + '  <script src="paths.js" defer></script>\n'
            + '  <script src="browser-engine.js" data-worker-sha256="' + sha256(worker)
            + '" defer></script>\n' + html[first_script:])

    def version_tag(match):
        tag = match[0]
        attribute = 'src' if match[1].lower() == 'script' else 'href'

        def version_url(found):
            value = urlsplit(unescape(found[2]))
            if value.scheme or value.netloc or not value.path:
                return found[0]
            relative = PurePosixPath(value.path)
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('Invalid HTML asset path: ' + value.path)
            name = relative.as_posix()
            content = assets.get(name) if assets is not None else safe_read(HERE, name)
            if content is None:
                return found[0]
            query = [(key, item) for key, item in parse_qsl(value.query, keep_blank_values=True)
                     if key != 'v']
            query.append(('v', sha256(content)))
            address = urlunsplit(('', '', value.path, urlencode(query), value.fragment))
            return attribute + '=' + found[1] + escape(address, quote=True) + found[1]

        tag = re.sub(r'\b' + attribute + r'\s*=\s*([\"\'])([^\"\']*)\1',
                     version_url, tag, flags=re.IGNORECASE)
        if (assets and match[1].lower() == 'script'
                and re.search(r"""\bsrc\s*=\s*(["'])campaign-ui\.js(?:[?#][^"']*)?\1""", tag, re.I)):
            oils = {k: sha256(v) for k, v in assets.items() if k.startswith('assets/oil/')}
            if oils:
                tag = tag[:-1] + ' data-oil-set="' + sha256(json_bytes(oils)) + '">'
        if (assets and 'map-landscape.js' in assets and match[1].lower() == 'script'
                and re.search(r"""\bsrc\s*=\s*(["'])map-landscape\.js(?:[?#][^"']*)?\1""", tag, re.I)):
            tag = re.sub(r"""\sdata-(?:seasons|forts|detail|marine|gis)\s*=\s*(["'])[^"']*\1""", '', tag, flags=re.I)
            stamp = sha256(json_bytes([sha256(assets[key]) for key in SEASON_MAPS]))
            tag = tag[:-1] + ' data-seasons="' + stamp + '">'
            gis = {key: sha256(assets[key]) for key in sorted(assets)
                   if key.startswith('assets/map-426/') and key.endswith('.webp')}
            if gis:
                tag = tag[:-1] + ' data-gis="' + sha256(json_bytes(gis)) + '">'
            if all(key in assets for key in DETAIL_MAPS):
                detail = sha256(json_bytes([sha256(assets[key]) for key in DETAIL_MAPS]))
                tag = tag[:-1] + ' data-detail="' + detail + '">'
            if all(key in assets for key in MARINE_MAPS):
                marine = sha256(json_bytes([sha256(assets[key]) for key in MARINE_MAPS]))
                tag = tag[:-1] + ' data-marine="' + marine + '">'
            if all(key in assets for key in FORT_MAPS):
                forts = sha256(json_bytes([sha256(assets[key]) for key in FORT_MAPS]))
                tag = tag[:-1] + ' data-forts="' + forts + '">'
        if (assets and 'map-extent.js' in assets and match[1].lower() == 'script'
                and re.search(r'\bsrc\s*=\s*([\"\'])map-extent\.js(?:[?#][^\"\']*)?\1', tag, re.I)):
            stamp = sha256(json_bytes([sha256(assets[key]) for key in EXTENT_MAPS]))
            tag = tag[:-1] + ' data-extent="' + stamp + '">'
        terrain = (assets or {}).get(REGIONAL_MAP)
        if (terrain is not None and match[1].lower() == 'script'
                and re.search(r'\bsrc\s*=\s*([\"\'])map-terrain\.js(?:[?#][^\"\']*)?\1',
                              tag, flags=re.IGNORECASE)):
            # The runtime image is loaded after HTML parsing. Tie its cache key
            # to this release's bitmap rather than the script's code version.
            tag = re.sub(r'\sdata-art-sha256\s*=\s*([\"\'])[^\"\']*\1', '', tag,
                         flags=re.IGNORECASE)
            tag = tag[:-1] + ' data-art-sha256="' + sha256(terrain) + '">'
        return tag

    html = re.sub(r'<(script|link)\b[^>]*>', version_tag, html, flags=re.IGNORECASE)
    return html.encode('utf-8')


def publish_map_tiles(assets, delivery=None):
    """Share identical seasons of a single grid cell after source verification.

    Keep the data-gis stamp over the complete logical set. The cache worker
    and aliases use the same stamp, including when two seasons diverge again.
    """
    prefix = 'assets/map-426/'
    tile = re.compile(r'((?:d4/|d6/|mid/|d12/)?)(?:spring/|summer/|winter/)?(eqc--?\d+--?\d+\.webp)')
    files, aliases, grid = {}, {}, {}
    for path in sorted(assets):
        if not path.startswith(prefix) or not path.endswith('.webp'):
            continue
        name, raw = path[len(prefix):], assets[path]
        match = tile.fullmatch(name)
        digest = sha256(raw)
        if match:
            same = grid.setdefault((*match.groups(), digest), name)
            if same != name and assets[prefix + same] == raw:
                aliases[name] = same
                continue
        if match or name.endswith(('/world.webp', '/expanded.webp')) or name in ('world.webp', 'expanded.webp'):
            files[name] = [digest, len(raw)]
    if not files:
        return
    html = assets['index.html'].decode('utf-8')
    stamp = re.search(r' data-gis="([a-f0-9]{64})"', html)
    if not stamp or html.count(' data-gis="') != 1:
        raise ValueError('GIS asset stamp missing or ambiguous')
    routing = {}
    if delivery:
        routing['remote'] = delivery['origin'] + '/v1/' + delivery['groups']['map-426'] + '/' + prefix
    inventory = json_bytes(dict(version=stamp[1], files=files, **routing)).strip()
    template = safe_read(HERE, 'map-cache-sw.js')
    token = b'/* MAP_INVENTORY */null'
    if template.count(token) != 1:
        raise ValueError('Map cache worker inventory mismatch')
    worker = template.replace(token, inventory)
    data = escape(json_bytes(aliases).decode('utf-8').strip())
    attrs = f' data-shared-tiles="{data}" data-map-cache="{sha256(worker)}"'
    assets['index.html'] = (html[:stamp.end()] + attrs + html[stamp.end():]).encode('utf-8')
    assets['map-cache-sw.js'] = worker
    for key in aliases:
        del assets[prefix + key]


ART_GROUPS = ('map-426', 'event-scenes', 'officers', 'frontier', 'court/rulers',
              'map-detail', 'loading/history/4k')


# Additional portraits ship with Pages until they are part of a reviewed
# officers collection. Leave every existing CDN group's digest intact.
LOCAL_PORTRAITS = frozenset(f'assets/officers/historical-lady-{name}.webp'
                            for name in ('cai', 'donggui', 'liu', 'qiu', 'yuan', 'zhou'))


def publish_art(assets, delivery, *, revisions=None):
    """Fail closed if an asset group differs from the reviewed R2 publication."""
    origin = delivery['origin']
    if origin != 'https://tk2-art-cdn-v1.kai987.workers.dev' or set(delivery['groups']) != set(ART_GROUPS):
        raise ValueError('Unexpected artwork endpoint or collection')
    files = {}
    local = set(LOCAL_PORTRAITS.intersection(assets))
    # Verify the immutable CDN collection against its original inventory. A
    # replacement is delivered locally only if its own reviewed digest matches.
    # Removed files participate in the old digest but never enter the download list.
    previous = {}
    for key, row in (revisions or {}).items():
        # Only registered clerk busts enter the static allowlist. Retired
        # regional portraits have a different path and must stay retired.
        clerk = key in assets and re.fullmatch(
            r'assets/frontier/bust/local-[a-z_]{2,24}-(?:[1-9]|1[0-9]|2[0-5])\.webp', key)
        if not clerk and not re.fullmatch(
                r'assets/(?:(?:officers|frontier)/[a-z0-9_-]+|frontier/bust/kin-[0-9]{2,3}'
                r'|court/rulers/world-[a-z_]+-chief)\.webp', key):
            raise ValueError('Invalid portrait revision: ' + key)
        if row['after'] is None:
            if key in assets or not key.startswith('assets/frontier/local-'):
                raise ValueError('Unexpected retired portrait: ' + key)
        else:
            if key not in assets or sha256(assets[key]) != row['after']:
                raise ValueError('Unverified portrait replacement: ' + key)
            local.add(key)
        if key not in LOCAL_PORTRAITS:
            previous[key] = row['before']
    for group in ART_GROUPS:
        prefix = 'assets/' + group + '/'
        rows = [f'{key} {digest}\n' for key, digest in previous.items() if key.startswith(prefix)]
        for key in sorted(name for name in assets if name.startswith(prefix) and name not in local):
            if group == 'map-426' and not re.fullmatch(
                    r'(?:d4/|d6/|mid/|d12/)?(?:spring/|summer/|winter/)?(?:eqc--?\d+--?\d+|world|expanded)\.webp',
                    key[len(prefix):]):
                continue  # keep the small opening atlases and city sprites on Pages
            if not re.fullmatch(r'assets/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.webp', key):
                raise ValueError('Unexpected artwork file: ' + key)
            raw = assets[key]
            digest = sha256(raw)
            files[key] = dict(sha256=digest, bytes=len(raw))
            rows.append(f'{key} {digest}\n')
        if not rows or sha256(''.join(sorted(rows)).encode()) != delivery['groups'][group]:
            raise ValueError('Upload and verify updated CDN artwork before publishing: ' + group)
    routing = dict(delivery, local=sorted(local)) if local else delivery
    data = escape(json_bytes(routing).decode().strip(), quote=True)
    page = assets['index.html'].decode()
    if page.count('<script src="paths.js?') != 1:
        raise ValueError('Missing artwork router')
    page = page.replace('<script src="paths.js?', f'<script data-art="{data}" src="paths.js?', 1)
    page = page.replace('<head>', '<head>\n  <meta name="referrer" content="no-referrer">', 1)
    # Start the game Worker in parallel with styles and the remaining
    # deferred scripts. Preserve the order and integrity of both entries.
    bootstrap = re.findall(r'<script [^>]*src="(?:paths|browser-engine)\.js\?[^>]+></script>', page)
    if (len(bootstrap) != 2 or 'src="paths.js?' not in bootstrap[0]
            or '  <link ' not in page or '<head>' not in page):
        raise ValueError('Missing browser engine bootstrap')
    for tag in bootstrap:
        page = page.replace(tag, '', 1)
    tags = '\n  '.join(tag.replace(' defer>', '>') for tag in bootstrap)
    page = page.replace('  <link ', '  ' + tags + '\n  <link ', 1)
    assets['index.html'] = page.encode()
    assets['runtime/art.json'] = json_bytes(dict(**delivery, files=files))
    for key in files:
        del assets[key]


def rewrite_css(raw, name):
    # Styles live next to index.html today; retain the correct relative font URL
    # if a later allowlisted stylesheet is in a subdirectory.
    prefix = '../' * len(PurePosixPath(name).parent.parts)
    return re.sub(rb'url\(([\"\']?)/(?!/)',
                  lambda match: b'url(' + match[1] + prefix.encode(), raw)


def put(output, name, raw):
    relative = PurePosixPath(name)
    if relative.is_absolute() or not relative.parts or '..' in relative.parts:
        raise ValueError('Invalid output path: ' + name)
    path = output / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


def python_bundle(output):
    files = [(path.relative_to(ROOT).as_posix(), safe_read(ROOT, path.relative_to(ROOT).as_posix()))
             for path in sorted((ROOT / 'source/remake').rglob('*.py'))]
    files.append(('game/assets/map-presentation.json', safe_read(HERE, 'assets/map-presentation.json')))
    for name in ('assets/battlefields/index.json','config/battlefield-city-bindings.json',
                 'config/campaigns/youzhou-openings.json',
                 'config/route-geometry.json','config/battle-survey.json',
                 'config/references/original-battle-tactics-v1.json',
                 'config/references/original-battle-deployment-v1.json',
                 'config/references/original-battle-ai-deployment-v1.json',
                 'config/references/officer-troop-types-v1.json',
                 'config/references/officer-relations-v1.json'):
        files.append(('game/'+name,safe_read(HERE,name)))
    archive = output / 'runtime/python.zip'
    archive.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, raw in sorted(files):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, raw, compresslevel=9)
    return {'url': 'runtime/python.zip', 'sha256': sha256(archive.read_bytes())}


def runtime_catalogs(output):
    names = [name for group in ('campaigns', 'supplements')
             for name in json.loads(safe_read(HERE, f'data/{group}/index.json'))['catalogs']]
    rows, paths = [], []
    for name in names:
        raw = safe_read(HERE, 'data/' + name)
        data = json.loads(raw)
        identity = data['id']
        if not isinstance(identity, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', identity):
            raise ValueError('Invalid catalog identity')
        if any(row['id'] == identity for row in rows):
            raise ValueError('Duplicate catalog identity')
        url = f'runtime/catalogs/{identity}.json.gz'
        # Hash the exact original input, not JSON parsed and serialized again.
        # Catalog.sha256 and save import compatibility depend on those bytes.
        put(output, url, gzip.compress(raw, compresslevel=9, mtime=0))
        rows.append({'id': identity, 'url': url, 'path': '/tk2/game/data/' + name,
                     'sha256': sha256(raw), 'bytes': len(raw)})
        paths.append(HERE / 'data' / name)
    if not rows:
        raise ValueError('No campaign catalogs')
    sys.path.insert(0, str(ROOT / 'source'))
    from remake.session import CampaignSession
    from remake.preview_transport import pack
    previews = json_bytes(pack(CampaignSession(paths, preview_historical_women=True)._scenario_previews()))
    url = 'runtime/scenario-previews.json.gz'
    put(output, url, gzip.compress(previews, compresslevel=9, mtime=0))
    return rows, {'url': url, 'sha256': sha256(previews),
                  'encoding': 'gzip', 'bytes': len(previews)}


def opening_view(output, manifest):
    """Freeze only the empty session response. No campaign or RNG exists yet."""
    from remake.browser_runtime import BrowserRuntime
    paths = {row['id']: ROOT / row['path'].removeprefix('/tk2/') for row in manifest['catalogs']}
    packed = gzip.decompress((output / manifest['previews']['url']).read_bytes())
    runtime = BrowserRuntime(paths, json.loads(packed), manifest['initial_scenario'])
    reply = runtime.dispatch_shared_bytes('/api/state', known='scenarios-v1||')
    value = json.loads(reply['body'])
    if reply['status'] != 200 or value['view']['game'] is not None or value['view']['revision'] != 0:
        raise ValueError('Unexpected opening state')
    # The engine already receives these rows in a smaller, verified form.
    del value['shared_scenarios']
    raw = json_bytes(value)
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError('Opening view exceeds the browser limit')
    url = 'runtime/opening-view.json.gz'
    put(output, url, gzip.compress(raw, compresslevel=9, mtime=0))
    return dict(url=url, encoding='gzip', bytes=len(raw), sha256=sha256(raw))


def copy_pyodide(output):
    base = ROOT / 'tools/web-runtime'
    package = base / 'node_modules/pyodide'
    try:
        installed = json.loads((package / 'package.json').read_text())['version']
    except FileNotFoundError:
        raise ValueError('Run npm ci --prefix tools/web-runtime --ignore-scripts first') from None
    if installed != PYODIDE_VERSION:
        raise ValueError('Incorrect Pyodide version')
    for name, expected in PYODIDE_HASHES.items():
        raw = safe_read(package, name)
        if sha256(raw) != expected:
            raise ValueError('Pinned Pyodide core hash mismatch: ' + name)
        put(output, 'vendor/pyodide/' + name, raw)
    license_raw = safe_read(base, 'LICENSE-PYODIDE')
    if sha256(license_raw) != LICENSE_HASH:
        raise ValueError('Pinned Pyodide license hash mismatch')
    put(output, 'vendor/pyodide/LICENSE', license_raw)


def write_cloud_config(output):
    sys.path.insert(0, str(ROOT / 'source'))
    from remake.cloud_config import public_config
    config = public_config(HERE / 'config/cloud-save-public.json')
    # Use the exact production URL approved in the game's redirect allowlist.
    # Never infer an auth destination from the browser, build arguments or
    # local development settings.
    if config.get('enabled'):
        config['confirmationRedirectUrl'] = APPROVED_PRODUCTION_REDIRECT
    put(output, 'cloud-config.json', json_bytes(config))


def build(output, *, cdn=False):
    output = Path(output)
    if output.is_symlink():
        raise ValueError('Output cannot be a symlink')
    output = output.resolve()
    if output in ROOT.parents:
        raise ValueError('Output cannot replace a repository ancestor')
    if output == ROOT or any(output == protected or protected in output.parents
                             for protected in (HERE, ROOT / 'source', ROOT / '.git', ROOT / 'tools')):
        raise ValueError('Output cannot replace source or repository metadata')
    if output.exists() and any(output.iterdir()):
        marker = output / 'runtime/build.json'
        try:
            known = json.loads(marker.read_text())['schema'] == BUILD_SCHEMA
        except (OSError, ValueError, KeyError):
            known = False
        if not known:
            raise ValueError('Refusing to replace an unrecognized nonempty output directory')
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='tk2-web-', dir=output.parent))
    try:
        # The displayed mountain-art map must contain the current water/roads,
        # rather than an older complete bitmap that hides source-map edits.
        subprocess.run([sys.executable, '-B', str(HERE / 'build_terrain_art.py'), '--check'],
                       cwd=ROOT, check=True, stdout=subprocess.PIPE)
        subprocess.run([sys.executable, '-B', str(HERE / 'build_map_relief.py'), '--check'],
                       cwd=ROOT, check=True, stdout=subprocess.PIPE)
        assets = {}
        for name, source in static_allowlist().items():
            raw = safe_read(HERE, source)
            if name.endswith('.css'):
                raw = rewrite_css(raw, name)
            assets[name] = raw
        verify_regional_map(assets[REGIONAL_MAP], assets)
        verify_seasons(assets)
        verify_extent(assets)
        verify_canal_art(assets)
        assets['index.html'] = rewrite_html(assets['index.html'], assets)
        delivery = json.loads(safe_read(HERE, 'config/art-delivery.json')) if cdn else None
        publish_map_tiles(assets, delivery)
        if delivery:
            revisions = json.loads(safe_read(HERE, 'config/portrait-revisions.json'))
            publish_art(assets, delivery, revisions=revisions)
        for name, raw in assets.items():
            put(staging, name, raw)
        commit = os.environ.get('GITHUB_SHA') or subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
        copy_pyodide(staging)
        write_cloud_config(staging)
        catalogs, previews = runtime_catalogs(staging)
        initial_scenario = 'mainland184-02'
        if not any(row['id'] == initial_scenario for row in catalogs):
            raise ValueError('The default Yellow Turban campaign is required')
        manifest = {'schema': 'tk2-browser-engine-v1', 'pyodide_version': PYODIDE_VERSION,
                    'build_commit': commit, 'ai_wasm_sha256': sha256(assets['wasm/march_core.wasm']),
                    'python_bundle': python_bundle(staging), 'previews': previews,
                    'catalogs': catalogs, 'initial_scenario': initial_scenario}
        manifest['opening_view'] = opening_view(staging, manifest)
        put(staging, 'runtime/engine-manifest.json', json_bytes(manifest))
        put(staging, '.nojekyll', b'')
        files = {path.relative_to(staging).as_posix(): {'sha256': sha256(path.read_bytes()),
                                                     'bytes': path.stat().st_size}
                 for path in sorted(staging.rglob('*')) if path.is_file()}
        identity = {'schema': BUILD_SCHEMA, 'commit': commit, 'pyodide_version': PYODIDE_VERSION,
                    'files': files, 'content_sha256': sha256(json_bytes(files))}
        put(staging, 'runtime/build.json', json_bytes(identity))
        if output.exists():
            shutil.rmtree(output)
        staging.replace(output)
        return identity
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', '--out', type=Path, default=ROOT / 'build/web')
    parser.add_argument('--cdn', action='store_true', help='use the verified public artwork release')
    args = parser.parse_args()
    result = build(args.output, cdn=args.cdn)
    print(json.dumps({'output': str(args.output.resolve()), 'files': len(result['files']),
                      'bytes': sum(row['bytes'] for row in result['files'].values()),
                      'commit': result['commit'], 'content_sha256': result['content_sha256']}))


if __name__ == '__main__':
    main()
