"""Static releases preserve catalog identity and expose only approved inputs."""
from pathlib import Path
from copy import deepcopy
import gzip
import hashlib
from html.parser import HTMLParser
import importlib.util
import json
import subprocess
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('tk2_build_web', ROOT / 'game/build_web.py')
WEB = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(WEB)
SERVER_SPEC = importlib.util.spec_from_file_location('tk2_battlefield_asset_server', ROOT / 'game/serve.py')
SERVER = importlib.util.module_from_spec(SERVER_SPEC)
SERVER_SPEC.loader.exec_module(SERVER)


class BattlefieldStaticBoundaries(unittest.TestCase):
    def fixture(self, folder):
        here = Path(folder) / 'game'
        base = here / 'assets/battlefields'
        base.mkdir(parents=True)
        maps = {ident: dict(id=ident, path=f'/assets/battlefields/{ident}.png')
                for ident in ('original-00', 'original-29')}
        data = dict(schema='tk2-original-battlefields-v1', maps=maps)
        (base / 'index.json').write_text(json.dumps(data))
        for ident in maps:
            (base / (ident + '.png')).write_bytes(b'public fixture')
        return here, base, data

    def test_battlefield_allowlist_is_exactly_the_shipped_index_and_thirty_pngs(self):
        static = SERVER.battlefield_static_assets(ROOT / 'game')
        expected = {'/assets/battlefields/index.json'} | {
            f'/assets/battlefields/original-{index:02d}.png' for index in range(30)}
        self.assertEqual(set(static), expected)
        for path, (relative, mime) in static.items():
            self.assertEqual(relative, path.lstrip('/'))
            self.assertEqual(mime, 'image/png' if path.endswith('.png')
                             else 'application/json; charset=utf-8')
        published = WEB.static_allowlist()
        self.assertEqual({path for path in published if path.startswith('assets/battlefields/')},
                         {path.lstrip('/') for path in expected})
        self.assertIn('battlefields.js', published)
        self.assertIn('config/battlefield-city-bindings.json', published)

    def test_unlisted_out_of_range_and_forged_manifest_paths_are_never_published(self):
        invalid = ['/assets/battlefields/original-30.png', '/assets/battlefields/original-99.png',
                   '/assets/battlefields/original-00.state', '/assets/battlefields/source.nes',
                   '/assets/battlefields/../outside.png', '/assets/battlefields/sub/inside.png',
                   '/assets/battlefields/%2e%2e/outside.png', '/assets/other.png',
                   'https://example.invalid/source.png']
        with tempfile.TemporaryDirectory() as folder:
            here, base, data = self.fixture(folder)
            for path in invalid:
                # An attacker cannot replace a known row's exact fixed path.
                data['maps']['original-00']['path'] = path
                data['maps']['original-30'] = dict(id='original-30', path=path)
                (base / 'index.json').write_text(json.dumps(data))
                for name in ('original-30.png', 'original-99.png', 'source.nes', 'unlisted.png'):
                    (base / name).write_bytes(b'private or unlisted')
                with self.subTest(path=path):
                    self.assertEqual(set(SERVER.battlefield_static_assets(here)), {
                        '/assets/battlefields/index.json', '/assets/battlefields/original-29.png'})

    def test_missing_or_malformed_metadata_and_missing_png_do_not_scan_the_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            here, base, data = self.fixture(folder)
            (base / 'original-00.png').unlink()
            (base / 'unlisted.png').write_bytes(b'not public')
            self.assertEqual(set(SERVER.battlefield_static_assets(here)), {
                '/assets/battlefields/index.json', '/assets/battlefields/original-29.png'})
            for raw in ('{', '[]', '{}', json.dumps(dict(schema='wrong', maps=data['maps'])),
                        json.dumps(dict(schema='tk2-original-battlefields-v1', maps=[]))):
                with self.subTest(raw=raw):
                    (base / 'index.json').write_text(raw)
                    self.assertEqual(set(SERVER.battlefield_static_assets(here)),
                                     {'/assets/battlefields/index.json'})
            (base / 'index.json').unlink()
            self.assertEqual(set(SERVER.battlefield_static_assets(here)),
                             {'/assets/battlefields/index.json'})

    def test_symlinked_asset_parents_metadata_and_png_are_refused(self):
        for entry in ('assets', 'battlefields', 'index.json', 'original-00.png'):
            with self.subTest(entry=entry), tempfile.TemporaryDirectory() as folder:
                here, base, data = self.fixture(folder)
                path = here / 'assets' if entry == 'assets' else base if entry == 'battlefields' else base / entry
                original = path.with_name(path.name + '.private')
                path.rename(original)
                path.symlink_to(original, target_is_directory=original.is_dir())
                result = SERVER.battlefield_static_assets(here)
                expected = {} if entry != 'original-00.png' else {
                    '/assets/battlefields/index.json': ('assets/battlefields/index.json', 'application/json; charset=utf-8'),
                    '/assets/battlefields/original-29.png': ('assets/battlefields/original-29.png', 'image/png')}
                self.assertEqual(result, expected)


class EventSceneStaticBoundaries(unittest.TestCase):
    def backdrop_size(self, raw):
        # Read canvas metadata without a codec dependency. The browser test
        # also decodes the published bytes and checks their intrinsic size.
        kind = raw[12:16]
        if kind == b'VP8 ':
            self.assertEqual(raw[23:26], b'\x9d\x01\x2a')
            width, height = struct.unpack_from('<HH', raw, 26)
            return width & 0x3fff, height & 0x3fff
        if kind == b'VP8L':
            self.assertEqual(raw[20:21], b'\x2f')
            bits, = struct.unpack_from('<I', raw, 21)
            return (bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1
        self.assertEqual(kind, b'VP8X')
        return int.from_bytes(raw[24:27], 'little') + 1, int.from_bytes(raw[27:30], 'little') + 1

    def test_historical_covers_have_distinct_previews_and_4k_art_at_both_entry_points(self):
        prefix = 'assets/loading/history/'
        data = ROOT / 'game/data'
        catalogs = json.loads((data / 'campaigns/index.json').read_bytes())['catalogs']
        expected = {}
        catalogs.extend(json.loads((data / 'supplements/index.json').read_bytes())['catalogs'])
        for name in catalogs:
            row = json.loads((data / name).read_bytes())
            key = row['id'].removeprefix('mainland')
            expected[f'{prefix}{key}.webp'] = (1672, 941)
            expected[f'{prefix}4k/{key}.webp'] = (3840, 2160)
            expected[f'assets/loading/chapters/{key}.webp'] = (512, 288)
        self.assertEqual(len(expected), 90)
        for key in ('zhang-jiao', 'changshe', 'guangzong', 'baima', 'longzhong', 'changban', 'xiaoyao', 'white-robes', 'yiling', 'eight-formations', 'wooden-ox', 'ganlu'):
            expected[f'{prefix}{key}.webp'] = (1672, 941)
            expected[f'{prefix}4k/{key}.webp'] = (3840, 2160)
        # Freeze the legacy editions. Each remaining Map 5.03 record
        # has its own preview and matching high-resolution file.
        art = (ROOT / 'tools/map-508/scenes.txt').read_text(encoding='utf-8').splitlines()
        self.assertEqual(len(art), 90)
        for i, row in enumerate(art, 1):
            if '|' in row:
                expected[f'{prefix}record-{i:03}.webp'] = (1672, 941)
                expected[f'{prefix}4k/record-{i:03}.webp'] = (3840, 2160)
        self.assertEqual(len(expected), 238)
        for i in range(101, 202):
            expected[f'{prefix}record-{i:03}.webp'] = (1672, 941)
            expected[f'{prefix}4k/record-{i:03}.webp'] = (3840, 2160)
        self.assertEqual(len(expected), 440)
        self.assertEqual(SERVER.historical_cover_static_assets(),
                         {'/' + name: (name, 'image/webp') for name in expected})
        published = {name: source for name, source in WEB.static_allowlist().items() if name.startswith((prefix, "assets/loading/chapters/"))}
        self.assertEqual(published, {name: name for name in expected})
        seen = set()
        for name, size in expected.items():
            with self.subTest(name=name):
                raw = WEB.safe_read(ROOT / 'game', name)
                self.assertEqual((raw[:4], raw[8:12]), (b'RIFF', b'WEBP'))
                self.assertEqual(self.backdrop_size(raw), size)
                digest = hashlib.sha256(raw).hexdigest()
                self.assertNotIn(digest, seen)
                seen.add(digest)

    def test_ruler_assets_are_bound_to_the_registry_at_both_entry_points(self):
        registry = (ROOT / 'game/court-rulers.js').read_text()
        people = json.loads(registry.split('Object.freeze(', 1)[1].split(');', 1)[0])
        self.assertEqual(len(people), 122)
        expected = {'/court-rulers.js': ('court-rulers.js', 'text/javascript; charset=utf-8')}
        for key in people:
            for tier in ('', 'thumb/'):
                name = f'assets/court/rulers/{tier}{key}.webp'
                expected['/' + name] = (name, 'image/webp')
                pixels = 176 if tier else people[key]
                self.assertEqual(self.backdrop_size(WEB.safe_read(ROOT / 'game', name)), (pixels, pixels))
        for identity in ('0521', '0952', '0553', '0032'):
            key = 'san14-candidate-' + identity
            self.assertIn(key, people)
            for tier, pixels in (('', 1080), ('thumb/', 176)):
                name = f'assets/court/rulers/imperial/{tier}{key}.webp'
                expected['/' + name] = (name, 'image/webp')
                raw = WEB.safe_read(ROOT / 'game', name)
                self.assertEqual(self.backdrop_size(raw), (pixels, pixels))
                self.assertNotEqual(raw, WEB.safe_read(ROOT / 'game', name.replace('imperial/', '')))
        self.assertEqual(SERVER.court_ruler_static_assets(),
                         {k:v for k,v in expected.items() if '/thumb/' not in k})
        published = WEB.static_allowlist()
        for url, (path, _) in expected.items():
            if '/thumb/' in url:
                self.assertNotIn(url[1:], published)
            else:
                self.assertEqual(published[url[1:]], path)
        self.assertFalse(any(path.startswith(('assets/portraits/', 'assets/civil-staff/'))
                             for path in published))

    def test_four_opening_paintings_keep_compatible_paths_and_offer_uhd(self):
        published = WEB.static_allowlist()
        seen = {}
        for name in ('river-dusk', 'winter-beacon', 'red-fleet', 'spring-town'):
            for folder in ('', 'refined/', '4k/'):
                path = f'assets/loading/{folder}{name}.webp'
                self.assertEqual(published[path], path)
                raw = WEB.safe_read(ROOT / 'game', path)
                self.assertEqual(self.backdrop_size(raw), (3840,2160) if folder == '4k/' else (1672,941))
                seen[name, folder] = hashlib.sha256(raw).digest()
        # Three repainted scenes use the same master for the two 1672px URLs.
        # No two scenes or UHD exports may collapse onto one another.
        for name in ('river-dusk', 'red-fleet', 'spring-town'):
            self.assertEqual(seen[name, ''], seen[name, 'refined/'])
        self.assertEqual(len(set(seen.values())), 9)

    def test_history_chapter_entries_match_the_rules_and_scene_allowlist(self):
        subprocess.run([sys.executable, '-B', 'game/build_history_arc.py', '--check'], cwd=ROOT, check=True)

    def test_event_backdrops_are_shipped_by_both_entry_points(self):
        static = SERVER.event_scene_static_assets()
        prefix = 'assets/event-scenes/'
        published = {name: relative for name, relative in WEB.static_allowlist().items()
                     if name.startswith(prefix)}
        expected = {f'{prefix}{name}.webp' for name in SERVER.EVENT_SCENE_IDS}
        self.assertEqual(published, {name: name for name in expected})
        self.assertEqual(static, {'/' + name: (name, 'image/webp') for name in expected})
        self.assertEqual({str(file.relative_to(ROOT / 'game'))
                          for file in (ROOT / 'game' / prefix).glob('*.webp')}, expected)
        self.assertEqual(len(expected), 260)
        manifest = json.loads((ROOT / 'docs/verification/event-oils/manifest.json').read_text())
        self.assertEqual(manifest['size'], [2172, 724])
        scenes = manifest['scenes']
        self.assertEqual(set(scenes), {Path(name).stem for name in expected})
        self.assertEqual(len({item['source'] for item in scenes.values()}), len(expected))
        for scene in ('first-mission', 'cao-ren', 'second-mission'):
            self.assertIn(f'{prefix}historical-runan-{scene}.webp', expected)
        hashes = {}
        for name in sorted(expected):
            with self.subTest(scene=name):
                raw = WEB.safe_read(ROOT / 'game', name)
                self.assertEqual((raw[:4], raw[8:12]), (b'RIFF', b'WEBP'))
                self.assertEqual(self.backdrop_size(raw), (2172, 724))
                digest = hashlib.sha256(raw).hexdigest()
                record = scenes[Path(name).stem]
                self.assertEqual(digest, record['output'])
                self.assertRegex(record['source'], r'^[0-9a-f]{64}$')
                if 'cover' in record:
                    self.assertEqual(hashlib.sha256((ROOT / record['cover']).read_bytes()).hexdigest(),
                                     record['coverSHA256'])
                self.assertNotIn(digest, hashes, f'{name} duplicates {hashes.get(digest)}')
                hashes[digest] = name


class SoldierCombatStaticBoundaries(unittest.TestCase):
    PREFIX = '/assets/soldier-combat-actions-v1/'

    def fixture(self, folder):
        here = Path(folder) / 'game'
        base = here / self.PREFIX.lstrip('/')
        base.mkdir(parents=True)
        def chunk(kind, value):
            return struct.pack('>I', len(value)) + kind + value + struct.pack('>I', zlib.crc32(kind + value) & 0xffffffff)
        png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 256, 64, 8, 6, 0, 0, 0))
               + chunk(b'IDAT', zlib.compress((b'\0' + bytes(256 * 4)) * 64)) + chunk(b'IEND', b''))
        types = {}
        for kind in ('infantry', 'archer', 'cavalry', 'general'):
            types[kind] = {}
            for action in (('melee', 'ranged') if kind == 'archer' else ('melee',)):
                types[kind][action] = {}
                phases = ('ready', 'windup', 'strike', 'recover') if action == 'melee' else ('nock', 'draw', 'release', 'recover')
                for side in ('friendly', 'enemy'):
                    name = f'{kind}-{action}-{side}.png'
                    (base / name).write_bytes(png)
                    types[kind][action][side] = dict(path=self.PREFIX + name, width=256, height=64,
                        facing='right', anchor=dict(x=8, y=16), sha256=hashlib.sha256(png).hexdigest(),
                        frames=[dict(phase=phase, source_rect=[n * 64, 0, 64, 64]) for n, phase in enumerate(phases)])
        proof = json.dumps(dict(schema='tk2-soldier-combat-actions-provenance-v1', originals_retained=True)).encode()
        (base / 'provenance.json').write_bytes(proof)
        data = dict(schema='tk2-soldier-combat-actions-v1', scale=4, logical_size=[16, 16],
                    frame_size=[64, 64], frames_per_action=4, originals_retained=True, types=types,
                    provenance=dict(path=self.PREFIX + 'provenance.json', sha256=hashlib.sha256(proof).hexdigest()))
        (base / 'index.json').write_text(json.dumps(data))
        return here, base, data

    def test_literal_ten_atlases_and_provenance_are_the_only_publishable_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            here, base, data = self.fixture(folder)
            (base / 'old-save.json').write_text('private')
            (base / 'source.png').write_bytes(b'private study')
            result = SERVER.soldier_combat_static_assets(here)
            expected = {self.PREFIX + name for name in ('index.json', 'provenance.json')}
            expected.update(row['path'] for actions in data['types'].values()
                            for sides in actions.values() for row in sides.values())
            self.assertEqual(len(expected), 12)
            self.assertEqual(set(result), expected)
            self.assertTrue(all(path.lstrip('/') == value[0] for path, value in result.items()))

    def test_missing_corrupt_and_rehashed_wrong_size_png_fail_closed(self):
        for mutation in ('missing', 'corrupt', 'wrong-size'):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as folder:
                here, base, data = self.fixture(folder)
                target = base / 'infantry-melee-friendly.png'
                if mutation == 'missing':
                    target.unlink()
                elif mutation == 'corrupt':
                    target.write_bytes(b'changed pixels')
                else:
                    raw = bytearray(target.read_bytes())
                    raw[16:20] = struct.pack('>I', 255)
                    target.write_bytes(raw)
                    data['types']['infantry']['melee']['friendly']['sha256'] = hashlib.sha256(raw).hexdigest()
                    (base / 'index.json').write_text(json.dumps(data))
                self.assertEqual(SERVER.soldier_combat_static_assets(here), {})

    def test_forged_action_geometry_phase_or_path_cannot_widen_the_allowlist(self):
        changes = [lambda d: d.update(schema='wrong'), lambda d: d.update(scale=2),
                   lambda d: d.update(logical_size=[32, 32]), lambda d: d.update(frames_per_action=8),
                   lambda d: d['types']['infantry'].update(ranged=deepcopy(d['types']['archer']['ranged'])),
                   lambda d: d['types']['general']['melee'].pop('enemy'),
                   lambda d: d['types']['archer']['ranged']['friendly']['frames'][2].update(phase='windup'),
                   lambda d: d['types']['infantry']['melee']['friendly']['frames'][1].update(source_rect=[0, 0, 64, 64]),
                   lambda d: d['types']['infantry']['melee']['friendly'].update(path='/etc/passwd'),
                   lambda d: d['types']['infantry']['melee']['friendly'].update(path=self.PREFIX + '../private.png'),
                   lambda d: d['provenance'].update(path=self.PREFIX + 'old-save.json'),
                   lambda d: d.update(originals_retained=False)]
        for number, change in enumerate(changes):
            with self.subTest(change=number), tempfile.TemporaryDirectory() as folder:
                here, base, data = self.fixture(folder)
                change(data)
                (base / 'index.json').write_text(json.dumps(data))
                self.assertEqual(SERVER.soldier_combat_static_assets(here), {})

    def test_symlinked_asset_parents_manifest_provenance_and_atlas_are_refused(self):
        for entry in ('assets', 'soldier-combat-actions-v1', 'index.json', 'provenance.json', 'infantry-melee-friendly.png'):
            with self.subTest(entry=entry), tempfile.TemporaryDirectory() as folder:
                here, base, data = self.fixture(folder)
                target = here / 'assets' if entry == 'assets' else base if entry == 'soldier-combat-actions-v1' else base / entry
                original = target.with_name(target.name + '.private')
                target.rename(original)
                target.symlink_to(original, target_is_directory=original.is_dir())
                self.assertEqual(SERVER.soldier_combat_static_assets(here), {})

    def test_current_shipped_manifest_is_in_static_release_but_studies_are_private(self):
        published = SERVER.soldier_combat_static_assets(ROOT / 'game')
        self.assertEqual(len(published), 12)
        built = WEB.static_allowlist()
        self.assertEqual({name for name in built if name.startswith(self.PREFIX.lstrip('/'))},
                         {name.lstrip('/') for name in published})
        self.assertFalse(any(name.startswith('art/') for name in built))


class WebBuildBoundaries(unittest.TestCase):
    def test_portrait_revisions_keep_the_published_inventory_immutable(self):
        original = {'index.html': b'<head>  <link rel="stylesheet"><script src="paths.js?v=x" defer></script>'
                                  b'<script src="browser-engine.js?v=y" defer></script></head>'}
        groups = {}
        for group in WEB.ART_GROUPS:
            key = f'assets/{group}/world.webp'
            original[key] = group.encode()
            groups[group] = WEB.sha256(f'{key} {WEB.sha256(original[key])}\n'.encode())
        delivery = dict(origin='https://tk2-art-cdn-v1.kai987.workers.dev', groups=groups)
        image = 'assets/officers/world.webp'
        removed = 'assets/frontier/local-zhouhu-1.webp'
        old_row = f'{removed} {WEB.sha256(b"retired")}\n'
        other = 'assets/frontier/world.webp'
        groups['frontier'] = WEB.sha256((old_row + f'{other} {WEB.sha256(original[other])}\n').encode())
        revisions = {image: dict(before=WEB.sha256(original[image]), after=WEB.sha256(b'new')),
                     removed: dict(before=WEB.sha256(b'retired'), after=None)}
        with self.assertRaisesRegex(ValueError, 'replacement'):
            WEB.publish_art(original.copy(), delivery, revisions=revisions)
        original[image] = b'new'
        with self.assertRaisesRegex(ValueError, 'retired'):
            WEB.publish_art({**original, removed: b'retired'}, delivery, revisions=revisions)
        with self.assertRaisesRegex(ValueError, 'Upload'):
            WEB.publish_art(original.copy(), delivery, revisions={image: revisions[image]})
        ruler = 'assets/court/rulers/world-okjeo-chief.webp'
        retired_key = 'assets/court/rulers/world.webp'
        old_ruler = original.pop(retired_key)
        groups['court/rulers'] = WEB.sha256(f'{ruler} {WEB.sha256(old_ruler)}\n'.encode())
        original[ruler] = b'repainted'
        rule = dict(before=WEB.sha256(old_ruler), after=WEB.sha256(original[ruler]))
        for invalid in ('thumb/world-okjeo-chief', '../world-okjeo-chief', 'other'):
            with self.assertRaisesRegex(ValueError, 'Invalid portrait revision'):
                WEB.publish_art(original.copy(), delivery, revisions={
                    f'assets/court/rulers/{invalid}.webp': rule})
        revisions[ruler] = rule
        child = 'assets/frontier/bust/kin-13.webp'
        for invalid in ('kin-1', 'kin-13/other', 'local-zhouhu-1', '../kin-13',
                        'local-dayuan-26', 'local-../dayuan-25', 'local-dayuan-25/other'):
            with self.assertRaisesRegex(ValueError, 'Invalid portrait revision'):
                WEB.publish_art(original.copy(), delivery, revisions={
                    f'assets/frontier/bust/{invalid}.webp': rule})
        original[child] = b'new child'
        revisions[child] = dict(before=WEB.sha256(b'old child'), after=WEB.sha256(original[child]))
        child_row = f'{child} {revisions[child]["before"]}\n'
        clerk = 'assets/frontier/bust/local-dayuan-25.webp'
        original[clerk] = b'new clerk'
        revisions[clerk] = dict(before=WEB.sha256(b'old clerk'), after=WEB.sha256(original[clerk]))
        clerk_row = f'{clerk} {revisions[clerk]["before"]}\n'
        groups['frontier'] = WEB.sha256((child_row + clerk_row + old_row + f'{other} {WEB.sha256(original[other])}\n').encode())
        with self.assertRaisesRegex(ValueError, 'replacement'):
            WEB.publish_art({**original, clerk: b'wrong clerk'}, delivery, revisions=revisions)
        with self.assertRaisesRegex(ValueError, 'replacement'):
            WEB.publish_art({**original, child: b'wrong child'}, delivery, revisions=revisions)
        WEB.publish_art(original, delivery, revisions=revisions)
        self.assertIn(ruler.encode(), original['index.html'])
        self.assertIn(ruler, original)
        self.assertNotIn(ruler, json.loads(original['runtime/art.json'])['files'])
        self.assertEqual(original[image], b'new')
        self.assertIn(image.encode(), original['index.html'])
        files = json.loads(original['runtime/art.json'])['files']
        self.assertIn(other, files)
        self.assertEqual(original[child], b'new child')
        self.assertIn(child.encode(), original['index.html'])
        self.assertNotIn(child, files)
        self.assertEqual(original[clerk], b'new clerk')
        self.assertIn(clerk.encode(), original['index.html'])
        self.assertNotIn(clerk, files)
        self.assertNotIn(image, files)
        self.assertNotIn(removed, files)
        self.assertNotIn(removed, original)

    def test_independent_art_inventory_is_closed_and_reproducible(self):
        origin = 'https://tk2-art-cdn-v1.kai987.workers.dev'
        delivery = dict(origin=origin, groups={})
        assets = {'index.html': b'<head>  <link rel="stylesheet"><script src="paths.js?v=x" defer></script>'
                                b'<script src="browser-engine.js?v=y" defer></script></head>',
                  'assets/map-426/atlas1/world.webp': b'preview'}
        for group in WEB.ART_GROUPS:
            key = f'assets/{group}/world.webp'
            assets[key] = group.encode()
            delivery['groups'][group] = WEB.sha256(f'{key} {WEB.sha256(assets[key])}\n'.encode())
        local = 'assets/officers/historical-lady-qiu.webp'
        assets[local] = b'local portrait'
        changed = dict(assets, **{'assets/officers/world.webp': b'changed'})
        with self.assertRaisesRegex(ValueError, 'Upload'):
            WEB.publish_art(changed, delivery)
        self.assertEqual(set(assets), set(changed))
        with self.assertRaisesRegex(ValueError, 'endpoint'):
            WEB.publish_art(assets, dict(delivery, origin='https://example.org'))
        WEB.publish_art(assets, delivery)
        files = json.loads(assets['runtime/art.json'])['files']
        self.assertEqual(len(files), len(WEB.ART_GROUPS))
        self.assertEqual(set(assets), {'assets/map-426/atlas1/world.webp', 'index.html', 'runtime/art.json', local})
        self.assertEqual(assets[local], b'local portrait')
        self.assertNotIn(local, files)
        self.assertIn(local.encode(), assets['index.html'])
        self.assertEqual(files['assets/officers/world.webp']['sha256'], WEB.sha256(b'officers'))
        html = assets['index.html']
        self.assertLess(html.index(b'paths.js'), html.index(b'browser-engine.js'))
        self.assertLess(html.index(b'browser-engine.js'), html.index(b'<link'))
        self.assertIn(b'no-referrer', html)

    def test_project_paths_are_relative_without_changing_external_urls(self):
        html = WEB.rewrite_html(b'<link href="/style.css">\n  <script src="/app.js" defer></script><a href="https://example.com/">link</a>')
        self.assertIn(b'href="style.css?v=', html)
        self.assertIn(b'src="app.js?v=', html)
        self.assertIn(b'https://example.com/', html)
        self.assertLess(html.index(b'paths.js'), html.index(b'browser-engine.js'))
        self.assertLess(html.index(b'browser-engine.js'), html.index(b'app.js'))
        self.assertEqual(WEB.rewrite_css(b"src:url('/assets/font.woff');x:url(https://x/)", 'style.css'),
                         b"src:url('assets/font.woff');x:url(https://x/)")

    def test_local_script_and_stylesheet_versions_hash_the_published_contents(self):
        assets = {'style.css': b'published-relative-css', 'app.js': b'current-app',
                  'paths.js': b'current-paths', 'browser-engine.js': b'current-engine',
                  'browser-engine-worker.js': b'current-worker'}
        raw = (b'<link href="/style.css?theme=pixel&amp;v=old#font">\n'
               b'<link href="https://external.example/theme.css">\n'
               b'  <script src="/app.js?v=old" defer></script>')
        rewritten = WEB.rewrite_html(raw, assets)
        self.assertIn(('href="style.css?theme=pixel&amp;v=' + WEB.sha256(assets['style.css'])
                       + '#font"').encode(), rewritten)
        for name in ('app.js', 'paths.js', 'browser-engine.js'):
            self.assertIn(('src="' + name + '?v=' + WEB.sha256(assets[name]) + '"').encode(), rewritten)
        self.assertIn(('data-worker-sha256="' + WEB.sha256(assets['browser-engine-worker.js'])
                       + '"').encode(), rewritten)
        self.assertIn(b'href="https://external.example/theme.css"', rewritten)
        self.assertNotIn(b'v=old', rewritten)
        with self.assertRaisesRegex(ValueError, 'Invalid HTML asset path'):
            WEB.rewrite_html(b'  <script src="/../private.js"></script>', assets)

    def test_safe_read_rejects_symlinks_and_traversal(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'target').write_bytes(b'public')
            (root / 'link').symlink_to(root / 'target')
            for path in ('link', '../target', '/target'):
                with self.assertRaises(ValueError):
                    WEB.safe_read(root, path)
            self.assertEqual(WEB.safe_read(root, 'target'), b'public')

    def test_district_water_must_follow_the_routing_grid(self):
        chart = WEB.safe_read(WEB.HERE, 'world-chart.js')
        WEB.verify_world_surface(chart)
        with patch.object(WEB, 'safe_read', return_value=b'changed relief'):
            with self.assertRaisesRegex(ValueError, 'Stale district water'):
                WEB.verify_world_surface(chart)
        with self.assertRaisesRegex(ValueError, 'Stale district water'):
            WEB.verify_world_surface(b'globalThis.GameWorldChart={"water":[]};\n')

    def test_regional_map_is_current_and_its_inputs_are_not_published(self):
        names = WEB.static_allowlist()
        self.assertEqual(names[WEB.REGIONAL_MAP], WEB.REGIONAL_MAP)
        self.assertNotIn('map-source/regional-land.png', names)
        raw = WEB.safe_read(WEB.HERE, WEB.REGIONAL_MAP)
        WEB.verify_regional_map(raw)
        with self.assertRaisesRegex(ValueError, 'Stale regional map'):
            WEB.verify_regional_map(raw[:-1])
        original = WEB.safe_read
        def stale(root, name):
            return b'changed' if name == 'map-relief.js' else original(root, name)
        with patch.object(WEB, 'safe_read', side_effect=stale):
            with self.assertRaisesRegex(ValueError, 'Stale regional map'):
                WEB.verify_regional_map(raw)

    def test_painted_city_textures_are_published_versioned_and_checked(self):
        names = WEB.static_allowlist()
        self.assertNotIn('map-source/forts.png', names)
        self.assertNotIn('map-source/ridges.png', names)
        raw = WEB.safe_read(WEB.HERE, WEB.REGIONAL_MAP)
        assets = {name: WEB.safe_read(WEB.HERE, names[name])
                  for name in (*WEB.SEASON_MAPS, *WEB.FORT_MAPS, 'map-landscape.js')}
        WEB.verify_regional_map(raw, assets)
        tag = b'  <script src="/map-landscape.js" defer></script>'
        first = WEB.rewrite_html(tag, assets)
        self.assertRegex(first, rb'data-forts="[a-f0-9]{64}"')
        for name in WEB.FORT_MAPS:
            changed = {**assets, name: assets[name][:-1]}
            with self.assertRaisesRegex(ValueError, 'Stale regional map'):
                WEB.verify_regional_map(raw, changed)
            self.assertNotEqual(first, WEB.rewrite_html(tag, changed))

    def test_shared_map_tiles_only_collapse_identical_seasons_of_one_cell(self):
        from html import unescape
        prefix = 'assets/map-426/'
        names = ('eqc-0-0', 'winter/eqc-0-0', 'spring/eqc-0-0', 'eqc-0-1',
                 'd4/eqc-0-0', 'd4/winter/eqc-0-0', 'winter/world', 'world', 'normal')
        source = {prefix + name + '.webp': b'water' for name in names}
        source[prefix+'spring/eqc-0-0.webp'] = b'land!'
        source['index.html'] = b'<script data-gis="' + b'2'*64 + b'"></script>'
        outputs = []
        for fixture in (source, dict(reversed(list(source.items())))):
            published = fixture.copy()
            WEB.publish_map_tiles(published)
            tag = unescape(published['index.html'].decode().split('data-shared-tiles="')[1].split('"')[0])
            aliases = json.loads(tag)
            self.assertEqual(aliases, {'winter/eqc-0-0.webp': 'eqc-0-0.webp',
                                       'd4/winter/eqc-0-0.webp': 'd4/eqc-0-0.webp'})
            self.assertEqual(set(fixture) - set(published), {prefix + k for k in aliases})
            for k, v in aliases.items():
                self.assertEqual(fixture[prefix+k], published[prefix+v])
            self.assertIn(WEB.sha256(published['map-cache-sw.js']).encode(), published['index.html'])
            self.assertNotIn(b'/* MAP_INVENTORY */', published['map-cache-sw.js'])
            outputs.append(published)
        self.assertEqual(*outputs)

    def test_gis_cache_key_tracks_world_tiles_and_forts(self):
        tag = b'  <script src="/map-landscape.js" defer></script>'
        assets = {key: b'test' for key in (*WEB.SEASON_MAPS, 'map-landscape.js')}
        keys = ['assets/map-426/' + name + '.webp' for name in
                ('world', 'eqc-0-0', 'normal', 'winter/eqc--2--2', 'spring/expanded', 'summer/world',
                 'atlas1/world', 'atlas2/spring/expanded', 'atlas4/winter/world',
                 'd4/eqc--2--2', 'd6/winter/eqc-1-1', 'd12/summer/eqc-11-11',
                 'mid/eqc-0-0', 'mid/winter/eqc--2--2', 'mid/spring/eqc-11-11', 'mid/summer/eqc-3-8')]
        self.assertTrue(set(keys) <= WEB.static_allowlist().keys())
        assets.update(dict.fromkeys(keys, b'v1'))
        first = WEB.rewrite_html(tag, assets)
        self.assertRegex(first, rb'data-gis="[a-f0-9]{64}"')
        self.assertEqual(first, WEB.rewrite_html(tag, dict(reversed(list(assets.items())))))
        for key in keys:
            self.assertNotEqual(first, WEB.rewrite_html(tag, {**assets, key: b'v2'}))

    def test_marine_sprites_and_water_are_published_and_versioned(self):
        names = WEB.static_allowlist()
        self.assertNotIn('map-source/merchant-vessels.png', names)
        self.assertNotIn('map-source/riparian.png', names)
        self.assertNotIn('assets/map-riparian.webp', names)
        self.assertNotIn('assets/map-riparian.webp', WEB.MARINE_MAPS)
        assets = {key: WEB.safe_read(WEB.HERE, names[key])
                  for key in (*WEB.SEASON_MAPS, *WEB.MARINE_MAPS, 'map-landscape.js')}
        tag = b'  <script src="/map-landscape.js" defer></script>'
        first = WEB.rewrite_html(tag, assets)
        self.assertRegex(first, rb'data-marine="[a-f0-9]{64}"')
        for key in WEB.MARINE_MAPS:
            self.assertEqual(assets[key][8:12], b'WEBP')
            self.assertNotEqual(first, WEB.rewrite_html(tag, {**assets, key: assets[key][:-1]}))

    def test_season_layers_publish_static_assets_and_refuse_stale_art(self):
        names = WEB.static_allowlist()
        self.assertEqual(names['map-landscape.js'], 'map-landscape.js')
        self.assertNotIn('map-source/seasons.json', names)
        assets = {name: WEB.safe_read(WEB.HERE, names[name]) for name in WEB.SEASON_MAPS}
        WEB.verify_seasons(assets)
        assets.update({'map-landscape.js': b'test', 'paths.js': b'paths',
                       'browser-engine.js': b'engine', 'browser-engine-worker.js': b'worker'})
        tag = b'  <script src="/map-landscape.js" defer></script>'
        first = WEB.rewrite_html(tag, assets)
        self.assertRegex(first, rb'data-seasons="[a-f0-9]{64}"')
        for name in WEB.SEASON_MAPS:
            changed = {**assets, name: assets[name][:-1]}
            with self.assertRaisesRegex(ValueError, 'Stale seasonal layers'):
                WEB.verify_seasons(changed)
            self.assertNotEqual(first, WEB.rewrite_html(tag, changed))

    def test_terrain_image_cache_key_tracks_the_published_bitmap(self):
        assets = {'map-terrain.js': b'terrain-loader',
                  'assets/map-regions.webp': b'current-map-image',
                  'paths.js': b'paths', 'browser-engine.js': b'engine',
                  'browser-engine-worker.js': b'worker'}
        raw = b'  <script src="/map-terrain.js" data-art-sha256="stale" defer></script>'
        first = WEB.rewrite_html(raw, assets)
        assets['assets/map-regions.webp'] = b'updated-map-image'
        second = WEB.rewrite_html(raw, assets)
        self.assertNotEqual(first, second)
        self.assertIn(('data-art-sha256="' + WEB.sha256(b'updated-map-image') + '"').encode(), second)
        self.assertNotIn(b'data-art-sha256="stale"', second)

    def test_output_refuses_unrecognized_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'keep.txt').write_text('unrelated')
            with self.assertRaisesRegex(ValueError, 'unrecognized'):
                WEB.build(root)
            self.assertEqual((root / 'keep.txt').read_text(), 'unrelated')

    def test_failed_terrain_preflight_preserves_the_previous_release(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'release'
            (output / 'runtime').mkdir(parents=True)
            identity = json.dumps({'schema': WEB.BUILD_SCHEMA}).encode()
            (output / 'runtime/build.json').write_bytes(identity)
            (output / 'index.html').write_bytes(b'previous playable release')
            failure = WEB.subprocess.CalledProcessError(1, ['terrain-art', '--check'])
            with patch.object(WEB.subprocess, 'run', side_effect=failure):
                with self.assertRaises(WEB.subprocess.CalledProcessError):
                    WEB.build(output)
            self.assertEqual((output / 'runtime/build.json').read_bytes(), identity)
            self.assertEqual((output / 'index.html').read_bytes(), b'previous playable release')
            self.assertEqual(sorted(path.name for path in Path(folder).iterdir()), ['release'])

    def test_server_allowlist_does_not_publish_private_config_or_history(self):
        assets = WEB.static_allowlist()
        for required in ('app.js', 'paths.js', 'browser-engine-worker.js', 'wasm/march_core.wasm',
                         'locales/ui-ja.json', 'assets/map-western-range.png'):
            self.assertIn(required, assets)
        self.assertNotIn('config/cloud-save-public.json', assets)
        self.assertNotIn('data/campaigns/index.json', assets)
        self.assertFalse(any(name.startswith(('map-source/', 'art/', '.env')) for name in assets))

    def test_officer_biographies_cover_the_named_roster_and_publish_at_the_game_asset_path(self):
        asset_path = 'assets/officer-biographies.json'
        biographies = json.loads((ROOT / 'game' / asset_path).read_text())
        roster = json.loads((ROOT / 'game/config/campaigns/people.json').read_text())
        self.assertIn(asset_path, WEB.static_allowlist())
        self.assertEqual(biographies['schema'], 'tk2-officer-biographies-v1')
        han_court = {'historical-han-ling', 'historical-han-shao', 'historical-han-xian'}
        self.assertEqual(set(biographies['people']), set(roster['people']) | han_court)
        for person_id, profile in biographies['people'].items():
            with self.subTest(person_id=person_id):
                kind = profile['kind']
                self.assertIn(kind, ('historical', 'literary', 'unverified'))
                self.assertTrue(profile['zh'].strip())
                self.assertTrue(profile['ja'].strip())
                if kind != 'unverified':
                    self.assertTrue(profile.get('sources'))
                for source in profile.get('sources', ()):
                    self.assertTrue(source['title'].strip())
                    self.assertTrue(source['url'].startswith('https://'))


@unittest.skipUnless((ROOT / 'tools/web-runtime/node_modules/pyodide/package.json').is_file(),
                     'Install the pinned browser runtime to test the release artifact')
class WebReleaseArtifact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(prefix='tk2-web-build-test-')
        cls.output = Path(cls.folder.name) / 'release'
        cls.before = {path: WEB.sha256(path.read_bytes())
                      for group in ('campaigns','supplements')
                      for path in (ROOT / 'game/data' / group).glob('*.json')}
        WEB.build(cls.output)
        cls.manifest = json.loads((cls.output / 'runtime/engine-manifest.json').read_text())

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_catalog_original_bytes_and_save_identity_remain_exact(self):
        rows = self.manifest['catalogs']
        self.assertEqual(len(rows), len(self.before) - 2)
        self.assertEqual(self.manifest['initial_scenario'], 'mainland184-02')
        for row in rows:
            original = ROOT / row['path'].removeprefix('/tk2/')
            raw = original.read_bytes()
            self.assertEqual(gzip.decompress((self.output / row['url']).read_bytes()), raw)
            self.assertEqual(WEB.sha256(raw), row['sha256'])
            self.assertEqual(len(raw), row['bytes'])
        self.assertEqual(self.before, {path: WEB.sha256(path.read_bytes()) for path in self.before})

    def test_opening_projection_matches_live_empty_session(self):
        from remake.browser_runtime import BrowserRuntime
        m = self.manifest
        paths = {r['id']: ROOT / r['path'].removeprefix('/tk2/') for r in m['catalogs']}
        previews = json.loads(gzip.decompress((self.output / m['previews']['url']).read_bytes()))
        runtime = BrowserRuntime(paths, previews, m['initial_scenario'])
        live = json.loads(runtime.dispatch_shared_bytes('/api/state', known='scenarios-v1||')['body'])
        row = m['opening_view']
        raw = gzip.decompress((self.output / row['url']).read_bytes())
        self.assertEqual((len(raw), WEB.sha256(raw)), (row['bytes'], row['sha256']))
        # The worker restores the same rows without a second download.
        rows = [dict(r['values'], **{k: previews['shared'][i]['value'] for k, i in r['refs'].items()})
                for r in previews['rows']]
        self.assertEqual(rows, live.pop('shared_scenarios'))
        self.assertEqual(json.loads(raw), live)

    def test_python_paths_and_previews(self):
        with zipfile.ZipFile(self.output / self.manifest['python_bundle']['url']) as bundle:
            names = set(bundle.namelist())
            self.assertIn('source/remake/session.py', names)
            self.assertIn('source/remake/browser_runtime.py', names)
            self.assertIn('source/remake/troop_types.py', names)
            self.assertIn('source/remake/officer_relations.py', names)
            self.assertIn('source/remake/runan_campaign.py', names)
            self.assertIn('source/remake/battle_deployment.py', names)
            self.assertIn('source/remake/battle_ai_deployment.py', names)
            self.assertIn('source/remake/battle_auto_deployment.py', names)
            self.assertIn('game/assets/map-presentation.json', names)
            for name in ('game/assets/battlefields/index.json',
                         'game/config/battlefield-city-bindings.json',
                         'game/config/references/original-battle-tactics-v1.json',
                         'game/config/references/original-battle-deployment-v1.json',
                         'game/config/references/original-battle-ai-deployment-v1.json',
                         'game/config/references/officer-troop-types-v1.json',
                         'game/config/references/officer-relations-v1.json'):
                self.assertIn(name,names,'The actual WASM rules need the original tactical data')
            route_geometry='game/config/route-geometry.json'
            self.assertEqual(bundle.read(route_geometry), (ROOT/route_geometry).read_bytes(),
                             'The browser route preview uses the same audited curves as Python')
            survey='game/config/battle-survey.json'
            self.assertEqual(bundle.read(survey), (ROOT/survey).read_bytes(),
                             'Native and browser battles must share the surveyed terrain')
            youzhou='game/config/campaigns/youzhou-openings.json'
            self.assertEqual(bundle.read(youzhou),(ROOT/youzhou).read_bytes())
            public_rules={'game/config/battlefield-city-bindings.json', survey, youzhou,
                          route_geometry,
                          'game/config/references/original-battle-tactics-v1.json',
                          'game/config/references/original-battle-deployment-v1.json',
                          'game/config/references/original-battle-ai-deployment-v1.json',
                          'game/config/references/officer-troop-types-v1.json',
                          'game/config/references/officer-relations-v1.json'}
            troop_policy='game/config/references/officer-troop-types-v1.json'
            deployment_policy='game/config/references/original-battle-deployment-v1.json'
            self.assertEqual(bundle.read(deployment_policy),(ROOT/deployment_policy).read_bytes(),
                             'WASM and Python must use the same audited deployment rectangles')
            ai_policy='game/config/references/original-battle-ai-deployment-v1.json'
            self.assertEqual(bundle.read(ai_policy),(ROOT/ai_policy).read_bytes(),
                             'WASM and Python must share the pinned native AI formation profiles')
            self.assertEqual(bundle.read(troop_policy),(ROOT/troop_policy).read_bytes(),
                             'WASM must receive the same reviewed troop-type policy as Python')
            relation_policy='game/config/references/officer-relations-v1.json'
            self.assertEqual(bundle.read(relation_policy),(ROOT/relation_policy).read_bytes(),
                             'WASM and Python must share the dated loyalty relationship policy')
            self.assertFalse(any(name.endswith(('.pyc', '.nes'))
                or '/config/' in name and name not in public_rules for name in names))
        from remake.preview_transport import unpack
        row = self.manifest['previews']
        self.assertEqual(row['encoding'], 'gzip')
        raw = gzip.decompress((self.output / row['url']).read_bytes())
        self.assertEqual(len(raw), row['bytes'])
        self.assertEqual(WEB.sha256(raw), row['sha256'])
        previews = unpack(json.loads(raw))
        self.assertEqual([row['id'] for row in previews], [row['id'] for row in self.manifest['catalogs']])
        self.assertTrue(all(row['initial_owners'] and row['faction_resources'] for row in previews))
        # Compare every field with the independent local/list route, not only
        # IDs or the same transport decoder run on both sides.
        from remake.session import CampaignSession
        index = json.loads((ROOT / 'game/data/campaigns/index.json').read_text())
        index['catalogs'].extend(json.loads((ROOT / 'game/data/supplements/index.json').read_text())['catalogs'])
        expected = CampaignSession([ROOT / 'game/data' / name
                                    for name in index['catalogs']], preview_historical_women=True)._scenario_previews()
        self.assertEqual(previews, expected)

    def test_publication_hashes_and_cloud_callback_boundaries(self):
        identity = json.loads((self.output / 'runtime/build.json').read_text())
        self.assertEqual(self.manifest['build_commit'], identity['commit'])
        for name, row in identity['files'].items():
            raw = (self.output / name).read_bytes()
            self.assertEqual(row, {'sha256': WEB.sha256(raw), 'bytes': len(raw)}, name)
        self.assertEqual(identity['content_sha256'], WEB.sha256(WEB.json_bytes(identity['files'])))
        cloud = json.loads((self.output / 'cloud-config.json').read_text())
        if cloud.get('enabled'):
            self.assertEqual(cloud['confirmationRedirectUrl'],
                             'https://kai987.github.io/Three-Kingdoms2-King-mainland/')
        else:
            self.assertNotIn('confirmationRedirectUrl', cloud)
        self.assertNotIn('localhost', json.dumps(cloud))
        self.assertNotIn('127.0.0.1', json.dumps(cloud))
        self.assertLessEqual(set(cloud), {'enabled', 'url', 'publishableKey', 'slots',
                                         'confirmationRedirectUrl'})
        self.assertFalse((self.output / 'config/cloud-save-public.json').exists())
        for name, expected in WEB.PYODIDE_HASHES.items():
            self.assertEqual(WEB.sha256((self.output / 'vendor/pyodide' / name).read_bytes()), expected)
        self.assertTrue((self.output / '.nojekyll').exists())

    def test_html_asset_versions_match_the_exact_release_files(self):
        tags = []

        class Entries(HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag in ('script', 'link'):
                    tags.append((tag, dict(attrs)))

        Entries().feed((self.output / 'index.html').read_text())
        for tag, attrs in tags:
            address = WEB.urlsplit(attrs['src' if tag == 'script' else 'href'])
            if address.scheme or address.netloc:
                continue
            self.assertFalse(address.path.startswith('/'))
            self.assertEqual(dict(WEB.parse_qsl(address.query))['v'],
                             WEB.sha256((self.output / address.path).read_bytes()))
            if address.path == 'browser-engine.js':
                self.assertEqual(attrs['data-worker-sha256'],
                                 WEB.sha256((self.output / 'browser-engine-worker.js').read_bytes()))

    def test_battlefield_art_module_and_bindings_work_under_a_pages_project_prefix(self):
        expected = {'assets/battlefields/index.json'} | {
            f'assets/battlefields/original-{index:02d}.png' for index in range(30)}
        actual = {path.relative_to(self.output).as_posix()
                  for path in (self.output / 'assets/battlefields').rglob('*') if path.is_file()}
        self.assertEqual(actual, expected)
        for name in expected | {'battlefields.js', 'config/battlefield-city-bindings.json'}:
            self.assertEqual((self.output / name).read_bytes(), (ROOT / 'game' / name).read_bytes())
        html = (self.output / 'index.html').read_text()
        self.assertIn('src="battlefields.js?v=', html)
        self.assertNotIn('src="/battlefields.js', html)
        # Execute the actual published loader and path shim. The fake transport
        # only serves files below the project prefix, just like a Pages project.
        script = r'''
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const output=process.argv[1],prefix='/Three-Kingdoms2-King-mainland/',requests=[];
const window={document:{currentScript:{src:'https://example.invalid'+prefix+'paths.js?v=release'}}};
const context=vm.createContext({window,URL,console,setTimeout,clearTimeout,AbortController});
vm.runInContext(fs.readFileSync(path.join(output,'paths.js'),'utf8'),context);
window.fetch=async(address,options)=>{
 assert.equal(options.credentials,'same-origin');assert.ok(address.startsWith(prefix),address);requests.push(address);
 const relative=address.slice(prefix.length);assert.ok(!relative.includes('..'));
 const file=path.join(output,relative);return{ok:fs.existsSync(file),text:async()=>fs.readFileSync(file,'utf8')};
};
vm.runInContext(fs.readFileSync(path.join(output,'battlefields.js'),'utf8'),context);
(async()=>{
 const client=window.GameBattlefields;assert.ok(await client.load());assert.equal(client.status,'ready');
 assert.deepEqual(requests.sort(),[prefix+'assets/battlefields/index.json',prefix+'config/battlefield-city-bindings.json'].sort());
 for(const [city,binding]of Object.entries(client.bindings.cities)){
  const selected=client.resolve(city);assert.equal(selected.field.id,binding.map_id);
  const target=window.GamePaths.asset(selected.field.path);assert.ok(target.startsWith(prefix));
  assert.ok(fs.readFileSync(path.join(output,target.slice(prefix.length))).length>0);
 }
 console.log('published battlefield assets resolve below the Pages project prefix');
})().catch(error=>{console.error(error);process.exitCode=1});
'''
        result = subprocess.run(['node', '-e', script, str(self.output)], cwd=ROOT,
                                text=True, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('published battlefield assets resolve below the Pages project prefix', result.stdout)


if __name__ == '__main__':
    unittest.main()
