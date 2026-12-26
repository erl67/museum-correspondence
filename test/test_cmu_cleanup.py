from contextlib import nullcontext, redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from scripts.cmu_cleanup import AUTO_SECONDS, CHECKPOINT, RETENTION, maintain, remove_retired, retirement_plan
from scripts.cmu_data import asset, inventory, json_bytes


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


class CleanupProgressTests(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(TemporaryDirectory()))
        self.archive = self.work / 'correspondence'
        self.ledger = self.work / 'source' / 'retired-archive-data.json'
        self.ledger.parent.mkdir()
        directory = dict(browse=[], route={}, match={}, terms={}, filters=asset(self.archive, 'filters', {}))
        manifest = dict(records=0, directory=asset(self.archive, 'directory', directory),
                        choices=asset(self.archive, 'choices', {}), first={})
        payload = json_bytes(manifest)
        (self.archive / 'manifest.json').write_bytes(payload)
        self.verified = dict(manifest_sha256=sha256(payload).hexdigest(), files=list(inventory(manifest, directory, [])))
        self.root = '/birds/correspondence'
        self.remote = {self.root + '/manifest.json': payload}
        self.sftp = Mock()
        self.sftp.lstat.side_effect = self.attributes
        self.sftp.normalize.side_effect = lambda p: p
        self.sftp.open.side_effect = lambda p, mode: BytesIO(self.remote[p])
        self.sftp.remove.side_effect = self.remote.pop
        client = Mock()
        client.open_sftp.return_value = nullcontext(self.sftp)
        self.host = Mock()
        self.host.connect.return_value = nullcontext(client)
        self.host.checked_root.return_value = '/birds'
        self.enterContext(patch.dict(sys.modules, birds_backup_sftp=self.host))
        self.output = self.enterContext(redirect_stdout(StringIO()))

    def attributes(self, path):
        if path == self.root:
            return SimpleNamespace(st_mode=stat.S_IFDIR)
        if path not in self.remote:
            raise FileNotFoundError(path)
        return SimpleNamespace(st_mode=stat.S_IFREG, st_size=len(self.remote[path]), st_mtime=1)

    def queue(self, count):
        names = sorted(asset(self.archive, 'pack', {'old': i}) for i in range(count))
        for name in names:
            self.remote[self.root + '/' + name] = (self.archive / name).read_bytes()
        self.ledger.write_bytes(json_bytes(dict.fromkeys(names, time.time() - RETENTION - 1)))
        return names

    def cleanup(self, *, automatic=False, **changes):
        maintain(self.work, self.archive, {}, dict(self.verified, **changes), publish=True, automatic=automatic)

    def test_verification_alone_records_new_files_and_counts_the_backlog(self):
        due, = self.queue(1)
        recent = asset(self.archive, 'pack', {'recent': True})
        previous = dict(files=[*self.verified['files'], recent])
        count = maintain(self.work, self.archive, previous, self.verified, publish=False)
        self.assertEqual(count, 1)
        self.assertEqual(set(json.loads(self.ledger.read_bytes())), {due, recent})
        self.assertTrue((self.archive / due).exists())
        self.host.connect.assert_not_called()

    def test_automatic_pass_checkpoints_a_partial_batch_and_manual_cleanup_resumes(self):
        first, missing, last = self.queue(3)
        del self.remote[self.root + '/' + missing]
        with patch('scripts.cmu_cleanup.time.monotonic', side_effect=lambda: AUTO_SECONDS * self.sftp.remove.call_count):
            self.cleanup(automatic=True)
        self.assertEqual(set(json.loads(self.ledger.read_bytes())), {missing, last})
        self.assertFalse((self.archive / first).exists())
        self.assertTrue((self.archive / last).exists())
        self.assertIn('2 remaining', self.output.getvalue())

        self.cleanup()
        self.assertEqual(json.loads(self.ledger.read_bytes()), {})
        self.assertFalse((self.archive / missing).exists())
        self.assertEqual([call.args[0] for call in self.sftp.remove.call_args_list],
                         [self.root + '/' + key for key in (first, last)])
        self.assertIn('Archive cleanup complete', self.output.getvalue())

    def test_manifest_change_between_batches_preserves_completed_progress(self):
        names = self.queue(CHECKPOINT + 1)

        def remove(path):
            self.remote.pop(path)
            if self.sftp.remove.call_count == CHECKPOINT:
                self.remote[self.root + '/manifest.json'] = b'newer release'

        self.sftp.remove.side_effect = remove
        with self.assertRaisesRegex(ValueError, 'manifest changed'):
            self.cleanup()
        self.assertEqual(list(json.loads(self.ledger.read_bytes())), names[-1:])
        self.assertIn(self.root + '/' + names[-1], self.remote)
        self.assertTrue((self.archive / names[-1]).exists())
        self.assertIn(f'{CHECKPOINT} of {len(names)}', self.output.getvalue())

    def test_cleanup_requires_the_verified_inventory_and_skips_reused_and_recent_files(self):
        recent = asset(self.archive, 'pack', {'recent': True})
        active = self.verified['files'][0]
        pending = {recent: time.time(), active: 0}
        self.ledger.write_bytes(json_bytes(pending))
        with self.assertRaisesRegex(ValueError, 'Staged manifest'):
            self.cleanup(manifest_sha256='old')
        with self.assertRaisesRegex(ValueError, 'Incomplete verified'):
            self.cleanup(files=[])
        self.assertEqual(json.loads(self.ledger.read_bytes()), pending)
        self.cleanup()
        self.host.connect.assert_not_called()
        self.assertTrue((self.archive / active).exists())
        self.assertEqual(json.loads(self.ledger.read_bytes()), {recent: pending[recent]})

    def test_changed_local_copy_stays_in_the_queue(self):
        name, = self.queue(1)
        (self.archive / name).write_bytes(b'edited locally')
        with self.assertRaisesRegex(ValueError, 'Changed local archive'):
            self.cleanup()
        self.assertEqual((self.archive / name).read_bytes(), b'edited locally')
        self.assertIn(name, json.loads(self.ledger.read_bytes()))
