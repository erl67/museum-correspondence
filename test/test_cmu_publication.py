from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.cmu_publication import browse_details, build, recorded_languages, verify_staged_export
from scripts.cmu_collections import COLLECTIONS
from scripts.cmu_reader import homepage_entry, reader_analytics, reader_index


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
        self.assertIn('correspondence/?collection=diplodocus', updated)
        self.assertIn('correspondence/?collection=douglass', updated)
        self.assertTrue(updated.endswith(original))
        self.assertEqual(homepage_entry(updated), updated)

    def test_carnegie_scan_release_replaces_the_homepage_preparation_notice(self):
        earlier = ('<a href="./correspondence/?collection=diplodocus">Diplodocus</a>\n'
                   '<a href="./correspondence/?collection=douglass">Earl Douglass</a>\n')
        original = earlier + '<p class="pending">Andrew Carnegie <span>in preparation</span></p>'
        keys = ('diplodocus', 'douglass', 'carnegie')
        updated = homepage_entry(original, keys, ('carnegie',))
        self.assertTrue(updated.startswith(earlier))
        self.assertIn('?collection=carnegie">Andrew Carnegie</a>', updated)
        self.assertIn('Scans available. Transcription in progress.', updated)
        self.assertEqual(homepage_entry(updated, keys, ('carnegie',)), updated)
        self.assertEqual(homepage_entry(updated, (*keys, 'future-collection')), updated)

    def test_folder_navigation_and_assets_follow_the_new_relative_paths(self):
        template = '''<link rel="stylesheet" href="../../assets/birds.css">
<a href="./">Museum correspondence transcriptions</a>
<a href="../" data-analytics="navigation-correspondence">Archives</a>
      <div id="results"></div>
<script src="../../assets/analytics.js?v=37" defer></script>
<script src="./reader.js?v=12" defer></script>'''
        page = reader_index(template, COLLECTIONS)
        for key in COLLECTIONS:
            self.assertIn(f'href="../?collection={key}"', page)
        self.assertIn('src="../archive-data.js?', page)
        self.assertIn('src="../analytics.js?', page)
        self.assertNotIn('../../assets/analytics.js', page)
        self.assertIn('src="./reader.js?v=12"', page)
        with self.assertRaisesRegex(ValueError, 'analytics script exactly once'):
            reader_index(template.replace('assets/analytics.js', 'assets/other.js'))

    def test_analytics_registers_every_collection_and_defers_direct_records(self):
        module = reader_analytics('    "/birds/correspondence/": "Correspondence archives",\n      page(here);')
        for key in COLLECTIONS:
            self.assertEqual(module.count(f'"/birds/correspondence/{key}/"'), 1)
        self.assertIn('initial === "/birds/correspondence/" && here.searchParams.has("letter")', module)
        self.assertIn('if (!pendingLetter && !directRecord) page(here);', module)

    def test_language_aliases_and_multilingual_metadata(self):
        for value, normalized, expected in [
            ('Français / fr-CA / fre / French', 'fr', ['French']),
            ('deutsch, DEU, German', 'de', ['German']),
            ('it and Italiano', 'Italian', ['Italian']),
            ('English / fr / Français / it / und', 'en', ['English', 'French', 'Italian']),
            (None, 'espAÑol; spa', ['Spanish']),
            ('undetermined', None, []),
            ('Welsh', None, ['Welsh']),
        ]:
            with self.subTest(value=value, normalized=normalized):
                field = dict(value=value, normalized=normalized)
                self.assertEqual(recorded_languages({'metadata': {'language': field}}), expected)

    def test_cmu_collections_share_browse_and_search_and_keep_cross_archive_links(self):
        rows = []
        for node, collection in [(1, 'diplodocus'), (2, 'douglass'), (3, 'carnegie')]:
            source = dict(url=f'https://digitalcollections.library.cmu.edu/node/{node}', title='A to B',
                          collection_key=collection, genre='letters', date='1901', series='', holding='', item_id=str(node))
            rows.append(dict(letter_id=f'record-{node}', archive_source=source, summary='A to B',
                             scans=[], pages=[dict(text='Museum trustees', annotations=[])]))
        link = dict(from_letter='record-1', to_letter='record-3', relation='related_subject', status='confirmed')
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, _ = build(root, {'letters': rows}, [link], [])
            self.assertEqual(set(manifest['indexes']), {'diplodocus', 'douglass', 'carnegie'})
            self.assertEqual(manifest['collections']['carnegie'], 'Andrew Carnegie')
            postings = json.loads((root / manifest['terms']['mu']).read_bytes())
            self.assertEqual(postings['museum'], [1, 2, 3])
            for key in ('diplodocus', 'carnegie'):
                row, = json.loads((root / manifest['indexes'][key]).read_bytes())
                record = json.loads((root / row['file']).read_bytes())
                self.assertEqual(record['links'], [link])

    def test_record_updates_leave_other_records_and_browse_lists_addressable(self):
        def record(number, text):
            source = dict(url=f'https://digitalcollections.library.cmu.edu/node/{number}', date='',
                          title=f'Record {number}', collection='Diplodocus', genre='correspondence',
                          series='', holding='', item_id=str(number))
            return dict(letter_id=f'record-{number}', archive_source=source, summary=source['title'],
                        scans=[{}], pages=[dict(text=text, annotations=[])])

        first = record(86601, 'Cañon shipment')
        original_language = dict(value='Español and English / en', normalized='es', certainty='inferred', evidence=[])
        first['metadata'] = {'language': original_language}
        second = record(86602, 'Railroad receipt')
        with TemporaryDirectory() as directory:
            root = Path(directory)
            original, first_files = build(root, dict(letters=[first, second]), [], [])
            rows = json.loads((root / original['indexes']['diplodocus']).read_bytes())
            self.assertEqual(original['pages'], 2)
            self.assertEqual(rows[0]['languages'], ['Spanish', 'English'])
            self.assertEqual(rows[1]['languages'], [])
            record = json.loads((root / rows[0]['file']).read_bytes())['letter']
            self.assertEqual(record['metadata']['language'], dict(original_language, value='Spanish, English',
                                                                 normalized='Spanish, English'))
            self.assertEqual(first['metadata']['language'], dict(value='Español and English / en', normalized='es',
                                                                certainty='inferred', evidence=[]))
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
