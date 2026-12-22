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
        self.release.WORK = root / 'batch'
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

    def test_source_links_require_a_verified_complete_copy(self):
        manifest = self.release.SITE / 'intake.json'
        mirrors = [
            dict(cmu_node='86285', power_id='copy', all_pages_within_threshold=True,
                 matching_page_positions=2),
            dict(cmu_node='86285', power_id='approved-power', all_pages_within_threshold=True,
                 matching_page_positions=2),
            dict(cmu_node='86285', power_id='similar', all_pages_within_threshold=False,
                 matching_page_positions=2),
            dict(cmu_node='86285', power_id='partial', all_pages_within_threshold=True,
                 matching_page_positions=1),
        ]
        manifest.with_name('candidate-document-mirrors.json').write_text(json.dumps(mirrors), encoding='utf-8')
        items = [dict(node=node, collection='carnegie', pages=[{}] * pages) for node, pages in
                 [('86285', 2), ('copy', 2), ('similar', 2), ('partial', 1), ('approved-power', 2), ('86544', 1)]]
        items[0]['reuse'] = {'url': 'https://rightsstatements.org/vocab/InC/1.0/'}
        items[-2].update(digital_source='POWER Library', reuse={'url': 'https://rightsstatements.org/vocab/CNE/1.0/'})
        items[-1]['reuse'] = items[0]['reuse']

        with patch.object(self.release, 'source_manifest', return_value=manifest):
            self.assertEqual(self.release.source_links_only(items), {'86285', 'copy'})

    def test_loeb_correction_keeps_institutional_creator_and_rights(self):
        item = dict(node='86544', collection='carnegie', title='William Loeb, Jr. to Samuel H. Church',
                    source_archive_id='loeb-id', catalogue_url='https://digitalcollections.library.cmu.edu/node/86544',
                    filename_stem='Loeb-Church_19060804',
                    metadata={'Creator': ['Loeb, William, 1905-1981'], 'Rights': ['In Copyright']},
                    reuse={'url': 'https://rightsstatements.org/vocab/InC/1.0/'})

        _, citation = self.release.archive_entry(item, 'loeb', {})

        self.assertIn('1866–1937', citation['field_evidence'])
        self.assertIn('Theodore Roosevelt', citation['field_evidence'])
        self.assertEqual(citation['source_metadata'], item['metadata'])
        self.assertEqual(citation['rights'], 'In Copyright')

    def test_transcription_from_duplicate_keeps_the_retained_scan_and_source_evidence(self):
        donor = dict(collection='carnegie', catalogue_id='donor', node='copy', catalogue_url='https://example.test/copy',
                     pages=[dict(position=1, sha256='digest', bytes=12, drive_relative_path='Andrew Carnegie/copy.jpg')])
        text = dict(letter_id='donor', execution='complete', transcribed_at='2026-12-21T00:00:00Z',
                    transcription_review='approved', pages=[dict(image_id='original', text='The letter.')],
                    scans=[dict(image_id='original', order=1, sha256='digest', path='Andrew Carnegie/copy.jpg',
                                size=12, status='ready')], notes=[], translations=[],
                    metadata={'sender': {'evidence':[{'image_id':'original','quote':'The letter.'}]}},
                    catalogue_names={}, catalogue_date=None, summary='Saved summary')
        keeper = dict(letter_id='keeper', scans=[dict(image_id='retained')], execution='Scans available')
        summary = dict(text='Fuller summary', basis={'copy':self.release.summary_digest(text)})
        group = dict(reading={'node':'copy','digest':self.release.reading_digest(text)}, summary=summary)
        citation = {}

        row, transfer = self.release.duplicate_reading(group, keeper, citation, {'copy':donor}, {'donor':text}, set())

        self.assertEqual(row['letter_id'], 'keeper')
        self.assertEqual(row['scans'], keeper['scans'])
        self.assertEqual(row['pages'], [dict(image_id='retained', text='The letter.')])
        self.assertEqual(row['metadata']['sender']['evidence'][0]['image_id'], 'retained')
        self.assertEqual(row['summary'], 'Fuller summary')
        self.assertEqual(row['transcription_review'], 'unreviewed')
        self.assertEqual(transfer, ('donor', {'original':'retained'}))
        self.assertEqual(citation['transcription_source'], donor['catalogue_url'])
        self.assertEqual(text['pages'][0]['image_id'], 'original')

        text['summary'] = 'Updated saved summary'
        row, _ = self.release.duplicate_reading(group, keeper, citation, {'copy':donor}, {'donor':text}, set())
        self.assertEqual(row['summary'], 'Updated saved summary')
        with self.assertRaisesRegex(ValueError, 'transcription changed or is unavailable'):
            self.release.duplicate_reading(group, keeper, citation, {'copy':donor}, {'donor':text}, {'copy'})

    def test_duplicate_decisions_require_the_checked_complete_page_sequences(self):
        folder = self.release.WORK.parent / 'cmu-andrew-carnegie'
        folder.mkdir()
        decision = folder / 'public-duplicates.json'
        items = [dict(node=node, collection='carnegie', pages=[dict(sha256=digest, position=1)])
                 for node, digest in [('keep','aaa'),('copy','bbb')]]
        decision.write_text(json.dumps(dict(version=1, groups=[dict(keep='keep', pages={'keep':['aaa'],'copy':['bbb']})])),
                            encoding='utf-8')
        groups = self.release.duplicate_groups(self.release.WORK.parent, items)
        self.assertEqual(self.release.duplicate_targets(groups), {'copy':'keep'})
        items[1]['pages'].append(dict(sha256='ccc', position=2))
        with self.assertRaisesRegex(ValueError, 'Page receipts changed'):
            self.release.duplicate_groups(self.release.WORK.parent, items)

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
        for filename in ('calendar.js', 'calendar.css'):
            self.assertTrue((release.SUBPAGE_SOURCE / filename).is_file())
            self.assertLess(paths.index(f'{release.SUBPAGE}/{filename}'), paths.index(entry))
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
