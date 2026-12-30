"""Run from the repository root with python3 -B tools/gis/test_physical.py."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

import catalog
from physical import records, restore, seal, verify


class BaselineTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.vault = base / 'archive/v1.zip'
        self.root = base / 'cache'
        self.root.mkdir()
        self.ref = self.root / 'source'
        self.ref.write_bytes(b'original')
        self.data = b'test inventory'
        self.rows = {'layer': (hashlib.sha256(b'original').hexdigest(),
                               ['source', 'other'], 'unused')}
        self.args = (self.vault, self.root, self.data, self.rows)

    def test_original_receipts_and_no_game_assets(self):
        data, rows = records()
        self.assertEqual(data, catalog.inventory())
        self.assertEqual(len(rows), 2897)
        self.assertEqual(sum(len(paths) for _, paths, _ in rows.values()), 2900)
        for _, paths, url in rows.values():
            self.assertTrue(all(p.startswith('build/') and p.endswith(('.zip','.png','.tif')) for p in paths))
            self.assertTrue(url.startswith('https://'))
        with self.assertRaises(ValueError):
            catalog.check_pin(data + b'new game water')

    def test_no_partial_import(self):
        self.ref.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            seal(*self.args)
        self.assertFalse(self.vault.exists())
        self.ref.unlink()
        with self.assertRaises(FileNotFoundError):
            seal(*self.args)
        self.assertFalse(self.vault.exists())

    def test_independent_cache_and_safe_restore(self):
        seal(*self.args)
        initial = self.vault.stat()
        self.assertFalse(initial.st_mode & 0o222)
        self.ref.write_bytes(b'changed')
        (self.root / 'water.tif').write_bytes(b'fictional estuary')
        seal(*self.args)
        self.assertEqual(initial.st_mtime_ns, self.vault.stat().st_mtime_ns)
        with self.assertRaises(ValueError):
            restore(*self.args)
        self.assertEqual(self.ref.read_bytes(), b'changed')
        self.assertFalse((self.root / 'other').exists())
        self.ref.unlink()
        restore(*self.args)
        self.ref.write_bytes(b'redrawn')
        self.assertEqual((self.root / 'other').read_bytes(), b'original')
        verify(self.vault, self.data, self.rows)

    def test_read_only_and_exact_membership(self):
        seal(*self.args)
        self.vault.chmod(0o644)
        with self.assertRaises(ValueError):
            seal(*self.args)
        with zipfile.ZipFile(self.vault, 'a') as z:
            z.writestr('game/roads', b'test')
        self.vault.chmod(0o444)
        with self.assertRaises(ValueError):
            verify(self.vault, self.data, self.rows)

    def test_linked_target_rejected(self):
        seal(*self.args)
        self.ref.unlink()
        self.ref.symlink_to(self.vault)
        with self.assertRaises(ValueError):
            restore(*self.args)
        verify(self.vault, self.data, self.rows)


if __name__ == '__main__':
    unittest.main(verbosity=2)
