"""Exercise both real layout builders against a temporary host without credentials or network."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import cmu_layout as layout
from scripts.cmu_publication import build
from test.test_cmu_release import ReleaseFixture

WEBSITE = Path(__file__).resolve().parents[2] / 'ericlaslo-website'


@unittest.skipUnless(WEBSITE.is_dir(), 'Requires the website checkout for the shared metadata transformer')
class PublicationOrderTests(ReleaseFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(sys, 'dont_write_bytecode', True))
        self.enterContext(patch.object(sys, 'path', [str(WEBSITE), *sys.path]))
        self.enterContext(patch.dict(sys.modules))
        import discovery_publish
        import reader_files
        self.metadata = discovery_publish.metadata
        self.release.WEBSITE = WEBSITE
        self.release.WORK.mkdir()
        self.publisher.write_changed = reader_files.write_changed
        self.publisher.transfer_batches.side_effect = self.transfer
        self.host = {}
        self.plan.update(archive_baseline_sha256=None)
        self.enterContext(patch.object(self.release, 'publisher_connection', return_value=('offline', {})))
        self.enterContext(patch('scripts.verify_cmu_release.fetch', self.fetch))
        self.http = self.enterContext(patch('requests.get'))
        self.http.return_value.content = b'correspondence/?collection=diplodocus correspondence/?collection=douglass'

    def fetch(self, path):
        name = path.lstrip('/') + ('index.html' if path.endswith('/') else '')
        return SimpleNamespace(content=self.host[name], headers={})

    def transfer(self, site, batches, dry_run, *args, **kwargs):
        self.assertFalse(dry_run)
        names = [name for _, files in batches for name in files]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(tuple(names[-3:]), layout.ENTRY_FILES)
        for asset in layout.READER_ASSETS:
            self.assertLess(names.index(asset), names.index(layout.ENTRY_FILES[0]))
        if self.manifest in names:
            for name in self.plan['assets']:
                if name not in layout.LAYOUT_FILES:
                    self.assertLess(names.index(name), names.index(self.manifest))
            self.assertLess(names.index(layout.DISCOVERY), names.index(self.manifest))
        for name in names:
            self.host[name] = (site / name).read_bytes()

    def correspondence(self, *, latest=False):
        self.release.UPLOAD_PLAN.write_text(json.dumps(self.plan), encoding='utf-8')
        args = SimpleNamespace(action='publish', latest=latest, verify=False)
        self.release.release(self.publisher, args)
        self.assertEqual(self.host[layout.DISCOVERY], (WEBSITE / 'dist' / layout.DISCOVERY).read_bytes())
        hashes = layout.verify_layout(self.release.SITE, self.fetch)
        self.assertEqual(hashes, {name: sha256(self.host[name]).hexdigest() for name in layout.LAYOUT_FILES})
        self.assertEqual(sha256(self.host[self.manifest]).hexdigest(), self.plan['files_sha256'][self.manifest])
        for name in layout.ENTRY_FILES:
            self.assertEqual(self.metadata(name, self.host[name]), self.host[name])

    def website(self):
        self.host[layout.DISCOVERY] = (WEBSITE / 'dist' / layout.DISCOVERY).read_bytes()
        for name in layout.ENTRY_FILES:
            self.host[name] = self.metadata(name, self.host[name])

    def test_correspondence_only_then_website_then_alternating_and_unchanged_repeats(self):
        self.correspondence()
        initial = self.host.copy()
        times = {n: (self.release.SITE / n).stat().st_mtime_ns for n in layout.LAYOUT_FILES}
        for publish in (self.website, self.correspondence, self.website, self.correspondence, self.correspondence):
            publish()
            self.assertEqual(self.host, initial)
        self.assertEqual(times, {n: (self.release.SITE / n).stat().st_mtime_ns for n in layout.LAYOUT_FILES})

    def test_website_first_then_recovery_from_a_plan_with_obsolete_html(self):
        for name in layout.ENTRY_FILES:
            old = ('<link rel="canonical" href="https://cmbirds.org/correspondence/">'
                   if name == 'correspondence/index.html' else '<meta name="robots" content="noindex, nofollow, noarchive">')
            raw = f'<head><title>Earlier reader</title>{old}</head><body>Old</body>'.encode()
            self.host[name] = raw
            path = self.release.SITE / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            self.plan['entries'].append(name)
            self.plan['files_sha256'][name] = sha256(raw).hexdigest()
        self.website()
        self.correspondence(latest=True)
        self.assertTrue(all(b'Earlier reader' not in self.host[n] for n in layout.ENTRY_FILES))

    def test_layout_only_replaces_stale_pages_without_touching_the_manifest(self):
        self.host[self.manifest] = b'published archive'
        baseline = dict(collections=self.plan['collections'], manifest_sha256=sha256(self.host[self.manifest]).hexdigest())
        self.release.ARCHIVE_BASELINE.write_text(json.dumps(baseline))
        self.release.release(self.publisher, SimpleNamespace(action='publish-layout'))
        self.assertEqual(set(self.host), {*layout.LAYOUT_FILES, self.manifest})
        self.assertEqual(self.host[self.manifest], b'published archive')
        self.assertIn(b'collection=carnegie', self.host[layout.READER_INDEX])
        saved = self.host.copy()
        self.website()
        self.assertEqual(saved, self.host)
        self.assertFalse(self.release.UPLOAD_PLAN.exists())
        self.http.assert_not_called()
        self.assertEqual(json.loads(self.release.ARCHIVE_BASELINE.read_bytes()), baseline)
        # A later -Verify may still have the older batch layout on disk.
        old_stage = self.release.SITE
        receipt = layout.verified_layout(self.release.WORK, self.host[self.manifest])
        self.assertIsNone(layout.verified_layout(self.release.WORK, b'different manifest'))
        self.assertEqual(layout.verify_layout(old_stage, self.fetch, alternate=receipt), receipt)
        with self.assertRaisesRegex(ValueError, 'Hosted reader differs'):
            layout.verify_layout(old_stage, self.fetch)
        self.host[layout.READER] += b'/* unapproved change */'
        with self.assertRaisesRegex(ValueError, 'Hosted reader differs'):
            layout.verify_layout(old_stage, self.fetch, alternate=receipt)

    def test_new_transcription_and_frozen_snapshot_use_the_same_layout(self):
        self.correspondence()
        previous = self.host.copy()
        source = dict(collection_key='douglass', url='https://example.test/123', title='A to B',
                      date='1901', genre='letters', series='', holding='', item_id='123')
        letter = dict(letter_id='ltr_' + '1'*32, archive_source=source, scans=[], summary='New public reading',
                      pages=[dict(text='The new transcription.', annotations=[])])
        _, files = build(self.release.SITE / 'correspondence', {'letters': [letter]}, [], [])
        self.plan.update(snapshot=True, assets=['correspondence/' + n for n in sorted(files)])
        self.plan['files_sha256'] = {n: sha256((self.release.SITE / n).read_bytes()).hexdigest()
                                     for n in [*self.plan['assets'], self.manifest]}
        self.release.WORKING_EXPORT.write_bytes(b'newer work outside the frozen snapshot')
        self.correspondence()
        self.assertNotEqual(self.host[self.manifest], previous[self.manifest])
        self.assertEqual(json.loads(self.host[self.manifest])['counts']['transcribed'], 1)
        self.assertTrue(all(self.host[n] == previous[n] for n in layout.LAYOUT_FILES))
        self.website()
        self.release.FROZEN_EXPORT.write_bytes(b'changed snapshot')
        with self.assertRaisesRegex(ValueError, 'export changed'):
            self.correspondence()

    def test_scan_only_checks_receipts_and_uses_the_current_reader(self):
        receipt = self.release.SITE / 'intake.json'
        receipt.write_bytes(b'approved inventory')
        self.plan.update(scan_only=['carnegie'], source_manifests={'carnegie': sha256(receipt.read_bytes()).hexdigest()})
        with patch.object(self.release, 'source_manifest', return_value=receipt):
            self.correspondence()
            self.assertIn(b'Scans available, transcription in progress', self.host[layout.READER_INDEX])
            receipt.write_bytes(b'new inventory')
            with self.assertRaisesRegex(ValueError, 'intake changed'):
                self.correspondence()

    def test_interrupted_snapshot_with_live_manifest_rebuilds_the_reader_only_from_current_sources(self):
        self.plan.update(snapshot=True, archive_baseline_sha256='earlier')
        self.release.WORKING_EXPORT.write_bytes(b'later readings')
        self.release.ARCHIVE_BASELINE.write_text(json.dumps({'manifest_sha256': 'earlier'}))
        self.host[self.manifest] = (self.release.SITE / self.manifest).read_bytes()
        (self.release.SITE / layout.PEOPLE).write_bytes(b'noindex')
        with (patch.object(self.release, 'read_snapshot', return_value=b'later readings'),
              patch.object(self.release, 'live_archive_digest', return_value=self.digest),
              patch.object(self.release, 'prepare') as prepare):
            self.correspondence(latest=True)
        prepare.assert_not_called()
        self.assertNotIn(b'noindex', self.host[layout.PEOPLE])

    def test_changed_data_and_layout_both_stop_before_transfer(self):
        manifest = self.release.SITE / self.manifest
        original = manifest.read_bytes()
        manifest.write_bytes(b'unapproved changes')
        with self.assertRaisesRegex(ValueError, 'staged release files changed'):
            self.correspondence()
        manifest.write_bytes(original)

        def change_after_staging(publisher):
            (self.release.SITE / layout.DISCOVERY).write_bytes(b'changed script')
            return 'offline', {}

        with patch.object(self.release, 'publisher_connection', side_effect=change_after_staging):
            with self.assertRaisesRegex(ValueError, 'staged reader layout changed'):
                self.correspondence()
        self.publisher.transfer_batches.assert_not_called()

    def test_changed_metadata_or_shared_script_cannot_pass_verification(self):
        self.correspondence()
        site = self.release.SITE
        hashes = layout.verify_layout(site, self.fetch)

        def blocked(path):
            response = self.fetch(path)
            response.headers['X-Robots-Tag'] = 'noindex'
            return response

        with self.assertRaisesRegex(ValueError, 'Indexing blocked'):
            layout.verify_layout(site, blocked)
        self.host[layout.DISCOVERY] = b'wrong script'
        with self.assertRaisesRegex(ValueError, 'discovery.js'):
            layout.verify_layout(site, self.fetch)
        (site / layout.DISCOVERY).write_bytes(b'changed after staging')
        with self.assertRaisesRegex(ValueError, 'staged reader layout changed'):
            layout.check_staged(site, hashes)
        name = 'correspondence/index.html'
        for extra in (b"<link rel='canonical' href='/'>", b'<meta name="robots" content="noarchive">',
                      b'<meta property="og:title" content="old title">'):
            with self.assertRaisesRegex(ValueError, 'metadata'):
                layout.check_entry(name, self.host[name].replace(b'</head>', extra + b'</head>'))

    def test_layout_only_will_not_save_receipt_if_staged_and_hosted_bytes_change_together(self):
        self.release.ARCHIVE_BASELINE.write_text(json.dumps(dict(
            collections=self.plan['collections'], manifest_sha256=self.digest)))

        def changed(site, *args, **kwargs):
            (site / layout.DISCOVERY).write_bytes(b'substituted during transfer')
            self.transfer(site, *args, **kwargs)

        self.publisher.transfer_batches.side_effect = changed
        with self.assertRaisesRegex(ValueError, 'approved for transfer'):
            self.release.release(self.publisher, SimpleNamespace(action='publish-layout'))
        self.assertFalse((self.release.WORK / layout.LAYOUT_RECEIPT).exists())
