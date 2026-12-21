from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.cmu_publication import browse_details, build, recorded_languages, verify_staged_export
from scripts.cmu_collections import COLLECTIONS
from scripts.cmu_data import ASSET, bucket, checked, inventory, load_records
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

    def test_pearl_douglass_sender_is_specific_to_the_signed_letter(self):
        title = 'Correspondence, 1915 -- E. Douglass to W.J. Holland'
        source = dict(title=title, genre='correspondence', item_id='Douglass_box00001_fld00204_bdl0001_doc0001')
        self.assertEqual(browse_details({}, source), dict(display_title='Pearl Douglass → W.J. Holland',
                                                          sender='Pearl Douglass', recipient='W.J. Holland'))
        self.assertEqual(source['title'], title)
        self.assertEqual(browse_details({}, dict(source, item_id='another-item'))['sender'], 'E. Douglass')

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
        titles = {
            'diplodocus': 'Carnegie Museum of Natural History Diplodocus Collection correspondence',
            'douglass': 'Carnegie Museum of Natural History Earl Douglass correspondence',
            'carnegie': 'Andrew Carnegie Correspondence Collection',
        }
        self.assertIn('<div id="results"></div>\n      <hr class="archive-shortcut-divider">\n      <nav', page)
        self.assertEqual(page.count('href="../?collection='), len(titles))
        for key, title in titles.items():
            self.assertIn(f'<summary>{COLLECTIONS[key]["label"]} archive ', page)
            self.assertIn(f'href="../?collection={key}">Browse {title}</a>', page)
        self.assertIn('src="../archive-data.js?', page)
        self.assertIn('src="../analytics.js?v=4"', page)
        self.assertIn('rel="apple-touch-icon" href="../touch-icon.png?v=2" sizes="180x180"', page)
        self.assertNotIn('../../assets/analytics.js', page)
        self.assertIn('src="./reader.js?archive=2&amp;v=12"', page)
        with self.assertRaisesRegex(ValueError, 'analytics script exactly once'):
            reader_index(template.replace('assets/analytics.js', 'assets/other.js'))

    def test_analytics_registers_every_collection_and_defers_direct_records(self):
        template = '''    "/birds/correspondence/": "Correspondence archives",
    "correspondence-letter-view": "Open letter",
      page(here);'''
        module = reader_analytics(template)
        for key in COLLECTIONS:
            self.assertEqual(module.count(f'"/birds/correspondence/{key}/"'), 1)
        self.assertIn('initial === "/birds/correspondence/" && here.searchParams.has("letter")', module)
        self.assertIn('if (!pendingLetter && !directRecord) page(here);', module)
        self.assertEqual(module.count('"correspondence-letter-view"'), 1)
        for direction in ('previous', 'next'):
            self.assertEqual(module.count(f'"correspondence-letter-{direction}":'), 1)
        actions = ['view', 'month', 'preview', 'letter-open', 'mini-use', 'mini-month',
                   'mini-preview', 'mini-letter-open', 'mini-expand', 'collection-all',
                   *(f'collection-{key}' for key in COLLECTIONS)]
        self.assertEqual(module.count('"correspondence-calendar-'), len(actions))
        for action in actions:
            self.assertEqual(module.count(f'"correspondence-calendar-{action}":'), 1)
        with self.assertRaisesRegex(ValueError, 'correspondence-letter-view'):
            reader_analytics(template.replace('correspondence-letter-view', 'different-event'))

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
            rows.append(dict(letter_id=f'ltr_{node:032x}', archive_source=source, summary='A to B',
                             scans=[], pages=[dict(text='Museum trustees', annotations=[])]))
        link = dict(from_letter=f'ltr_{1:032x}', to_letter=f'ltr_{3:032x}', relation='related_subject', status='confirmed')
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, _ = build(root, {'letters': rows}, [link], [])
            self.assertEqual(set(manifest['collections']), {'diplodocus', 'douglass', 'carnegie'})
            self.assertEqual(manifest['collections']['carnegie'], 'Andrew Carnegie')
            directory = checked(root, manifest['directory'])
            postings = checked(root, directory['terms'][bucket('mu')])
            self.assertEqual(postings['museum'], [0, 1, 2])
            records, documents = load_records(root, manifest)
            for row in records:
                route = checked(root, directory['route'][row['id'][4:6]])[row['id']]
                self.assertEqual(records[route[0]], row)
                if row['collection'] in ('diplodocus', 'carnegie'):
                    self.assertEqual(documents[row['id']]['links'], [link])

    def test_calendar_indexes_each_record_at_its_catalogued_precision(self):
        def letter(n, date, key='diplodocus', genre='letters'):
            source = dict(collection_key=key, url=f'https://example.test/{n}', title='A to B',
                          genre=genre, date=date, series='', holding='', item_id=str(n))
            return dict(letter_id=f'ltr_{n:032x}', archive_source=source, summary='Letter preview',
                        scans=[{}], pages=[] if n % 2 else [dict(text='Page text')])

        imprecise = [letter(i, date) for i, date in enumerate(
            ('', '1900', 'March 1900', '1900-04', '29 February 1900', '1908-04-31', '1909 (approximate)'))]
        imprecise.extend([letter(10, '6 March 1908', genre='telegram'),
                          letter(11, '6 March 1908', genre='field report')])
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            old, files = build(root, dict(letters=imprecise), [], [])
            self.assertIn('calendar', old)
            earlier = load_records(root, old)
            self.assertEqual(inventory(old, checked(root, old['directory']), earlier[0]), files)
            new = [letter(15, '1908-03-06'), letter(14, '6 March 1908', 'douglass'),
                   letter(13, '29 February 1908'), letter(12, '1 January 1910')]
            manifest, files = build(root, dict(letters=new), [], [], existing=earlier)
            self.assertEqual(manifest['counts']['typesByCollection'], {
                'diplodocus': {'letters': 11, 'letter': 10, 'telegrams': 1, 'reports': 1},
                'douglass': {'letters': 1, 'letter': 1},
            })
            table = checked(root, manifest['directory'])
            rows, _ = load_records(root, manifest)
            item = manifest['calendar']
            self.assertEqual(item['years'], {'diplodocus': [1900, 1910], 'douglass': [1908, 1908]})
            self.assertIn(item['file'], files)
            self.assertEqual(inventory(manifest, table, rows), files)
            calendar = checked(root, item['file'])
            self.assertEqual(calendar['browse'], table['browse'])
            self.assertEqual(calendar['size'], table['size'])
            self.assertEqual([(date, calendar['groups'][group], rows[n]['node'])
                              for date, group, n in calendar['days']],
                             [(19080229, 'diplodocus', 13), (19080306, 'diplodocus', 10),
                              (19080306, 'diplodocus', 11), (19080306, 'douglass', 14),
                              (19080306, 'diplodocus', 15), (19100101, 'diplodocus', 12)])
            self.assertEqual([(date, rows[n]['node']) for date, _, n in calendar['monthOnly']],
                             [(190003, 2), (190004, 3)])
            self.assertEqual({rows[n]['node'] for _, n in calendar['otherDates']}, {0, 1, 4, 5, 6})
            positions = [entry[-1] for key in ('days', 'monthOnly', 'otherDates') for entry in calendar[key]]
            self.assertEqual(sorted(positions), list(range(len(rows))))

    def test_record_updates_leave_other_records_and_browse_lists_addressable(self):
        def record(number, text):
            source = dict(url=f'https://digitalcollections.library.cmu.edu/node/{number}', date='',
                          title=f'Record {number}', collection='Diplodocus', genre='correspondence',
                          series='', holding='', item_id=str(number))
            return dict(letter_id='ltr_' + sha256(str(number).encode()).hexdigest()[:32], archive_source=source, summary=source['title'],
                        scans=[{}], pages=[dict(text=text, annotations=[])])

        first = record(86601, 'Cañon shipment')
        original_language = dict(value='Español and English / en', normalized='es', certainty='inferred', evidence=[])
        first['metadata'] = {'language': original_language}
        second = record(86602, 'Railroad receipt')
        with TemporaryDirectory() as directory:
            root = Path(directory)
            original, first_files = build(root, dict(letters=[first, second]), [], [])
            rows, documents = load_records(root, original)
            directory = checked(root, original['directory'])
            self.assertEqual(original['pages'], 2)
            self.assertEqual(rows[0]['languages'], ['Spanish', 'English'])
            self.assertEqual(rows[1]['languages'], [])
            record = documents[first['letter_id']]['letter']
            self.assertEqual(record['metadata']['language'], dict(original_language, value='Spanish, English',
                                                                 normalized='Spanish, English'))
            self.assertEqual(first['metadata']['language'], dict(value='Español and English / en', normalized='es',
                                                                certainty='inferred', evidence=[]))
            self.assertEqual(checked(root, directory['terms'][bucket('ca')])['canon'], [0])
            self.assertEqual(original['counts']['transcribed'], 2)
            self.assertEqual(original['counts']['letters']['diplodocus'], 2)
            self.assertEqual(len(checked(root, original['first'][''])), 2)
            for name in first_files:
                self.assertRegex(name, "^" + ASSET + "$")
                self.assertEqual(sha256((root / name).read_bytes()).hexdigest(), Path(name).stem.split('-')[-1])

            first['pages'][0]['text'] = 'Cañon crate'
            updated, update_files = build(root, dict(letters=[first, second]), [], [])
            new_rows, _ = load_records(root, updated)
            after = checked(root, updated['directory'])
            self.assertNotEqual(new_rows[0]['file'], rows[0]['file'])
            self.assertEqual(new_rows[1]['file'], rows[1]['file'])
            self.assertEqual(after['terms'][bucket('ra')], directory['terms'][bucket('ra')])
            self.assertIn(directory['terms'][bucket('ca')], update_files)
            self.assertNotIn(bucket('sh'), after['terms'])
            self.assertTrue((root / rows[0]['file']).is_file())

    def test_pagination_and_pack_splitting_preserve_every_archival_id(self):
        source = dict(url='https://example.test/1', date='', title='Scan', collection='Diplodocus',
                      genre='letters', series='', holding='', item_id='x')
        letters = [dict(letter_id=f'ltr_{i:032x}', archive_source=dict(source, catalogue_item=i),
                        summary='Scan', scans=[{}], pages=[]) for i in range(70)]
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, files = build(root, dict(letters=letters), [], [])
            directory = checked(root, manifest['directory'])
            self.assertEqual(len(checked(root, manifest['first'][''])), 50)
            self.assertEqual([len(checked(root, path)) for path in directory['browse']], [64, 6])
            pages, documents = load_records(root, manifest)
            self.assertEqual(len(documents), 70)
            self.assertTrue(all(len(checked(root, p)) <= 32 for p in files if '/pack-' in p))
            self.assertEqual(manifest['counts']['random'][''], 0)
            words = checked(root, directory['match'][bucket('scan')])
            self.assertEqual([x // 64 for x in words['scan']], list(range(70)))
            self.assertTrue(all(x & 1 for x in words['scan']))
            self.assertEqual(build(root, dict(letters=letters), [], []), (manifest, files))
            (root / pages[0]['file']).write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'checksum'):
                load_records(root, manifest)

    def test_scan_addition_retains_published_text_and_search_results(self):
        def document(n, key, text):
            source = dict(collection_key=key, url=f'https://example.test/{n}', title='A to B',
                          series='', genre='letters', date='1910', holding='', item_id=str(n))
            return dict(letter_id=f'ltr_{n:032x}', archive_source=source, summary='',
                        scans=[{}], pages=[dict(text=text, annotations=[])] if text else [])

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = document(1, 'douglass', 'Excavation')
            baseline, _ = build(root, dict(letters=[first]), [], [])
            existing = load_records(root, baseline)
            updated, _ = build(root, dict(letters=[document(2, 'carnegie', '')]), [], [], existing=existing)
            rows, packed = load_records(root, updated)
            self.assertEqual(packed[first['letter_id']]['letter'], first)
            self.assertEqual(len(rows), 2)
            self.assertEqual(updated['counts']['transcribed'], 1)
            directory = checked(root, updated['directory'])
            self.assertEqual(checked(root, directory['terms'][bucket('ex')])['excavation'], [0])
