from hashlib import sha256
from io import BytesIO
import stat
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from scripts.cmu_cleanup import RETENTION, remove_retired, retirement_plan


class RetiredArchiveTests(unittest.TestCase):
    def setUp(self):
        self.data = b'{"payload":true}\n'
        digest = sha256(self.data).hexdigest()
        self.name = f'data/{digest[:2]}/pack-{digest}.json'
        self.root = '/birds/correspondence'
        self.manifest = b'verified'
        self.sftp = Mock()
        self.sftp.lstat.return_value = SimpleNamespace(st_mode=stat.S_IFREG, st_size=len(self.data), st_mtime=1)
        self.sftp.normalize.side_effect = lambda p: p
        self.sftp.open.side_effect = lambda p, mode: BytesIO(self.manifest if p.endswith('manifest.json') else self.data)

    def test_wait_a_week_and_keep_reactivated_files(self):
        waiting, due = retirement_plan([self.name], set(), {}, 10)
        self.assertEqual(due, [])
        self.assertEqual(retirement_plan([], set(), waiting, 10 + RETENTION), (waiting, [self.name]))
        self.assertEqual(retirement_plan([], {self.name}, waiting, 10 + RETENTION), ({}, []))
        for path in ('../scans/example.jpg', 'manifest.json', 'letters/catalogue.json', self.name.replace('/pack-', '/other-')):
            with self.assertRaises(ValueError):
                retirement_plan([path], set(), {}, 0)

    def test_remove_only_verified_content(self):
        remove_retired(self.sftp, self.root, [self.name], self.manifest)
        self.sftp.remove.assert_called_once_with(self.root + '/' + self.name)

    def test_cleanup_stops_if_manifest_or_file_changes(self):
        with self.assertRaisesRegex(ValueError, 'manifest changed'):
            remove_retired(self.sftp, self.root, [self.name], b'stale')
        self.data = b'replacement'
        with self.assertRaisesRegex(ValueError, 'Changed archive'):
            remove_retired(self.sftp, self.root, [self.name], self.manifest)
        self.sftp.remove.assert_not_called()
