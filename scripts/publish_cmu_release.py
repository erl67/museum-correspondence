"""Build an archive-linked catalogue and add reviewed, rights-cleared files."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

PROJECT = Path(__file__).resolve().parents[1]
WORK = PROJECT / 'local' / 'cmu-diplodocus-douglass'
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(WORK))

from correspondence.discovery import stable
from correspondence.storage import Store, atomic_bytes, lock
from scripts.cmu_collections import (CARNEGIE_APPROVED_LETTERS, COLLECTIONS, DUPLICATE_SOURCE_NODES, LEGACY_COLLECTIONS,
                                     LOEB_CREATOR_CORRECTION,
                                     LOEB_PRESIDENTIAL_RECORDS, carnegie_release_clearance,
                                     approved_carnegie_letter, catalogue_dates, source_manifest)
from scripts.cmu_publication import build as build_archive
from scripts.cmu_publication import verify_staged_export
from scripts.cmu_data import ASSET, checked, load_records
from scripts.cmu_duplicates import (decision_digest, duplicate_groups, duplicate_targets, project_reading,
                                    reading_digest, remap_images, summary_digest)
from scripts.cmu_cleanup import AUTO_SECONDS, maintain
from scripts.cmu_reader import DIRECTORY, LETTERS, homepage_entry, reader_analytics, reader_index, reader_script

from batch import all_records, filename_stem, item_pages, public_basis
from collect import json_write
from publish_pilot import DRIVE, WEBSITE, attribution, read


SITE = WORK / 'batch-site'
WORKING_EXPORT = WORK.parent / 'full-exports' / 'viewer.json'
FROZEN_EXPORT = WORK / 'publication-viewer-snapshot.json'
UPLOAD_PLAN = WORK / 'batch-website-upload.json'
SUBPAGE = DIRECTORY
SUBPAGE_FILES = tuple(f'{SUBPAGE}/{name}' for name in (
    'index.html', 'catalogue.css', 'catalogue.js', 'archive-data.js', 'calendar.js', 'calendar.css', 'favicon.svg',
    'touch-icon.png', 'people.html', 'people.js', 'people.css'))
SUBPAGE_SOURCE = PROJECT / 'website' / SUBPAGE
READER = f'{LETTERS}/reader.js'
READER_INDEX = f'{LETTERS}/index.html'
ANALYTICS = SUBPAGE + '/analytics.js'
LAYOUT_FILES = (*SUBPAGE_FILES, READER, READER_INDEX, ANALYTICS)
ENTRY_FILES = (SUBPAGE + '/people.html', SUBPAGE + '/index.html', READER_INDEX)
MANIFEST = SUBPAGE + '/manifest.json'
BASELINE = WORK / 'source' / 'live-catalogue-verified.json'
ARCHIVE_BASELINE = WORK / 'source' / 'live-archive-verified.json'
PINNED_ARCHIVE_MANIFEST = WORK / 'source' / 'scan-release-baseline.json'
ATLAS_84 = 'https://cmbirds.org/atlas/?layer=paleontology-types&record=84'
ATLAS_94 = 'https://cmbirds.org/atlas/?layer=paleontology-axial&record=94'
TYPE = {'86659': 'Placer claim location and certifications', '86664': 'Proof of labor',
        '86665': 'Placer claim location and transfer', '87142': 'Map', '87186': 'Map',
        '86658': 'Bill of lading', '87226': 'Annual report in letter form'}
FIELD_EVIDENCE = {
    '86647': 'Page 1 names the Sheep Creek beds. Reed expects to be there when Holland arrives.',
    '86654': 'Pages 2–3 describe the 1899 Diplodocus excavation at Sheep Creek, associated with Quarry D and CM 84 in the published specimen history.',
    '86657': 'Page 1 describes shipping the fossils and explicitly encloses the September 27 bill of lading from Medicine Bow.',
    '86659': 'Page 2 names the Sheep Creek Brontosaurus placer claim, no. 2. CMU catalogues the item under Big Bone.',
    '86663': 'Pages 1–2 describe Peterson taking charge of quarry work in 1900. The modern CM 94 record provides independent Sheep Creek Quarry D context.',
    '86664': 'Page 2 gives the amount spent on labor or improvements for the Brontosaur claim in 1900.',
    '86665': 'Page 4 names the Sheep Creek Big Bone placer claim, no. 1. CMU catalogues the item under Brontosaur proof of labor.',
}


def archive_entry(archive, identifier, copy_evidence):
    meta = archive['metadata']
    node = archive['node']
    key = archive['collection']
    collection = COLLECTIONS[key]
    kind = TYPE.get(node, ', '.join(meta.get('Genre', [])))
    date_labels, corrected_date = catalogue_dates(archive)
    archive_date = ', '.join(date_labels)
    reuse = archive.get('reuse') or public_basis(archive)
    source = attribution(archive) if key in LEGACY_COLLECTIONS else dict(
        url=archive['catalogue_url'], title=archive['title'], source=archive.get('digital_source', 'CMU Libraries'),
        collection=(meta.get('Collection') or [collection['title']])[0], collection_key=key,
        repository=', '.join(meta.get('Original Repository', [])), rights=', '.join(meta.get('Rights', [])),
        item_id=archive['source_archive_id'])
    clearance = carnegie_release_clearance(archive) or reuse['publication_basis']
    citation = dict(source, genre=kind, date=archive_date,
                    series=', '.join(meta.get('Series', [])), clearance=clearance,
                    holding=' · '.join(f'{which} {meta[f"{which} Number"][0]}' for which in ('Box', 'Folder', 'Document')
                                       if meta.get(f'{which} Number')))
    if key not in LEGACY_COLLECTIONS:
        citation.update(persistent_url=next(iter(meta.get('Persistent Link', [])), None),
                        manifest_url=archive.get('manifest_url'), rights_url=reuse.get('url'),
                        source_metadata=meta, iiif_metadata=archive.get('iiif_metadata'),
                        iiif_attribution=archive.get('iiif_attribution'))
        if archive.get('powerlibrary_metadata'):
            citation['source_metadata'] = archive['powerlibrary_metadata']
        if archive.get('alternate_sources'):
            citation['alternate_sources'] = [
                {key: alternate[key] for key in ('url', 'title', 'metadata', 'primary_page_positions')}
                for alternate in archive['alternate_sources']
            ]
    if not str(node).isdecimal():
        citation.update(catalogue_item=node, holding=', '.join(meta.get('Identifier', [])))
    stem = archive.get('filename_stem') or filename_stem(archive)
    match = re.search(r'_(\d{8}|\d{6}|\d{4}|undated)(?:-[a-z0-9]+)?$', stem)
    date = match[1] if match and match[1] != 'undated' else None
    if date:
        date = '-'.join([date[:4], *[date[i:i+2] for i in range(4, len(date), 2)]])
    hints = dict(folder=collection['batch'], date=corrected_date or date)
    title = archive['title'].split(' -- ')[-1]
    people = re.split(r'\s+to\s+', title, maxsplit=1, flags=re.I)
    if kind.lower() in {'correspondence', 'telegrams', 'annual report in letter form'} and len(people) == 2:
        hints.update(sender=people[0], recipient=people[1])
    if node in FIELD_EVIDENCE:
        citation['field_evidence'] = FIELD_EVIDENCE[node]
    if node in copy_evidence:
        citation['field_evidence'] = copy_evidence[node]
    if key == 'carnegie' and str(node) in LOEB_PRESIDENTIAL_RECORDS:
        citation['field_evidence'] = LOEB_CREATOR_CORRECTION
    if node == '86663':
        citation['context_link'] = ATLAS_94
        citation['context_label'] = 'Collection Atlas CM 94 · 1900 field-season context'
    if node == '86654':
        citation['context_link'] = ATLAS_84
        citation['context_label'] = 'Collection Atlas CM 84 · 1899 Diplodocus skeleton'
    return dict(letter_id=identifier, active=True, execution='Archive record', grouping='archive',
                hints=hints, metadata={}, scans=[], pages=[], translations=[], notes=[], summary=archive['title']), citation


def published_collections(baseline):
    return tuple(baseline.get('collections') or LEGACY_COLLECTIONS)


def stage_layout(reader, site, collection_keys=None, in_progress=()):
    if collection_keys is None:
        collection_keys = published_collections(read(ARCHIVE_BASELINE) if ARCHIVE_BASELINE.exists() else {})
    dist = WEBSITE / 'dist'
    baseline = (dist / READER).read_text(encoding='utf-8')
    reader.write_changed(site / READER, reader_script(baseline).encode('utf-8'))
    for name in SUBPAGE_FILES:
        reader.write_changed(site / name, (SUBPAGE_SOURCE / Path(name).name).read_bytes())
    index = (dist / READER_INDEX).read_text(encoding='utf-8')
    reader.write_changed(site / READER_INDEX, reader_index(index, collection_keys, in_progress).encode('utf-8'))
    analytics = (dist / 'assets/analytics.js').read_text(encoding='utf-8')
    reader.write_changed(site / ANALYTICS, reader_analytics(analytics).encode('utf-8'))


def publisher_connection(publisher):
    login = publisher.saved_login()
    if not login:
        raise ValueError('Saved correspondence publisher login is unavailable')
    return publisher.rclone_command(None, login=login)


def publish_layout(publisher):
    with TemporaryDirectory(prefix='layout-', dir=WORK) as directory:
        site = Path(directory)
        stage_layout(publisher, site)
        command, env = publisher_connection(publisher)
        assets = [name for name in LAYOUT_FILES if name not in ENTRY_FILES]
        batches = [('CMU reader assets', assets), ('CMU reader entry pages', ENTRY_FILES)]
        publisher.transfer_batches(site, batches, False, command, publisher.DESTINATION, env, list_files=True)


def untranscribed_scans(archive, inventory):
    pages = archive_pages(archive)
    if not pages or any(not page.get('drive_path') or not page.get('sha256') for page in pages):
        return []
    scans = []
    for page in pages:
        path = relative_page_path(archive, page)
        scans.append(dict(image_id=stable('img_', inventory['collection_id'], path), path=path,
                          filename=Path(path).name, order=page['position'], status='ready',
                          size=page['bytes'], sha256=page['sha256']))
    return scans


def archive_pages(archive):
    return item_pages(archive) if archive['collection'] in LEGACY_COLLECTIONS else archive['pages']


def relative_page_path(archive, page):
    return page.get('drive_relative_path') or (
        f'{COLLECTIONS[archive["collection"]]["batch"]}/{Path(page["drive_path"]).name}')


def check_snapshot_scans(archive, record):
    fields = ('path', 'sha256', 'size', 'order')
    expected = [(relative_page_path(archive, page), page['sha256'], page['bytes'], page['position'])
                for page in archive_pages(archive)]
    actual = [tuple(scan.get(key) for key in fields) for scan in record.get('scans', []) if scan['status'] == 'ready']
    if not expected or actual != expected:
        raise ValueError(f'Snapshot scans do not match the archived page order for CMU item {archive["node"]}')


def add_source_transcription(letter, archive, record):
    """Attach approved page text to a public catalogue entry without staging scans."""
    if not approved_carnegie_letter(archive) or record.get('execution') != 'complete':
        return
    check_snapshot_scans(archive, record)
    images = [page['image_id'] for page in archive['pages']]
    if (letter['scans'] or letter['letter_id'] != archive['catalogue_id']
            or record['letter_id'] != letter['letter_id']
            or [page['image_id'] for page in record['pages']] != images
            or [scan['image_id'] for scan in record['scans']] != images):
        raise ValueError(f"Source transcription does not match CMU item {archive['node']}")
    pages = [dict(image_id=p['image_id'], status=p['status'], text=p['text'],
                  annotations=[dict(kind=a['kind'], text=a['text']) for a in p.get('annotations', [])])
             for p in record['pages']]
    letter.update(pages=pages, execution='complete', transcription_review=record['transcription_review'])


def read_snapshot():
    # Read a separate directory entry so Windows can replace viewer.json while it is open.
    pinned = WORK / f'.viewer-snapshot-{uuid4().hex}.json'
    pinned.hardlink_to(WORKING_EXPORT)
    try:
        return pinned.read_bytes()
    finally:
        pinned.unlink()


def supplemental_records(keys):
    for key in keys:
        if key in LEGACY_COLLECTIONS:
            continue
        manifest = read(source_manifest(key, WORK.parent))
        items = [item for item in manifest['items'] if item['collection'] == key]
        if not manifest.get('inventory_complete') or not items:
            raise ValueError(f'Complete and reconcile the source inventory for {key} before preparing a release.')
        yield from items


def source_links_only(archives):
    """Link to the source for flagged records and verified complete copies."""
    approved = {str(item['node']) for item in archives if carnegie_release_clearance(item)}
    restricted = {str(item['node']) for item in archives
                  if '/vocab/InC/' in ((item.get('reuse') or {}).get('url') or '')}
    restricted -= approved
    if restricted:
        carnegie_pages = {str(item['node']): len(item['pages']) for item in archives
                          if item['collection'] == 'carnegie'}
        flagged_cmu = restricted & carnegie_pages.keys()
        if flagged_cmu:
            mirrors = source_manifest('carnegie', WORK.parent).with_name('candidate-document-mirrors.json')
            restricted.update(row['power_id'] for row in read(mirrors)
                              if row['cmu_node'] in flagged_cmu and row['all_pages_within_threshold']
                              and carnegie_pages[row['cmu_node']] == row['matching_page_positions']
                              == carnegie_pages.get(row['power_id']))
    return restricted - approved


def prepare_scans(reader, keys):
    """Append a scans-only collection to the last verified public archive."""
    previous = read(ARCHIVE_BASELINE)
    digest = previous['manifest_sha256']
    target = SITE / MANIFEST
    candidates = (target, PINNED_ARCHIVE_MANIFEST)
    for path in candidates:
        if path.is_file() and sha256(payload := path.read_bytes()).hexdigest() == digest:
            break
    else:
        raise ValueError('The verified public archive manifest is unavailable locally.')
    baseline = json.loads(payload)
    if not keys or set(keys) & baseline['collections'].keys():
        raise ValueError('A scan-only addition requires a collection outside the published archive.')
    atomic_bytes(PINNED_ARCHIVE_MANIFEST, payload)
    intake = list(supplemental_records(keys))
    groups = duplicate_groups(WORK.parent, intake) if 'carnegie' in keys else {}
    retired = duplicate_targets(groups)
    excluded = DUPLICATE_SOURCE_NODES | retired.keys()
    sources = {str(item['node']): item for item in intake}
    archives = [item for item in intake if str(item['node']) not in excluded]
    restricted = source_links_only(intake) - excluded
    inventory = Store(WORK.parent / 'full-collection').latest('inventory')
    identifiers = read(WORK / 'public-catalogue-ids.json')
    rows, media, used = [], [], set(previous['ids'])
    for archive in archives:
        node, key = str(archive['node']), archive['collection']
        identifier = stable('ltr_', inventory['collection_id'], 'override:' + archive['group_key'])
        if identifier != archive['catalogue_id'] or identifier in used:
            raise ValueError(f'Unexpected stable archive identifier for {node}')
        identifiers[node] = identifier
        used.add(identifier)
        entry, citation = archive_entry(archive, identifier, {})
        if node in groups:
            add_duplicate_sources(citation, groups[node], sources)
        if node in restricted:
            citation.update(source_scan_pages=len(archive_pages(archive)), scan_access='source')
        else:
            entry['scans'] = untranscribed_scans(archive, inventory)
            if len(entry['scans']) != len(archive_pages(archive)):
                raise ValueError(f'Scan receipts are incomplete for {node}')
            entry['execution'] = 'Scans available'
        letter = reader.public_letter(entry)
        archive_root = source_manifest(key, WORK.parent).parent.resolve()
        for scan, raw_scan, receipt in zip(letter['scans'], entry['scans'], archive_pages(archive)):
            path = Path(scan['path'])
            source = (archive_root / receipt['file']).resolve()
            relative = reader.SCANS + scan['path']
            destination = SITE / relative
            if (len(path.parts) != 2 or path.parts[0] != COLLECTIONS[key]['batch'] or
                    not source.is_relative_to(archive_root) or not destination.resolve().is_relative_to(SITE.resolve())):
                raise ValueError(f'Unexpected staged scan path for {node}')
            destination.parent.mkdir(parents=True, exist_ok=True)
            if not destination.exists():
                data = source.read_bytes()
                if sha256(data).hexdigest() != raw_scan['sha256']:
                    raise ValueError(f'Archived source changed for {relative}')
                atomic_bytes(destination, data)
            if sha256(destination.read_bytes()).hexdigest() != raw_scan['sha256']:
                raise ValueError(f'Archive media changed for {relative}')
            scan['revision'] = raw_scan['sha256']
            media.append(relative)
        rows.append(dict(letter, archive_source=citation))
    if len(set(media)) != len(media):
        raise ValueError('Duplicate paths in the scan release.')
    existing = load_records(SITE / SUBPAGE, baseline)
    restricted.update(str(row['node']) for row in existing[0]
                      if existing[1][row['id']]['letter']['archive_source'].get('scan_access') == 'source')
    aliases = checked(SITE / SUBPAGE, baseline['directory']).get('aliases', {})
    aliases.update({sources[node]['catalogue_id']: sources[keep]['catalogue_id'] for node, keep in retired.items()})
    combined, files = build_archive(SITE / SUBPAGE, {'letters': rows}, [], [], existing=existing, aliases=aliases)
    archive_files = [f'{SUBPAGE}/{name}' for name in sorted(files - set(previous['files']))]
    collection_keys = tuple(combined['collections'])
    stage_layout(reader, SITE, collection_keys, keys)
    assets = [*media, *archive_files]
    staged = [*assets, MANIFEST]
    json_write(UPLOAD_PLAN, dict(
        assets=assets, entries=[], manifest=[MANIFEST], catalogue=[], scan_only=list(keys),
        source_manifests={key: sha256(source_manifest(key, WORK.parent).read_bytes()).hexdigest() for key in keys},
        archive_baseline_sha256=digest, collections=list(collection_keys),
        records=combined['records'], scans=combined['pages'], source_links_only=sorted(restricted),
        duplicate_decisions=decision_digest(WORK.parent) if 'carnegie' in keys else None,
        aliases=aliases,
        files_sha256={name: sha256((SITE / name).read_bytes()).hexdigest() for name in staged}))
    json_write(WORK / 'public-catalogue-ids.json', identifiers)
    print(f'Prepared {len(rows):,} catalogue rows, {len(media):,} JPEGs, and {len(restricted):,} records with source scan links.')


def add_duplicate_sources(citation, group, sources):
    alternates = citation.setdefault('alternate_sources', [])
    used = {citation['url'], *(item['url'] for item in alternates)}
    for node, pages in group['pages'].items():
        if node == group['keep']:
            continue
        source = sources[node]
        candidates = [dict(url=source['catalogue_url'], title=source['title'],
                           metadata=source.get('powerlibrary_metadata') or source['metadata'],
                           primary_page_positions=list(range(1, len(pages) + 1)))]
        candidates.extend({key: item[key] for key in ('url', 'title', 'metadata', 'primary_page_positions')}
                          for item in source.get('alternate_sources', ()))
        for item in candidates:
            if item['url'] not in used:
                alternates.append(item)
                used.add(item['url'])


def duplicate_reading(group, row, citation, sources, records, blocked):
    """Use the selected reading and summary with the retained scan sequence."""
    donor = group.get('reading')
    transfer = None
    if donor:
        source = sources[donor['node']]
        identifier = source['catalogue_id']
        reading = records.get(identifier, {})
        if (donor['node'] in blocked or reading.get('execution') != 'complete'
                or reading_digest(reading) != donor['digest']):
            raise ValueError(f"Selected Carnegie transcription changed or is unavailable for {donor['node']}")
        check_snapshot_scans(source, reading)
        row, images = project_reading(row, reading)
        transfer = identifier, images
        citation['transcription_source'] = source['catalogue_url']
    summary = group.get('summary')
    if summary and all(node not in blocked and summary_digest(records.get(sources[node]['catalogue_id'], {})) == digest
                       for node, digest in summary['basis'].items()):
        row['summary'] = summary['text']
    return row, transfer


def public_connections(export, public_ids, include_text, aliases, transfers):
    confirmed, references = {}, []
    for link in export.get('links', []):
        if link['status'] != 'confirmed':
            continue
        source, target = link['from_letter'], link['to_letter']
        first, second = aliases.get(source, source), aliases.get(target, target)
        if first == second or not {first, second} <= public_ids:
            continue
        key = first, second, link['relation']
        if key in confirmed and (source, target) != (first, second):
            continue
        evidence = link.get('evidence', [])
        if first in transfers and source == transfers[first][0]:
            evidence = remap_images(evidence, transfers[first][1])
        elif source != first or first not in include_text or first in transfers:
            evidence = []
        confirmed[key] = dict(link, from_letter=first, to_letter=second, evidence=evidence)
    for reference in export.get('unresolved', []):
        source = reference['from_letter']
        first = aliases.get(source, source)
        if first not in include_text or reference['reference']['certainty'] != 'explicit':
            continue
        if first in transfers and source == transfers[first][0]:
            detail = remap_images(reference['reference'], transfers[first][1])
            references.append(dict(reference, from_letter=first, reference=detail))
        elif source == first and first not in transfers:
            references.append(reference)
    return list(confirmed.values()), references


def prepare(reader, *, require_all_pages=False, snapshot=False, include_collections=()):
    payload = read_snapshot() if snapshot else WORKING_EXPORT.read_bytes()
    export = json.loads(payload)
    if export.get('schema_version') != 1:
        raise ValueError('Unsupported correspondence viewer export')
    ids_file = WORK / 'public-catalogue-ids.json'
    inventory = Store(WORK.parent / 'full-collection').latest('inventory')
    if snapshot:
        issued_ids = read(ids_file)
    else:
        inventory_ids = {r['group_key']: r['letter_id'] for r in inventory['letters'] if r['active']}
    original = read(BASELINE)
    copy_evidence = {node: pair['evidence'] for pair in read(WORK / 'copy-evidence.json') for node in pair['nodes']}
    source_dir = WORK / 'batch-publication-source'
    previous_archive = read(ARCHIVE_BASELINE) if ARCHIVE_BASELINE.exists() else {}
    collection_keys = tuple(dict.fromkeys((*published_collections(previous_archive), *include_collections)))
    batches = {COLLECTIONS[key]['batch'] for key in collection_keys}
    records = {r['letter_id']: r for r in export['letters'] if r['active'] and r['hints'].get('folder') in batches}
    previous = {r['letter_id']: r for f in original['folders'] if f['name'] in batches for r in f['letters']}
    if snapshot and not previous_archive.get('manifest_sha256'):
        raise ValueError('A verified public archive is required before publishing a snapshot')
    old_scans = {s['path']: s.get('revision') for row in previous.values() for s in row['scans']}
    old_scans.update(previous_archive.get('scans', {}))
    public_id_map, citations, include_text, new_entries = {}, {}, set(), []
    issued = set()
    archives = all_records()
    if len(archives) != 1142 or any(not item.get('source_archive_id') or item.get('inventory_error') for item in archives):
        raise ValueError('Both archive inventories must be reconciled before the bulk catalogue release')
    supplemental = list(supplemental_records(collection_keys))
    groups = duplicate_groups(WORK.parent, supplemental) if 'carnegie' in collection_keys else {}
    retired = duplicate_targets(groups)
    excluded = DUPLICATE_SOURCE_NODES | retired.keys()
    sources = {str(item['node']): item for item in supplemental}
    aliases = {sources[node]['catalogue_id']: sources[keep]['catalogue_id'] for node, keep in retired.items()}
    if any(aliases.get(old) != aliases.get(keep, keep) for old, keep in previous_archive.get('aliases', {}).items()):
        raise ValueError('A published duplicate decision is missing. Restore the Carnegie duplicate decisions.')
    duplicate_scan_paths = {relative_page_path(item, page) for item in supplemental
                            if str(item['node']) in excluded for page in archive_pages(item)}
    blocked = source_links_only([*archives, *supplemental])
    if snapshot:
        released_ids = set(previous_archive['ids'])
        # A reading snapshot retains the live scan coverage. A regular release can add media.
        blocked.update(str(item['node']) for item in supplemental
                       if item['catalogue_id'] in released_ids
                       and not any(relative_page_path(item, page) in old_scans for page in archive_pages(item)))
    restricted = blocked - excluded
    if any(keep in restricted and any(relative_page_path(sources[node], page) in old_scans
                                      for node in group['pages'] for page in sources[node]['pages'])
           for keep, group in groups.items()):
        raise ValueError('Consolidation would replace hosted scans with source links')
    archives.extend(item for item in supplemental if str(item['node']) not in excluded)
    expected_pages = sum(len(archive['pages']) for archive in archives if str(archive['node']) not in restricted)
    if any(not item.get('source_archive_id') or item.get('inventory_error') for item in archives):
        raise ValueError('Resolve source identity and manifest errors before preparing the archive release')
    transfers, source_records = {}, {}
    for archive in archives:
        if snapshot:
            identifier = issued_ids.get(archive['node'])
            if not identifier or (archive['collection'] in LEGACY_COLLECTIONS and identifier not in records):
                raise ValueError(f'CMU item {archive["node"]} is missing from the snapshot')
            if identifier in records:
                check_snapshot_scans(archive, records[identifier])
        else:
            group = 'override:' + archive.get('group_key', 'cmu-' + archive['source_archive_id'])
            identifier = stable('ltr_', inventory['collection_id'], group)
            if inventory_ids.get(group, identifier) != identifier:
                raise ValueError(f'Unexpected archival identifier {identifier}')
        if identifier in issued:
            raise ValueError(f'Unexpected or duplicate archival identifier {identifier}')
        issued.add(identifier)
        public_id_map[archive['node']] = identifier
        row, citation = archive_entry(archive, identifier, copy_evidence)
        citations[identifier] = citation
        current = records.get(identifier, {})
        node = str(archive['node'])
        group = groups.get(node)
        if group:
            add_duplicate_sources(citation, group, sources)
        if node in restricted:
            citation.update(source_scan_pages=len(archive_pages(archive)), scan_access='source')
            source_records[identifier] = archive
        elif current.get('execution') == 'complete':
            row = deepcopy(current)
        else:
            row['scans'] = deepcopy(current['scans']) if snapshot and current else untranscribed_scans(archive, inventory)
            if row['scans']:
                row['execution'] = 'Scans available'
        if group and node not in restricted:
            row, transfer = duplicate_reading(group, row, citation, sources, records, blocked)
            if transfer:
                transfers[identifier] = transfer
        if row['execution'] == 'complete':
            include_text.add(identifier)
            if corrected_date := catalogue_dates(archive)[1]:
                row['hints']['date'] = corrected_date
        for scan in row['scans']:
            relative = Path(scan['path'])
            target = source_dir / relative
            batch = COLLECTIONS[archive['collection']]['batch']
            if relative.parts[0] != batch or not target.resolve().is_relative_to(source_dir.resolve()):
                raise ValueError(f'Unexpected scan path {relative}')
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                shutil.copyfile(DRIVE / relative, target)
            if sha256(target.read_bytes()).hexdigest() != scan['sha256']:
                raise ValueError(f'JPEG changed during staging: {relative}')
        if previous.get(identifier, {}).get('scans') and not row['scans']:
            raise ValueError(f'A previously published scan would disappear from {identifier}')
        new_entries.append(row)
    public_ids = set(public_id_map.values())
    confirmed, references = public_connections(export, public_ids, include_text, aliases, transfers)
    json_write(source_dir / 'Correspondence_viewer.json',
               dict(schema_version=1, letters=new_entries, links=confirmed, unresolved=references))
    reader.ASSETS = ()
    reader.HOMEPAGE_EXTRAS = ()
    scans = reader.prepare(source_dir, SITE)
    if require_all_pages and len(scans) != expected_pages:
        raise ValueError(f'The full batch expects {expected_pages:,} JPEGs. The prepared release contains {len(scans):,}.')
    data = read(SITE / reader.CATALOGUE)
    for published, reference in zip(data['unresolved'], references, strict=True):
        source = reference['reference']
        published['reference'].update(reader.fields(source, 'kind date_as_written date_normalized date_precision'),
                                      evidence=reader.evidence(source.get('evidence', [])))
    new_paths = set()
    letters = [letter for folder in data['folders'] for letter in folder['letters']]
    for letter in letters:
        identifier = letter['letter_id']
        letter['archive_source'] = citations[identifier]
        if identifier in source_records:
            add_source_transcription(letter, source_records[identifier], records.get(identifier, {}))
            if letter['pages']:
                include_text.add(identifier)
        for scan in letter['scans']:
            if old_scans.get(scan['path']) != scan.get('revision'):
                new_paths.add(reader.SCANS + scan['path'])
    if previous_archive and set(old_scans) - duplicate_scan_paths - {scan['path'] for row in letters for scan in row['scans']}:
        raise ValueError('A previously published archive scan would disappear')
    published_readings = set(previous_archive.get('transcribed_ids', ()))
    if any(keep not in include_text for old, keep in aliases.items() if old in published_readings):
        raise ValueError('Consolidation would drop a published transcription')
    if snapshot and (new_paths or published_readings - include_text - aliases.keys()):
        raise ValueError('The snapshot changes published scans or drops a published reading. Prepare a regular release instead.')
    manifest, archive_files = build_archive(SITE / SUBPAGE, {'letters': letters}, data['links'], data['unresolved'],
                                           aliases=aliases)
    merged = dict(original, folders=[f for f in original['folders'] if f['name'] not in batches],
                  links=[link for link in original['links'] if link['from_letter'] not in public_ids],
                  unresolved=[ref for ref in original['unresolved'] if ref['from_letter'] not in public_ids])
    reader.write_changed(SITE / reader.CATALOGUE, reader.json_bytes(merged))
    if not snapshot:
        json_write(ids_file, public_id_map)
    stage_layout(reader, SITE, collection_keys)
    new_archive_files = archive_files - set(previous_archive.get('files', []))
    sources = [*[scan for scan in scans if scan in new_paths],
               *[f'{SUBPAGE}/{file}' for file in sorted(new_archive_files)]]
    catalogue = [reader.CATALOGUE] if not snapshot and (SITE / reader.CATALOGUE).read_bytes() != BASELINE.read_bytes() else []
    manifest_changed = sha256((SITE / MANIFEST).read_bytes()).hexdigest() != previous_archive.get('manifest_sha256')
    manifest_files = [MANIFEST] if manifest_changed else []
    approved_files = {name: sha256((SITE / name).read_bytes()).hexdigest()
                      for name in [*sources, *manifest_files, *catalogue]}
    if snapshot:
        atomic_bytes(FROZEN_EXPORT, payload)
    json_write(UPLOAD_PLAN, dict(baseline_sha256=sha256(BASELINE.read_bytes()).hexdigest(),
                       archive_baseline_sha256=previous_archive.get('manifest_sha256'), assets=sources,
                       manifest=manifest_files, entries=[], catalogue=catalogue, files_sha256=approved_files,
                       export_sha256=sha256(payload).hexdigest(), snapshot=snapshot,
                       exported_at=export.get('exported_at'),
                       collections=list(collection_keys), records=manifest['records'], scans=manifest['pages'],
                       source_links_only=sorted(restricted), aliases=aliases,
                       source_transcriptions=sorted(source_records.keys() & include_text),
                       duplicate_decisions=decision_digest(WORK.parent) if 'carnegie' in collection_keys else None))
    print(f'Prepared {len(new_entries)} source records, {len(include_text)} transcripts, and {len(scans)} JPEGs. '
          f'{len(new_paths)} new JPEGs and {len(new_archive_files)} new archive JSON files. '
          'The current reader layout will be rebuilt at publication.')


def verify_release(*, publish=False):
    previous = read(ARCHIVE_BASELINE) if ARCHIVE_BASELINE.exists() else {}
    plan = read(UPLOAD_PLAN)
    command = [sys.executable, str(PROJECT / 'scripts/verify_cmu_release.py'), '--require-all-pages']
    if plan.get('scan_only'):
        command.append('--scan-only')
    subprocess.run(command, check=True)
    verified = read(ARCHIVE_BASELINE)
    print(f"Archive verification complete. The index contains {len(verified['transcribed_ids']):,} transcriptions.",
          flush=True)
    due = maintain(WORK, SITE / SUBPAGE, previous, verified, publish=False)
    if not plan.get('snapshot'):
        print('Refreshing the local collection manifest.', flush=True)
        subprocess.run([sys.executable, str(WORK / 'batch.py'), 'manifest'], check=True)
    if publish:
        print(f'Publication complete. {due:,} archive JSON {"file" if due == 1 else "files"} due for cleanup.',
              flush=True)
        return due


def automatic_cleanup():
    # A channel timeout alone cannot bound connection setup or a series of slow SFTP reads.
    print(f'Starting a short cleanup pass (about {AUTO_SECONDS} seconds).', flush=True)
    try:
        subprocess.run([sys.executable, str(PROJECT / 'scripts/publish_cmu_release.py'), 'cleanup', '--automatic'],
                       check=True, timeout=AUTO_SECONDS + 10)
    except subprocess.TimeoutExpired:
        print('Automatic cleanup timed out. The publication is verified. Run -Cleanup to resume.', flush=True)
    except subprocess.CalledProcessError:
        print('Automatic cleanup stopped. The publication is verified. Check the error before retrying -Cleanup.',
              flush=True)


def live_archive_digest():
    import requests

    response = requests.get('https://cmbirds.org/' + MANIFEST,
                            headers={'Cache-Control': 'no-cache'}, timeout=20)
    response.raise_for_status()
    return sha256(response.content).hexdigest()


def publication_plan(publisher, latest):
    if not latest:
        return read(UPLOAD_PLAN)

    plan = read(UPLOAD_PLAN) if UPLOAD_PLAN.exists() else {}
    verified = read(ARCHIVE_BASELINE) if ARCHIVE_BASELINE.exists() else {}
    baseline = verified.get('manifest_sha256')
    target = plan.get('files_sha256', {}).get(MANIFEST)
    if plan and not (target and target == baseline):
        # An explicitly prepared full or scan-only release can introduce new scans or collections.
        # A snapshot prepared before text-only publication may have the same export hash.
        old_projection = ('source_transcriptions' not in plan and
                          CARNEGIE_APPROVED_LETTERS.keys() & set(plan.get('source_links_only', ())))
        if not plan.get('snapshot') or (not old_projection and sha256(read_snapshot()).hexdigest() == plan['export_sha256']):
            return plan
        if target:
            live = live_archive_digest()
            if live == target:
                print('Finishing the snapshot whose manifest is already live. Run -Publish again for later readings.')
                return plan
            if live != baseline:
                raise ValueError('The live archive manifest differs from the verified baseline and prepared snapshot.')

    prepare(publisher, require_all_pages=True, snapshot=True)
    return read(UPLOAD_PLAN)


def release(publisher, args):
    if publisher.CATALOGUE != f'{LETTERS}/catalogue.json':
        raise ValueError('Update the website publisher to the current correspondence paths before staging or publishing.')
    if args.action == 'prepare':
        if args.scan_only:
            prepare_scans(publisher, args.include_collection)
        else:
            prepare(publisher, require_all_pages=args.require_all_pages, snapshot=args.snapshot,
                    include_collections=args.include_collection)
    elif args.action == 'prepare-layout':
        stage_layout(publisher, SITE)
        print('\n'.join(LAYOUT_FILES))
    elif args.action == 'publish-layout':
        publish_layout(publisher)
    elif args.action == 'verify':
        verify_release()
    else:
        plan = publication_plan(publisher, getattr(args, 'latest', False))
        allowed_asset = rf'{re.escape(SUBPAGE)}/{ASSET}'
        folders = '|'.join(sorted({re.escape(COLLECTIONS[key]['batch'])
                                   for key in plan.get('collections', LEGACY_COLLECTIONS)}))
        if (plan['catalogue'] not in ([], [publisher.CATALOGUE]) or plan['manifest'] not in ([], [MANIFEST]) or
            any(name not in ENTRY_FILES for name in plan['entries']) or not all(
            name in LAYOUT_FILES or re.fullmatch(allowed_asset, name) or
            re.fullmatch(rf'scans/Correspondence/(?:{folders})/[^/\\]+\.jpg', name)
            for name in plan['assets']
        )):
            raise ValueError('Unexpected public upload path')
        verified = read(ARCHIVE_BASELINE) if ARCHIVE_BASELINE.exists() else {}
        target_manifest = plan['files_sha256'].get(MANIFEST)
        if target_manifest and target_manifest == verified.get('manifest_sha256'):
            raise ValueError('This archive release is already verified. Run -Publish to pick up the latest transcriptions.')
        decision_collections = plan.get('scan_only') or plan.get('collections', LEGACY_COLLECTIONS)
        if ('carnegie' in decision_collections
                and plan.get('duplicate_decisions') != decision_digest(WORK.parent)):
            raise ValueError('Carnegie duplicate decisions changed after staging. Prepare a fresh release.')
        if plan.get('scan_only'):
            for key, expected in plan['source_manifests'].items():
                if sha256(source_manifest(key, WORK.parent).read_bytes()).hexdigest() != expected:
                    raise ValueError(f'{key} intake changed after scan release staging.')
        else:
            verify_staged_export(plan, WORKING_EXPORT, FROZEN_EXPORT)
        # Older plans can contain a saved layout. Only the approved data files are reused.
        data_assets = [name for name in plan['assets'] if name not in LAYOUT_FILES]
        paths = set(data_assets + plan['manifest'] + plan['catalogue'])
        if paths != set(plan['files_sha256']).difference(LAYOUT_FILES) or any(
            sha256((SITE / name).read_bytes()).hexdigest() != plan['files_sha256'][name] for name in paths
        ):
            raise ValueError('The staged release files changed. Prepare a fresh release.')
        if plan.get('snapshot') and (plan['entries'] or plan['catalogue'] or
                                     any(not re.fullmatch(allowed_asset, name) for name in plan['assets'])):
            raise ValueError('A transcription snapshot plan may contain archive data only')
        stage_layout(publisher, SITE, plan.get('collections'), plan.get('scan_only', ()))
        homepage = []
        if args.action == 'publish':
            import requests
            if plan['catalogue']:
                live_response = requests.get('https://cmbirds.org/' + publisher.CATALOGUE,
                                             headers={'Cache-Control': 'no-cache'}, timeout=20)
                live_response.raise_for_status()
                if sha256(live_response.content).hexdigest() not in {plan['baseline_sha256'], plan['files_sha256'][publisher.CATALOGUE]}:
                    raise ValueError('The live catalogue changed after staging')
            previous_digest = plan['archive_baseline_sha256']
            if previous_digest:
                if live_archive_digest() not in {previous_digest, plan['files_sha256'].get(MANIFEST)}:
                    raise ValueError('The live archive manifest changed after staging')
            if not plan.get('snapshot'):
                home = requests.get('https://cmbirds.org/', headers={'Cache-Control': 'no-cache'}, timeout=20)
                home.raise_for_status()
                original_homepage = home.content.decode('utf-8')
                updated_homepage = homepage_entry(original_homepage, plan.get('collections', LEGACY_COLLECTIONS),
                                                  plan.get('scan_only', ()))
                if updated_homepage != original_homepage:
                    publisher.write_changed(SITE / 'index.html', updated_homepage.encode('utf-8'))
                    homepage = ['index.html']
        command, env = publisher_connection(publisher)
        reader_assets = [name for name in LAYOUT_FILES if name not in ENTRY_FILES]
        batches = [('Archive scans, immutable records, and search shards', data_assets),
                   ('CMU reader assets', reader_assets),
                   ('Archive manifest', plan['manifest']),
                   ('Existing correspondence catalogue', plan['catalogue']),
                   ('Reader entry pages', ENTRY_FILES)]
        publisher.transfer_batches(SITE, [(label, paths) for label, paths in batches if paths],
                                   args.action == 'dry-run', command, publisher.DESTINATION, env)
        if homepage:
            current = requests.get('https://cmbirds.org/', headers={'Cache-Control': 'no-cache'}, timeout=20)
            current.raise_for_status()
            if current.content != home.content:
                raise ValueError('The homepage changed during publication. The archive is live. Reconcile its homepage links in the website project.')
            publisher.transfer_batches(SITE, [('Homepage archive entry', homepage)], False, command, publisher.DESTINATION, env)
        if args.verify:
            return verify_release(publish=True)


def run_release(args):
    with lock(WORK / 'website-release.lock'):
        if args.action == 'cleanup':
            maintain(WORK, SITE / SUBPAGE, {}, read(ARCHIVE_BASELINE), publish=True, automatic=args.automatic)
            return
        import publish_webpage as publisher
        due = release(publisher, args)
    # The cleanup process takes the same lock and rechecks the current verified inventory.
    if args.action == 'publish' and due:
        automatic_cleanup()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'dry-run', 'publish', 'verify', 'prepare-layout', 'publish-layout',
                                           'cleanup'])
    parser.add_argument('--automatic', action='store_true', help='Limit cleanup time after publication')
    parser.add_argument('--require-all-pages', action='store_true')
    parser.add_argument('--snapshot', action='store_true', help='Stage completed readings during transcription')
    parser.add_argument('--scan-only', action='store_true', help='Append scan access to the verified public archive')
    parser.add_argument('--include-collection', choices=COLLECTIONS, action='append', default=[],
                        help='Include an additional reconciled collection when preparing a full release')
    parser.add_argument('--verify', action='store_true', help='Verify before releasing the publication lock')
    parser.add_argument('--latest', action='store_true', help='Prepare the latest saved transcription export for publication')
    args = parser.parse_args()
    if args.automatic and args.action != 'cleanup':
        parser.error('--automatic requires cleanup')
    if args.snapshot and args.action != 'prepare':
        parser.error('--snapshot requires prepare')
    if args.scan_only and (args.action != 'prepare' or args.snapshot or not args.include_collection):
        parser.error('--scan-only requires prepare with --include-collection')
    if args.include_collection and (args.action != 'prepare' or args.snapshot):
        parser.error('--include-collection requires a full prepare')
    if args.verify and args.action != 'publish':
        parser.error('--verify requires publish')
    if args.latest and args.action != 'publish':
        parser.error('--latest requires publish')
    sys.path.insert(0, str(WEBSITE))
    run_release(args)
