from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.cmu_publication import build


class ArchivePublicationTests(unittest.TestCase):
    def test_record_updates_leave_other_records_and_browse_lists_addressable(self):
        def record(number, text):
            source = dict(url=f'https://digitalcollections.library.cmu.edu/node/{number}', date='',
                          title=f'Record {number}', collection='Diplodocus', genre='correspondence',
                          series='', holding='', item_id=str(number))
            return dict(letter_id=f'record-{number}', archive_source=source, summary=source['title'],
                        scans=[{}], pages=[dict(text=text, annotations=[])])

        first = record(86601, 'Cañon shipment')
        second = record(86602, 'Railroad receipt')
        with TemporaryDirectory() as directory:
            root = Path(directory)
            original, first_files = build(root, dict(letters=[first, second]), [], [])
            rows = json.loads((root / original['indexes']['diplodocus']).read_bytes())
            self.assertEqual(original['pages'], 2)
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
