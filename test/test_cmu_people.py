import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.cmu_data import checked, inventory, load_records
from scripts.cmu_people import labels, PROFILES
from scripts.cmu_publication import build


class PeopleTests(unittest.TestCase):
    def test_labels_distinguish_people_institutions_and_titles(self):
        for name in ('Secretary', 'Unknown correspondent', 'Joseph Woodwell Co.',
                     'Somers, Fitler & Todd Co.', 'the Board of Trustees of the Carnegie Institute'):
            self.assertEqual(labels(name, 0), [])
        self.assertEqual(labels('Andrew Carnegie and Louise W. Carnegie', 0),
                         ['Andrew Carnegie', 'Louise Carnegie'])
        self.assertEqual(labels('A.R. Thompson (B&O RR)', 0), ['A.R. Thompson'])
        self.assertEqual(labels('E. Mayor des Planches', 0), ['E. Mayor des Planches'])
        self.assertNotEqual(labels('A. Herrera', 86816), labels('A. Herrera', 86833))
        self.assertEqual(labels('William N. Frew (copy)', 0), ['William N. Frew'])
        self.assertEqual(labels('James Bertram; Andrew Carnegie to John Beatty', 0), ['James Bertram'])

    def test_profiles_are_short_and_sources_are_public(self):
        articles = set()
        for name, data in json.loads(PROFILES.read_bytes()).items():
            self.assertTrue(data['aliases'], name)
            self.assertTrue(data['bio'].strip(), name)
            self.assertLessEqual(len(data['bio'].split('\n\n')), 2, name)
            if 'wikipedia' in data:
                url = data['wikipedia']
                self.assertRegex(url, r'^https://[a-z]+\.wikipedia\.org/wiki/[^\s?#]+$', name)
                self.assertFalse(data.get('identificationOnly'), name)
                self.assertNotIn(url, articles, name)
                articles.add(url)
            for url in data.get('sources', []):
                self.assertRegex(url, '^https?://', name)
            if 'dates' in data:
                self.assertRegex(data['dates'], r'^(?:\d{4}|\?)–(?:\d{4}|\?)$', name)

    def test_release_counts_each_role_by_collection_with_undated_letters(self):
        def record(n, title, key='diplodocus', genre='letter'):
            source = dict(collection_key=key, url=f'https://example.test/{n}', title=title,
                          genre=genre, date='', series='', holding='', item_id=str(n))
            return dict(letter_id=f'ltr_{n:032x}', archive_source=source, summary='', scans=[{}], pages=[])

        letters = [record(1, 'W.H. Reed to W.J. Holland'),
                   record(2, 'William J. Holland to E. Douglass', 'douglass'),
                   record(3, 'Andrew Carnegie and Louise Carnegie to W.J. Holland'),
                   record(4, 'Andrew Carnegie (?) to W.J. Holland'),
                   record(5, 'J.H. Reed to Earl Douglass', 'douglass', 'telegram'),
                   record(6, 'Correspondence -- Secretary to County Bank', genre='financial records')]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest, files = build(root, dict(letters=letters), [], [])
            rows, _ = load_records(root, manifest)
            self.assertIn(manifest['people'], files)
            self.assertEqual(files, inventory(manifest, checked(root, manifest['directory']), rows))
            profiles = checked(root, manifest['people'])
            self.assertTrue(manifest['correspondentFilters'])
            filters = checked(root, checked(root, manifest['directory'])['filters'])
            def record_roles(name):
                return [[rows[n]['node'] for n in role] for role in filters['correspondents'][name]]

            self.assertEqual(record_roles('Holland, William Jacob'), [[2], [1, 3, 4]])
            self.assertEqual(record_roles('Carnegie, Louise Whitfield'), [[3], []])
            self.assertEqual(record_roles('Douglass, Earl'), [[], [2, 5]])
            douglass = next(p for p in profiles if p['name'] == 'Douglass, Earl')
            self.assertEqual(douglass['wikipedia'], 'https://en.wikipedia.org/wiki/Earl_Douglass')
            people = {p['name']: p['groups'] for p in profiles}
            self.assertEqual(len(people), 6)
            self.assertEqual(people['Holland, William Jacob']['douglass']['sent'], 1)
            self.assertEqual(people['Holland, William Jacob']['diplodocus']['received'], 3)
            self.assertEqual(people['Carnegie, Andrew']['diplodocus']['uncertain'], 1)
            self.assertEqual(people['Carnegie, Louise Whitfield']['diplodocus']['sent'], 1)
            self.assertEqual(people['Reed, James Hay']['douglass']['sent'], 0)
            self.assertEqual(people['Reed, William Harlow']['diplodocus']['id'], letters[0]['letter_id'])
            self.assertEqual(people['Douglass, Earl']['douglass']['received'], 1)
            self.assertEqual(next(r for r in rows if r['id'] == letters[0]['letter_id'])['sender'], 'W.H. Reed')

            def header(row, index):
                return [[index[i]['name'] for i in role] for role in row['bios']]

            by_node = {row['node']: row for row in rows}
            self.assertEqual(header(by_node[1], profiles), [['Reed, William Harlow'], ['Holland, William Jacob']])
            self.assertEqual(header(by_node[3], profiles)[0], ['Carnegie, Andrew', 'Carnegie, Louise Whitfield'])
            self.assertNotIn('bios', by_node[6])
            first = dict(checked(root, manifest['first']['']))
            self.assertTrue(all(row == rows[n] for n, row in first.items()))

            # Reusing old rows with an alphabetically earlier profile shifts the positions.
            updated, _ = build(root, dict(letters=[record(7, 'Edwin A. Abbey to County Bank')]), [], [],
                               existing=load_records(root, manifest))
            index = checked(root, updated['people'])
            rebuilt = {r['node']: r for r in load_records(root, updated)[0]}
            self.assertEqual(header(rebuilt[7], index), [['Abbey, Edwin Austin'], []])
            self.assertEqual(header(rebuilt[1], index), header(by_node[1], profiles))
