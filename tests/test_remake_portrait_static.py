"""Portrait routes expose only approved identity-bound images and UI assets."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('tk2_game_serve', ROOT / 'game/serve.py')
serve = importlib.util.module_from_spec(spec)
spec.loader.exec_module(serve)
thumb_spec = importlib.util.spec_from_file_location('tk2_portrait_thumbs', ROOT / 'game/build_portrait_thumbnails.py')
thumbs = importlib.util.module_from_spec(thumb_spec)
thumb_spec.loader.exec_module(thumbs)


class PortraitStaticTests(unittest.TestCase):
    def prepare(self, directory, people):
        here = Path(directory) / 'game'
        base = here / 'assets/portraits'
        for folder in ('original', 'generated', 'enhanced', 'refined', 'white', 'evidence', 'thumb'):
            (base / folder).mkdir(parents=True)
        (base / 'index.json').write_text(json.dumps(dict(schema='tk2-portraits-v1', people=people)))
        return here, base

    def test_compact_portrait_is_exactly_bound_to_an_indexed_white_portrait(self):
        native, enhanced, white = ('/assets/portraits/original/000.png',
                                  '/assets/portraits/enhanced/person-1.png',
                                  '/assets/portraits/white/person-1.png')
        row = dict(path=native, white=dict(path=white, width=512, height=640),
                   enhanced=dict(path=enhanced, width=128, height=160))
        url = '/assets/portraits/thumb/person-1.webp'
        with tempfile.TemporaryDirectory() as directory:
            here, base = self.prepare(directory, {'person-1': row})
            (base / 'thumb/person-2.webp').write_bytes(b'unlisted')
            self.assertNotIn(url, serve.portrait_static_assets(here))
            target = base / 'thumb/person-1.webp'
            target.symlink_to(base / 'thumb/person-2.webp')
            self.assertNotIn(url, serve.portrait_static_assets(here))
            target.unlink()
            target.write_bytes(b'thumbnail fixture')
            assets = serve.portrait_static_assets(here)
            self.assertEqual(assets[url], (url.lstrip('/'), 'image/webp'))
            self.assertNotIn('/assets/portraits/thumb/person-2.webp', assets)
            self.assertEqual(serve.static_file_bytes(here, assets[url][0]), b'thumbnail fixture')
            row['white']['path'] = '/assets/portraits/white/person-2.png'
            (base / 'index.json').write_text(json.dumps(dict(schema='tk2-portraits-v1', people={'person-1': row})))
            self.assertNotIn(url, serve.portrait_static_assets(here))

    def test_archived_approved_thumbnails(self):
        # Archival verification belongs to CI, never the playable package.
        thumbs.build(ROOT/'game', check=True)

    def test_thumbnail_release_check_requires_the_approved_source_and_exact_webp(self):
        person_id = 'historical-beigong-boyu'
        portrait_dir = ROOT / 'game/assets/portraits'
        source = (portrait_dir / f'white/{person_id}.png').read_bytes()
        thumbnail = (portrait_dir / f'thumb/{person_id}.webp').read_bytes()
        self.assertTrue(thumbs.valid_thumbnail(thumbnail))
        self.assertLess(len(thumbnail), len(source) // 3)
        index = json.loads((portrait_dir / 'index.json').read_bytes())
        with tempfile.TemporaryDirectory() as directory:
            here, base = self.prepare(directory, {person_id: index['people'][person_id]})
            (base / f'white/{person_id}.png').write_bytes(source)
            path = base / f'thumb/{person_id}.webp'
            path.write_bytes(thumbnail)
            manifest = json.loads((ROOT / 'game' / thumbs.MANIFEST).read_bytes())
            manifest['people'] = {person_id: manifest['people'][person_id]}
            (here / 'config').mkdir()
            (here / thumbs.MANIFEST).write_text(json.dumps(manifest))
            self.assertEqual(thumbs.build(here, check=True),
                             dict(portraits=1, source_bytes=len(source), thumbnail_bytes=len(thumbnail)))
            (base / f'white/{person_id}.png').write_bytes(source + b'changed')
            with self.assertRaisesRegex(ValueError, 'manifest or inventory is stale'):
                thumbs.build(here, check=True)
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                thumbs.build(here, check=True)

    def test_only_exact_manifest_pngs_join_allowlist(self):
        with tempfile.TemporaryDirectory() as directory:
            people = dict(a={'path':'/assets/portraits/original/000.png'},
                          b={'path':'/assets/portraits/generated/person-1001.png'},
                          evidence={'path':'/assets/portraits/evidence/names.png'},
                          traversal={'path':'/assets/portraits/original/../../source.nes'},
                          remote={'path':'https://example.com/image.png'},
                          encoded={'path':'/assets/portraits/original/%2e%2e.png'},
                          folder={'path':'/assets/portraits/original/'},
                          query={'path':'/assets/portraits/original/000.png?x=1'})
            here, base = self.prepare(directory, people)
            assets = serve.portrait_static_assets(here)
            self.assertEqual(set(assets), {'/portraits.js','/portraits.css','/assets/portraits/index.json',
                '/assets/portraits/original/000.png','/assets/portraits/generated/person-1001.png'})
            self.assertEqual(assets['/assets/portraits/original/000.png'],('assets/portraits/original/000.png','image/png'))
            with self.assertRaises(FileNotFoundError):serve.static_file_bytes(here,'assets/portraits/original/000.png')
            (base/'original/000.png').write_bytes(b'controlled PNG fixture')
            self.assertEqual(serve.static_file_bytes(here,'assets/portraits/original/000.png'),b'controlled PNG fixture')

    def test_only_matching_enhanced_identity_is_added_and_original_is_retained(self):
        with tempfile.TemporaryDirectory() as directory:
            people = {'person-1': {'path': '/assets/portraits/original/000.png',
                                  'enhanced': {'path': '/assets/portraits/enhanced/person-1.png',
                                               'width': 128, 'height': 160}}}
            here, base = self.prepare(directory, people)
            (base/'enhanced/person-1.png').write_bytes(b'controlled enhanced PNG fixture')
            (base/'enhanced/unindexed.png').write_bytes(b'not public')
            assets = serve.portrait_static_assets(here)
            self.assertIn('/assets/portraits/original/000.png', assets)
            self.assertEqual(assets['/assets/portraits/enhanced/person-1.png'],
                             ('assets/portraits/enhanced/person-1.png', 'image/png'))
            self.assertNotIn('/assets/portraits/enhanced/unindexed.png', assets)
            self.assertEqual(serve.static_file_bytes(here, assets['/assets/portraits/enhanced/person-1.png'][0]),
                             b'controlled enhanced PNG fixture')

    def test_malformed_enhanced_metadata_keeps_only_original_route(self):
        malformed = [None, [], 'enhanced/person-1.png', {},
                     {'path': '/assets/portraits/enhanced/person-1.png'},
                     {'path': '/assets/portraits/enhanced/person-1.png', 'width': 32, 'height': 40},
                     {'path': '/assets/portraits/enhanced/person-1.png', 'width': '128', 'height': 160},
                     {'path': '/assets/portraits/enhanced/person-1.png', 'width': 128, 'height': 159}]
        for metadata in malformed:
            with self.subTest(metadata=metadata), tempfile.TemporaryDirectory() as directory:
                here, _ = self.prepare(directory, {'person-1': {'path': '/assets/portraits/original/000.png',
                                                                'enhanced': metadata}})
                assets = serve.portrait_static_assets(here)
                self.assertIn('/assets/portraits/original/000.png', assets)
                self.assertFalse(any(path.startswith('/assets/portraits/enhanced/') for path in assets))

    def test_refined_routes_require_the_same_person_and_keep_existing_fallbacks(self):
        base_path = '/assets/portraits/original/000.png'
        enhanced_path = '/assets/portraits/enhanced/person-1.png'
        refined_path = '/assets/portraits/refined/person-1.png'
        with tempfile.TemporaryDirectory() as directory:
            row = dict(path=base_path, enhanced=dict(path=enhanced_path, width=128, height=160),
                       refined=dict(path=refined_path, width=512, height=640))
            here, base = self.prepare(directory, {'person-1': row})
            (base / 'refined/person-1.png').write_bytes(b'refined PNG fixture')
            self.assertTrue({base_path, enhanced_path, refined_path} <= serve.portrait_static_assets(here).keys())
            row['refined']['path'] = '/assets/portraits/refined/person-2.png'
            (base / 'index.json').write_text(json.dumps(dict(schema='tk2-portraits-v1', people={'person-1': row})))
            assets = serve.portrait_static_assets(here)
            self.assertTrue({base_path, enhanced_path} <= assets.keys())
            self.assertFalse(any(path.startswith('/assets/portraits/refined/') for path in assets))

    def test_white_routes_work_without_an_older_refined_variant(self):
        with tempfile.TemporaryDirectory() as directory:
            native = '/assets/portraits/generated/person-1.png'
            enhanced = '/assets/portraits/enhanced/person-1.png'
            white = '/assets/portraits/white/person-1.png'
            row = dict(path=native, enhanced=dict(path=enhanced, width=128, height=160),
                       white=dict(path=white, width=512, height=640))
            here, base = self.prepare(directory, {'person-1': row})
            for folder in ('generated', 'enhanced', 'white'):
                (base / folder / 'person-1.png').write_bytes(b'portrait PNG fixture')
            self.assertTrue({native, enhanced, white} <= serve.portrait_static_assets(here).keys())
            row['white']['path'] = '/assets/portraits/white/person-2.png'
            (base / 'index.json').write_text(json.dumps(dict(schema='tk2-portraits-v1', people={'person-1': row})))
            assets = serve.portrait_static_assets(here)
            self.assertTrue({native, enhanced} <= assets.keys())
            self.assertFalse(any(path.startswith('/assets/portraits/white/') for path in assets))

    def test_enhanced_paths_cannot_cross_people_or_escape_exact_png_route(self):
        paths = ['/assets/portraits/enhanced/person-2.png',
                 '/assets/portraits/enhanced/../original/000.png',
                 '/assets/portraits/enhanced/%2e%2e.png',
                 '/assets/portraits/enhanced/person-1.png?x=1',
                 '/assets/portraits/enhanced/person-1.svg',
                 '/assets/portraits/enhanced/person-1/',
                 'https://example.com/person-1.png',
                 '/assets/portraits/original/person-1.png']
        for path in paths:
            with self.subTest(path=path), tempfile.TemporaryDirectory() as directory:
                people = {'person-1': {'path': '/assets/portraits/original/000.png',
                                       'enhanced': {'path': path, 'width': 128, 'height': 160}}}
                here, _ = self.prepare(directory, people)
                assets = serve.portrait_static_assets(here)
                self.assertEqual(set(assets), {'/portraits.js', '/portraits.css', '/assets/portraits/index.json',
                                              '/assets/portraits/original/000.png'})
        with tempfile.TemporaryDirectory() as directory:
            people = {'../private': {'path': '/assets/portraits/original/000.png',
                                     'enhanced': {'path': '/assets/portraits/enhanced/../private.png',
                                                  'width': 128, 'height': 160}}}
            here, _ = self.prepare(directory, people)
            self.assertFalse(any(path.startswith('/assets/portraits/enhanced/')
                                 for path in serve.portrait_static_assets(here)))

    def test_enhanced_file_and_directory_symlinks_are_rejected_even_after_registration(self):
        with tempfile.TemporaryDirectory() as directory:
            people = {'person-1': {'path': '/assets/portraits/original/000.png',
                                  'enhanced': {'path': '/assets/portraits/enhanced/person-1.png',
                                               'width': 128, 'height': 160}}}
            here, base = self.prepare(directory, people)
            inputs = Path(directory)/'private.png';inputs.write_bytes(b'not served')
            enhanced = base/'enhanced/person-1.png'
            enhanced.write_bytes(b'published PNG fixture')
            route = '/assets/portraits/enhanced/person-1.png'
            self.assertIn(route, serve.portrait_static_assets(here))
            enhanced.unlink();enhanced.symlink_to(inputs)
            self.assertNotIn(route, serve.portrait_static_assets(here))
            with self.assertRaises(FileNotFoundError):
                serve.static_file_bytes(here, 'assets/portraits/enhanced/person-1.png')
            enhanced.unlink();(base/'enhanced').rmdir()
            private_folder = Path(directory)/'private-portraits';private_folder.mkdir()
            (private_folder/'person-1.png').write_bytes(b'not served either')
            (base/'enhanced').symlink_to(private_folder, target_is_directory=True)
            self.assertNotIn(route, serve.portrait_static_assets(here))
            with self.assertRaises(FileNotFoundError):
                serve.static_file_bytes(here, 'assets/portraits/enhanced/person-1.png')

    def test_missing_bad_index_and_symlinks_never_expose_build_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            here, base = self.prepare(directory, {'a':{'path':'/assets/portraits/original/000.png'}})
            inputs = Path(directory) / 'private.nes';inputs.write_bytes(b'not served')
            (base/'original/000.png').symlink_to(inputs)
            self.assertNotIn('/assets/portraits/original/000.png',serve.portrait_static_assets(here))
            with self.assertRaises(FileNotFoundError):serve.static_file_bytes(here,'assets/portraits/original/000.png')
            with self.assertRaises(FileNotFoundError):serve.static_file_bytes(here,'../private.nes')
            index = base/'index.json';index.write_text('invalid JSON')
            self.assertEqual(len(serve.portrait_static_assets(here)),3)
            for value in (None, [], {'schema':'tk2-portraits-v1','people':[]}):
                index.write_text(json.dumps(value))
                self.assertEqual(len(serve.portrait_static_assets(here)),3)
            index.unlink();self.assertEqual(len(serve.portrait_static_assets(here)),3)
            index.symlink_to(inputs)
            self.assertEqual(len(serve.portrait_static_assets(here)),3)
            with self.assertRaises(FileNotFoundError):serve.static_file_bytes(here,'assets/portraits/index.json')


if __name__ == '__main__':unittest.main()
