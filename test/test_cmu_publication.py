from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.cmu_publication import browse_details, build, verify_staged_export
from scripts.cmu_reader import homepage_entry


class ArchivePublicationTests(unittest.TestCase):
    def test_snapshot_stays_valid_when_the_working_export_advances(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            working, frozen = root / 'viewer.json', root / 'snapshot.json'
            prepared = b'{"completed": 1}'
            frozen.write_bytes(prepared)
            working.write_bytes(b'{"completed": 2}')
            digest = sha256(prepared).hexdigest()
            snapshot = dict(snapshot=True, export_sha256=digest)

            verify_staged_export(snapshot, working, frozen)
            with self.assertRaisesRegex(ValueError, 'Prepare a fresh release'):
                verify_staged_export(dict(export_sha256=digest), working, frozen)
            frozen.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'Prepare a fresh release'):
                verify_staged_export(snapshot, working, frozen)

    def test_browse_names_follow_the_catalogued_roles(self):
        source = {'title': 'Correspondence, 1909 -- E. Douglass to W.J. Holland', 'genre': 'financial records'}
        self.assertEqual(browse_details({}, source), dict(display_title='E. Douglass → W.J. Holland',
                                                          sender='E. Douglass', recipient='W.J. Holland'))
        source = {'title': 'Maps -- Road to the quarry', 'genre': 'map'}
        self.assertEqual(browse_details({}, source), {'display_title': 'Road to the quarry'})

    def test_homepage_entry_is_idempotent_and_preserves_other_projects(self):
        original = '        <article aria-labelledby="letters-title">\nMuseum correspondence\n        </article>'
        updated = homepage_entry(original)
        self.assertIn('diplodocus-and-earl-douglass/?collection=diplodocus', updated)
        self.assertIn('diplodocus-and-earl-douglass/?collection=douglass', updated)
        self.assertTrue(updated.endswith(original))
        self.assertEqual(homepage_entry(updated), updated)

    def test_record_updates_leave_other_records_and_browse_lists_addressable(self):
        def record(number, text):
            source = dict(url=f'https://digitalcollections.library.cmu.edu/node/{number}', date='',
                          title=f'Record {number}', collection='Diplodocus', genre='correspondence',
                          series='', holding='', item_id=str(number))
            return dict(letter_id=f'record-{number}', archive_source=source, summary=source['title'],
                        scans=[{}], pages=[dict(text=text, annotations=[])])

        first = record(86601, 'Cañon shipment')
        first['metadata'] = {'language': {'value': 'Spanish and English / en', 'normalized': 'es'}}
        second = record(86602, 'Railroad receipt')
        with TemporaryDirectory() as directory:
            root = Path(directory)
            original, first_files = build(root, dict(letters=[first, second]), [], [])
            rows = json.loads((root / original['indexes']['diplodocus']).read_bytes())
            self.assertEqual(original['pages'], 2)
            self.assertEqual(rows[0]['languages'], ['Spanish', 'English'])
            self.assertEqual(rows[1]['languages'], [])
            self.assertNotIn('sp', original['terms'])
            self.assertEqual(json.loads((root / original['terms']['ca']).read_bytes()), {'canon': [86601]})
            self.assertEqual(len(first_files), 7)
            for name in first_files:
                self.assertEqual(sha256((root / name).read_bytes()).hexdigest(), Path(name).stem.split('-')[-1])

            first['pages'][0]['text'] = 'Cañon crate'
            updated, update_files = build(root, dict(letters=[first, second]), [], [])
            new_rows = json.loads((root / updated['indexes']['diplodocus']).read_bytes())
            self.assertNotEqual(new_rows[0]['file'], rows[0]['file'])
            self.assertEqual(new_rows[1]['file'], rows[1]['file'])
            self.assertEqual(updated['terms']['ra'], original['terms']['ra'])
            self.assertIn(original['terms']['ca'], update_files)
            self.assertNotIn('sh', updated['terms'])
            self.assertTrue((root / rows[0]['file']).is_file())
