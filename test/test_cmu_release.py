from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


class ArchiveReleaseTests(unittest.TestCase):
    def setUp(self):
        script = Path(__file__).resolve().parents[1] / 'scripts' / 'publish_cmu_release.py'
        spec = spec_from_file_location('cmu_release_test', script)
        self.release = module_from_spec(spec)
        # The publishing script's intake helpers belong to the private working collection.
        with patch.dict(sys.modules, {
            'batch': SimpleNamespace(**dict.fromkeys(('all_records', 'filename_stem', 'item_pages',
                                                       'public_basis'))),
            'collect': SimpleNamespace(json_write=None),
            'publish_pilot': SimpleNamespace(DRIVE=None,
                                             WEBSITE=None, attribution=None,
                                             read=lambda path: json.loads(path.read_bytes())),
        }), patch.object(sys, 'path', sys.path.copy()):
            spec.loader.exec_module(self.release)

        root = Path(self.enterContext(TemporaryDirectory()))
        self.release.SITE = root
        self.release.UPLOAD_PLAN = root / 'upload.json'
        self.release.ARCHIVE_BASELINE = root / 'verified.json'
        self.release.WORKING_EXPORT = root / 'viewer.json'
        self.release.FROZEN_EXPORT = root / 'snapshot.json'
        self.publisher = Mock(CATALOGUE='correspondence/letters/catalogue.json', DESTINATION='test')
        self.args = SimpleNamespace(action='dry-run', verify=False)
        self.manifest = self.release.MANIFEST
        (root / self.manifest).parent.mkdir(parents=True)
        (root / self.manifest).write_bytes(b'prepared archive manifest')
        export = b'prepared export'
        self.release.WORKING_EXPORT.write_bytes(export)
        self.release.FROZEN_EXPORT.write_bytes(export)
        self.digest = sha256((root / self.manifest).read_bytes()).hexdigest()
        self.plan = dict(assets=[], entries=[], manifest=[self.manifest], catalogue=[],
                         collections=['diplodocus', 'douglass', 'carnegie'],
                         files_sha256={self.manifest: self.digest},
                         export_sha256=sha256(export).hexdigest())

    def test_current_layout_replaces_the_saved_layout_in_a_regular_release(self):
        self.check_current_layout(snapshot=False)

    def test_obsolete_website_publisher_is_rejected_before_transfer(self):
        self.publisher.CATALOGUE = 'letter-reader/catalogue.json'
        with self.assertRaisesRegex(ValueError, 'Update the website publisher'):
            self.release.release(self.publisher, self.args)
        self.publisher.transfer_batches.assert_not_called()

    def test_snapshot_publishes_current_layout_with_its_frozen_data(self):
        self.check_current_layout(snapshot=True)

    def check_current_layout(self, snapshot):
        release = self.release
        entry = release.ENTRY_FILES[0]
        asset = f'{release.SUBPAGE}/catalogue.js'
        old = b'old layout'
        (release.SITE / entry).write_bytes(old)
        (release.SITE / asset).write_bytes(old)
        self.plan['snapshot'] = snapshot
        if snapshot:
            release.WORKING_EXPORT.write_bytes(b'working export has advanced')
        else:
            self.plan['entries'] = [entry]
            self.plan['assets'] = [asset]
            self.plan['files_sha256'].update({name: sha256(old).hexdigest() for name in (entry, asset)})
        release.UPLOAD_PLAN.write_text(json.dumps(self.plan), encoding='utf-8')
        approved_manifest = (release.SITE / self.manifest).read_bytes()

        def stage(reader, site, collections, in_progress):
            self.assertEqual(collections, self.plan['collections'])
            for name in release.LAYOUT_FILES:
                (site / name).parent.mkdir(parents=True, exist_ok=True)
                (site / name).write_bytes(b'current layout')

        with (
            patch.object(release, 'stage_layout', side_effect=stage),
            patch.object(release, 'publisher_connection', return_value=('mock', {})),
        ):
            release.release(self.publisher, self.args)

        _, batches, dry_run, *_ = self.publisher.transfer_batches.call_args.args
        paths = [path for _, batch in batches for path in batch]
        self.assertTrue(dry_run)
        self.assertCountEqual(paths, [*release.LAYOUT_FILES, self.manifest])
        self.assertLess(paths.index(asset), paths.index(entry))
        self.assertEqual((release.SITE / entry).read_bytes(), b'current layout')
        self.assertEqual((release.SITE / asset).read_bytes(), b'current layout')
        self.assertEqual((release.SITE / self.manifest).read_bytes(), approved_manifest)

    def test_already_verified_scan_release_requires_fresh_preparation(self):
        release = self.release
        self.plan.update(scan_only=['carnegie'], source_manifests={})
        release.UPLOAD_PLAN.write_text(json.dumps(self.plan), encoding='utf-8')
        release.ARCHIVE_BASELINE.write_text(json.dumps({'manifest_sha256': self.digest}), encoding='utf-8')

        with patch.object(release, 'stage_layout') as stage:
            with self.assertRaisesRegex(ValueError, 'already verified.*-Publish'):
                release.release(self.publisher, self.args)
            stage.assert_not_called()
        self.publisher.transfer_batches.assert_not_called()

    def test_latest_publish_replaces_an_already_verified_plan(self):
        release = self.release
        self.plan.update(scan_only=['carnegie'])
        release.UPLOAD_PLAN.write_text(json.dumps(self.plan), encoding='utf-8')
        release.ARCHIVE_BASELINE.write_text(json.dumps({'manifest_sha256': self.digest}), encoding='utf-8')

        with patch.object(release, 'prepare', side_effect=self.prepare_latest) as prepare:
            self.assertEqual(release.publication_plan(self.publisher, latest=True), {'snapshot': True})
        prepare.assert_called_once_with(self.publisher, require_all_pages=True, snapshot=True)

    def test_latest_publish_refreshes_an_older_snapshot_or_finishes_an_interrupted_upload(self):
        release = self.release
        self.plan['snapshot'] = True
        release.UPLOAD_PLAN.write_text(json.dumps(self.plan), encoding='utf-8')
        release.ARCHIVE_BASELINE.write_text(json.dumps({'manifest_sha256': 'previous'}), encoding='utf-8')

        with (
            patch.object(release, 'prepare', side_effect=self.prepare_latest) as prepare,
            patch.object(release, 'read_snapshot', return_value=b'newer saved export'),
            patch.object(release, 'live_archive_digest', return_value=self.digest) as live_digest,
        ):
            self.assertEqual(release.publication_plan(self.publisher, latest=True), self.plan)
            prepare.assert_not_called()
            live_digest.return_value = 'previous'
            self.assertEqual(release.publication_plan(self.publisher, latest=True), {'snapshot': True})
            prepare.assert_called_once_with(self.publisher, require_all_pages=True, snapshot=True)

    def test_latest_publish_keeps_an_explicitly_prepared_scan_release(self):
        self.plan.update(scan_only=['carnegie'])
        self.release.UPLOAD_PLAN.write_text(json.dumps(self.plan), encoding='utf-8')
        with patch.object(self.release, 'prepare') as prepare:
            self.assertEqual(self.release.publication_plan(self.publisher, latest=True), self.plan)
            prepare.assert_not_called()

    def prepare_latest(self, publisher, **options):
        self.release.UPLOAD_PLAN.write_text(json.dumps({'snapshot': options['snapshot']}), encoding='utf-8')
