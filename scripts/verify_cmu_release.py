"""Verify the hosted CMU manifest, representative immutable files, and source coverage."""

import argparse
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import time
from urllib.parse import quote

import requests


PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from scripts.cmu_collections import (CARNEGIE_APPROVED_LETTERS, COLLECTIONS, DUPLICATE_SOURCE_NODES,
                                     LEGACY_COLLECTIONS, approved_carnegie_letter, source_manifest)
from scripts.cmu_reader import DIRECTORY, LETTERS
from scripts.cmu_data import checked as local_json, inventory, bucket

WORK = PROJECT / 'local' / 'cmu-diplodocus-douglass'
SITE = 'https://cmbirds.org'
ARCHIVE = f'/{DIRECTORY}/'
FOLDERS = f'/{LETTERS}/'
SESSION = requests.Session()


def fetch(path):
    response = SESSION.get(SITE + path, params={'verify': str(int(time.time()))}, timeout=30)
    response.raise_for_status()
    return response


def checked(path, payload):
    assert sha256(payload).hexdigest() == Path(path).stem.rsplit('-', 1)[-1], path
    return json.loads(payload)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-all-pages', action='store_true')
    parser.add_argument('--archive-only', action='store_true')
    parser.add_argument('--scan-only', action='store_true')
    args = parser.parse_args()
    staged = WORK / 'batch-site'
    archive = staged / DIRECTORY
    if args.archive_only:
        hosted_reader = fetch(FOLDERS + 'reader.js').text
        assert 'CMUArchive' in hosted_reader
        reader_script = re.search(r'<script src="\./reader\.js\?archive=2&amp;v=\d+" defer>', fetch(FOLDERS).text)[0]
    else:
        reader_script = re.search(r'<script src="\./reader\.js\?archive=2&amp;v=\d+" defer>',
                                  (staged / LETTERS / 'index.html').read_text(encoding='utf-8'))[0]
    online = fetch(FOLDERS + 'catalogue.json')
    folders = online.json()['folders']
    assert not any(folder.get('archive_catalogue') for folder in folders)
    older = [row for folder in folders for row in folder['letters']]
    assert any(row['letter_id'] == 'ltr_c96bfb206c5e5c608ec2f1416426d2e8' for row in older)
    live_manifest = fetch(ARCHIVE + 'manifest.json')
    assert live_manifest.content == (archive / 'manifest.json').read_bytes()
    manifest = live_manifest.json()
    assert manifest['version'] == 2
    directory = checked(manifest['directory'], fetch(ARCHIVE + manifest['directory']).content)
    rows = [row for path in directory['browse'] for row in local_json(archive, path)]
    for name in [manifest['choices'], *manifest['first'].values(), directory['filters'],
                 directory['browse'][0], directory['browse'][-1]]:
        assert fetch(ARCHIVE + name).content == (archive / name).read_bytes()
    routes = {identifier: route for name in directory['route'].values()
              for identifier, route in local_json(archive, name).items()}
    assert len(routes) == len(rows) and all(routes[row['id']][0] == n for n, row in enumerate(rows))
    aliases = directory.get('aliases', {})
    assert aliases.keys().isdisjoint(routes) and set(aliases.values()) <= routes.keys()
    assert sum(row['has_text'] for row in rows) == manifest['counts']['transcribed']
    filters = local_json(archive, directory['filters'])
    assert all(sorted(order) == list(range(len(rows))) for order in filters['orders'].values())
    assert len(filters['numbers']) == len(rows)
    if 'people' in manifest:
        name = manifest['people']
        assert checked(name, fetch(ARCHIVE + name).content) == local_json(archive, name)
    if 'calendar' in manifest:
        name = manifest['calendar']['file']
        calendar = checked(name, fetch(ARCHIVE + name).content)
        assert calendar == local_json(archive, name)
        assert calendar['groups'] == filters['groups']
        assert calendar['size'] == directory['size'] and calendar['browse'] == directory['browse']
        entries = [entry[-2:] for key in ('days', 'monthOnly', 'otherDates') for entry in calendar.get(key, [])]
        assert len({n for _, n in entries}) == len(entries)
        assert all(0 <= n < len(rows) and rows[n]['collection'] == calendar['groups'][group] for group, n in entries)
        if 'otherDates' in calendar:
            assert len(entries) == len(rows)
    for key, filename in manifest['first'].items():
        first = [n for n in filters['orders']['Featured'] if not key or rows[n]['collection'] == key][:50]
        assert local_json(archive, filename) == [[n, rows[n]] for n in first]
    expected_rows = Counter(diplodocus=594, douglass=548)
    expected_pages = Counter(diplodocus=908, douglass=1308)
    plan = json.loads((WORK / 'batch-website-upload.json').read_bytes())
    assert aliases == plan.get('aliases', {})
    source_only = set(plan.get('source_links_only', ()))
    additional_sources = {}
    for key in manifest['collections'].keys() - set(LEGACY_COLLECTIONS):
        sources = json.loads(source_manifest(key, WORK.parent).read_bytes())
        assert sources['inventory_complete'], key
        for record in sources['items']:
            if (record['collection'] == key and str(record['node']) not in DUPLICATE_SOURCE_NODES
                    and record['catalogue_id'] not in aliases):
                node = str(record['node'])
                additional_sources[(key, int(node) if node.isdecimal() else node)] = record
                expected_rows[key] += 1
                if str(node) not in source_only:
                    expected_pages[key] += len(record['pages'])
    assert len(rows) == len({row['id'] for row in rows}) == manifest['records']
    assert Counter(row['collection'] for row in rows) == expected_rows
    if 'source_transcriptions' in plan:
        assert {row['id'] for row in rows if str(row['node']) in source_only and row['has_text']} == set(
            plan['source_transcriptions'])
    postings_file = directory['terms'][bucket('di')]
    assert checked(postings_file, fetch(ARCHIVE + postings_file).content).get('diplodocus')
    archive_files = inventory(manifest, directory, rows)
    for path in archive_files:
        if '/pack-' not in path:
            local_json(archive, path)

    @lru_cache(maxsize=1)
    def packed(path):
        return local_json(archive, path)

    direct = ['ltr_c96bfb206c5e5c608ec2f1416426d2e8']
    representative = {86601, 86647, 86654, 86657, 86658, 86659, 86663, 87186, 87226, 87731, 87736}
    representative.update(map(int, CARNEGIE_APPROVED_LETTERS))
    for key in manifest['collections'].keys() - set(LEGACY_COLLECTIONS):
        nodes = sorted((node for collection, node in additional_sources if collection == key), key=str)
        representative.update((nodes[0], nodes[len(nodes) // 2], nodes[-1]))
    if args.scan_only:
        representative.update(int(node) for node in source_only if node.isdecimal())
    by_collection, scans, links = Counter(), {}, set()
    verified_pages = 0
    # Keep documents from one packed file together, even for very large releases.
    for row in sorted(rows, key=lambda entry: entry['file']):
        path = row['file']
        node = row['node']
        collection = row['collection']
        if node in representative or (str(node) in source_only and row['has_text']):
            assert fetch(ARCHIVE + path).content == (archive / path).read_bytes()
            direct.append(row['id'])
        entry = packed(path)[row['id']]
        letter = entry['letter']
        assert letter['letter_id'] == row['id'] and len(letter['scans']) == row['scans']
        assert bool(letter['pages']) == row['has_text']
        citation = letter['archive_source']
        assert citation['clearance']
        work = WORK.parent / COLLECTIONS[collection]['work']
        source = (additional_sources.get((collection, node)) or
                  json.loads((work / 'items' / f'{node}.json').read_bytes()))
        assert citation['url'] == source['catalogue_url']
        assert citation['source'] == source.get('digital_source', 'CMU Libraries')
        assert citation['repository'] == ', '.join(source['metadata'].get('Original Repository', []))
        if str(node) in source_only:
            assert not letter['scans'] and citation['scan_access'] == 'source'
            assert citation['source_scan_pages'] == len(source['pages'])
        elif row['scans'] or args.require_all_pages:
            assert len(letter['scans']) == len(source['pages'])
        if args.scan_only and collection in plan['scan_only']:
            assert not letter['pages']
        if letter['pages']:
            expected_images = letter['scans']
            if str(node) in source_only:
                assert approved_carnegie_letter(source) and source['catalogue_id'] == row['id']
                expected_images = source['pages']
            assert [page['image_id'] for page in letter['pages']] == [scan['image_id'] for scan in expected_images]
        for position, scan in enumerate(letter['scans'], 1):
            assert scan['order'] == position
            receipt = (source['pages'][position - 1] if collection not in LEGACY_COLLECTIONS else
                       json.loads((work / 'jpegs' / str(node) / f'{position:03}.json').read_bytes()))
            relative = receipt.get('drive_relative_path') or (
                COLLECTIONS[collection]['batch'] + '/' + Path(receipt['drive_path']).name)
            assert scan['path'] == relative and scan['revision'] == receipt['sha256']
            if node in representative:
                response = fetch('/scans/Correspondence/' + quote(scan['path'], safe='/'))
                assert response.headers['Content-Type'].startswith('image/jpeg')
                assert sha256(response.content).hexdigest() == scan['revision']
                verified_pages += 1
            by_collection[row['collection']] += 1
            scans[scan['path']] = scan['revision']
        links.update((link['from_letter'], link['to_letter'], link['relation'])
                     for link in entry['links'] if link['status'] == 'confirmed')
        if args.require_all_pages and node == 86654:
            assert any(ref['reference'].get('date_normalized') == '1899-09-02' for ref in entry['unresolved'])
    assert len(scans) == manifest['pages']
    if args.require_all_pages:
        assert by_collection == expected_pages, by_collection
        assert sum(1 for _, _, rel in links if rel == 'encloses') == 1
        assert sum(1 for _, _, rel in links if rel == 'related_subject') >= 7
    for identifier in direct:
        folder_letter = identifier == direct[0]
        location = FOLDERS if folder_letter else ARCHIVE
        response = fetch(location + '?letter=' + identifier)
        assert response.url.startswith(SITE + location + '?letter=' + identifier)
        assert (reader_script if folder_letter else 'id="explorer"') in response.text
        print('Verified direct record', identifier, response.status_code)
    landing = fetch(FOLDERS)
    assert landing.url.startswith(SITE + FOLDERS) and 'id="archive-search"' not in landing.text
    homepage = fetch('/').text
    assert all(f'./{DIRECTORY}/?collection={collection}' in homepage
               for collection in ('diplodocus', 'douglass'))
    if args.scan_only:
        assert 'collection=carnegie' in homepage and 'Scans available. Transcription in progress.' in homepage
    archive_baseline = WORK / 'source' / 'live-archive-verified.json'
    layout = json.loads(archive_baseline.read_bytes()).get('layout', {}) if args.archive_only else {}
    if not args.archive_only:
        archive_layout = ['index.html', 'archive-data.js', 'catalogue.js', 'catalogue.css', 'analytics.js']
        if 'calendar.js?' in (archive / 'catalogue.js').read_text(encoding='utf-8'):
            archive_layout.extend(['calendar.js', 'calendar.css'])
        archive_index = (archive / 'index.html').read_text(encoding='utf-8')
        if 'href="people.html' in archive_index:
            archive_layout.extend(['people.html', 'people.js', 'people.css'])
        if 'href="favicon.svg' in archive_index:
            archive_layout.append('favicon.svg')
        if 'href="touch-icon.png' in archive_index:
            archive_layout.append('touch-icon.png')
        for filename in (f'{LETTERS}/index.html', f'{LETTERS}/reader.js',
                         *(f'{DIRECTORY}/{name}' for name in archive_layout)):
            url = '/' + (filename.removesuffix('index.html') if filename.endswith('/index.html') else filename)
            payload = fetch(url).content
            assert payload == (staged / filename).read_bytes(), filename
            layout[filename] = sha256(payload).hexdigest()
    (WORK / 'source' / 'live-catalogue-verified.json').write_bytes(online.content)
    archive_baseline.write_text(json.dumps(dict(
        files=sorted(archive_files), scans=scans, ids=[row['id'] for row in rows], layout=layout, aliases=aliases,
        collections=list(manifest['collections']),
        transcribed_ids=[row['id'] for row in rows if row['has_text']],
        manifest_sha256=sha256(live_manifest.content).hexdigest())), encoding='utf-8')
    print(f'Verified {len(rows)} archive records, {len(older)} existing records, and {len(scans)} public scan references.')
    print(f'Compared {verified_pages} live JPEGs with original checksums. Verified {len(links)} confirmed archive connections.')
