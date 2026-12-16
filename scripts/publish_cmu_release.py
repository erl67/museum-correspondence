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
from scripts.cmu_publication import build as build_archive
from scripts.cmu_publication import published_reading_ids, verify_staged_export
from scripts.cmu_reader import homepage_entry, reader_analytics, reader_index, reader_script

from batch import all_records, filename_stem, item_pages, public_basis
from collect import json_write
from publish_pilot import BATCH, DRIVE, READER, WEBSITE, attribution, read


SITE = WORK / 'batch-site'
WORKING_EXPORT = WORK.parent / 'full-exports' / 'viewer.json'
FROZEN_EXPORT = WORK / 'publication-viewer-snapshot.json'
UPLOAD_PLAN = WORK / 'batch-website-upload.json'
SUBPAGE = 'letter-reader/diplodocus-and-earl-douglass'
SUBPAGE_FILES = tuple(f'{SUBPAGE}/{name}' for name in ('index.html', 'catalogue.css', 'catalogue.js', 'archive-data.js'))
SUBPAGE_SOURCE = PROJECT / 'website' / SUBPAGE
READER_INDEX = 'letter-reader/index.html'
ANALYTICS = SUBPAGE + '/analytics.js'
LAYOUT_FILES = (*SUBPAGE_FILES, READER, READER_INDEX, ANALYTICS)
ENTRY_FILES = (SUBPAGE + '/index.html', READER_INDEX)
MANIFEST = SUBPAGE + '/manifest.json'
BASELINE = WORK / 'source' / 'live-catalogue-verified.json'
ARCHIVE_BASELINE = WORK / 'source' / 'live-archive-verified.json'
ATLAS_84 = 'https://ericlaslo.com/birds/atlas/?layer=paleontology-types&record=84'
ATLAS_94 = 'https://ericlaslo.com/birds/atlas/?layer=paleontology-axial&record=94'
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
    kind = TYPE.get(node, ', '.join(meta.get('Genre', [])))
    archive_date = ', '.join(meta.get('Date', []))
    citation = dict(attribution(archive), genre=kind, date=archive_date, series=', '.join(meta.get('Series', [])),
                    clearance=public_basis(archive)['publication_basis'],
                    holding=' · '.join(f'{which} {meta[f"{which} Number"][0]}' for which in ('Box', 'Folder', 'Document')
                                       if meta.get(f'{which} Number')))
    match = re.search(r'_(\d{8}|\d{6}|\d{4}|undated)(?:-[a-z]+)?$', filename_stem(archive))
    date = match[1] if match and match[1] != 'undated' else None
    if date:
        date = '-'.join([date[:4], *[date[i:i+2] for i in range(4, len(date), 2)]])
    hints = dict(folder=BATCH, date=date)
    title = archive['title'].split(' -- ')[-1]
    people = re.split(r'\s+to\s+', title, maxsplit=1, flags=re.I)
    if kind.lower() in {'correspondence', 'telegrams', 'annual report in letter form'} and len(people) == 2:
        hints.update(sender=people[0], recipient=people[1])
    if node in FIELD_EVIDENCE:
        citation['field_evidence'] = FIELD_EVIDENCE[node]
    if node in copy_evidence:
        citation['field_evidence'] = copy_evidence[node]
    if node == '86663':
        citation['context_link'] = ATLAS_94
        citation['context_label'] = 'Collection Atlas CM 94 · 1900 field-season context'
    if node == '86654':
        citation['context_link'] = ATLAS_84
        citation['context_label'] = 'Collection Atlas CM 84 · 1899 Diplodocus skeleton'
    return dict(letter_id=identifier, active=True, execution='Archive record', grouping='archive',
                hints=hints, metadata={}, scans=[], pages=[], translations=[], notes=[], summary=archive['title']), citation


def stage_layout(reader, site):
    baseline = (WORK / 'public-site' / READER).read_text(encoding='utf-8')
    reader.write_changed(site / READER, reader_script(baseline).encode('utf-8'))
    for name in SUBPAGE_FILES:
        reader.write_changed(site / name, (SUBPAGE_SOURCE / Path(name).name).read_bytes())
    index = (WORK / 'source' / 'live-reader-index-before.html').read_text(encoding='utf-8')
    reader.write_changed(site / READER_INDEX, reader_index(index).encode('utf-8'))
    analytics = subprocess.check_output(['git', '-C', str(WEBSITE), 'show', 'HEAD:dist/assets/analytics.js'])
    reader.write_changed(site / ANALYTICS, reader_analytics(analytics.decode('utf-8')).encode('utf-8'))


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
        batches = [('CMU reader scripts and styles', assets), ('CMU reader entry pages', ENTRY_FILES)]
        publisher.transfer_batches(site, batches, False, command, publisher.DESTINATION, env, list_files=True)


def untranscribed_scans(archive, inventory):
    pages = item_pages(archive)
    if not pages or any(not page.get('drive_path') or not page.get('sha256') for page in pages):
        return []
    scans = []
    for page in pages:
        path = page.get('drive_relative_path') or f'{BATCH}/{Path(page["drive_path"]).name}'
        scans.append(dict(image_id=stable('img_', inventory['collection_id'], path), path=path,
                          filename=Path(path).name, order=page['position'], status='ready',
                          size=page['bytes'], sha256=page['sha256']))
    return scans


def check_snapshot_scans(archive, record):
    fields = ('path', 'sha256', 'size', 'order')
    expected = [(page.get('drive_relative_path') or f'{BATCH}/{Path(page["drive_path"]).name}',
                 page['sha256'], page['bytes'], page['position']) for page in item_pages(archive)]
    actual = [tuple(scan.get(key) for key in fields) for scan in record.get('scans', []) if scan['status'] == 'ready']
    if not expected or actual != expected:
        raise ValueError(f'Snapshot scans do not match the archived page order for CMU item {archive["node"]}')


def read_snapshot():
    # Read a separate directory entry so Windows can replace viewer.json while it is open.
    pinned = WORK / f'.viewer-snapshot-{uuid4().hex}.json'
    pinned.hardlink_to(WORKING_EXPORT)
    try:
        return pinned.read_bytes()
    finally:
        pinned.unlink()


def prepare(reader, *, require_all_pages=False, snapshot=False):
    payload = read_snapshot() if snapshot else WORKING_EXPORT.read_bytes()
    export = json.loads(payload)
    if export.get('schema_version') != 1:
        raise ValueError('Unsupported correspondence viewer export')
    ids_file = WORK / 'public-catalogue-ids.json'
    if snapshot:
        issued_ids = read(ids_file)
    else:
        inventory = Store(WORK.parent / 'full-collection').latest('inventory')
        inventory_ids = {r['group_key']: r['letter_id'] for r in inventory['letters'] if r['active']}
    original = read(BASELINE)
    copy_evidence = {node: pair['evidence'] for pair in read(WORK / 'copy-evidence.json') for node in pair['nodes']}
    source_dir = WORK / 'batch-publication-source'
    records = {r['letter_id']: r for r in export['letters'] if r['active'] and r['hints'].get('folder') == BATCH}
    previous = {r['letter_id']: r for f in original['folders'] if f['name'] == BATCH for r in f['letters']}
    previous_archive = read(ARCHIVE_BASELINE) if ARCHIVE_BASELINE.exists() else {}
    if snapshot and not previous_archive.get('manifest_sha256'):
        raise ValueError('A verified public archive is required before publishing a snapshot')
    old_scans = {s['path']: s.get('revision') for row in previous.values() for s in row['scans']}
    old_scans.update(previous_archive.get('scans', {}))
    public_id_map, citations, include_text, new_entries = {}, {}, set(), []
    archives = all_records()
    if len(archives) != 1142 or any(not item.get('source_archive_id') or item.get('inventory_error') for item in archives):
        raise ValueError('Both archive inventories must be reconciled before the bulk catalogue release')
    for archive in archives:
        if snapshot:
            identifier = issued_ids.get(archive['node'])
            if identifier not in records:
                raise ValueError(f'CMU item {archive["node"]} is missing from the snapshot')
            check_snapshot_scans(archive, records[identifier])
        else:
            group = 'override:cmu-' + archive['source_archive_id']
            identifier = stable('ltr_', inventory['collection_id'], group)
            if inventory_ids.get(group, identifier) != identifier:
                raise ValueError(f'Unexpected archival identifier {identifier}')
        if identifier in public_id_map.values():
            raise ValueError(f'Unexpected or duplicate archival identifier {identifier}')
        public_id_map[archive['node']] = identifier
        row, citation = archive_entry(archive, identifier, copy_evidence)
        citations[identifier] = citation
        current = records.get(identifier, {})
        if current.get('execution') == 'complete':
            include_text.add(identifier)
            row = deepcopy(current)
        else:
            row['scans'] = deepcopy(current['scans']) if snapshot else untranscribed_scans(archive, inventory)
            if row['scans']:
                row['execution'] = 'Scans available'
        for scan in row['scans']:
            relative = Path(scan['path'])
            target = source_dir / relative
            if relative.parts[0] != BATCH or not target.resolve().is_relative_to(source_dir.resolve()):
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
    confirmed = [link for link in export.get('links', []) if link['status'] == 'confirmed' and
                 {link['from_letter'], link['to_letter']} <= public_ids]
    for link in confirmed:
        if link['from_letter'] not in include_text:
            link['evidence'] = []
    references = [reference for reference in export.get('unresolved', [])
                  if reference['from_letter'] in include_text and reference['reference']['certainty'] == 'explicit']
    json_write(source_dir / 'Correspondence_viewer.json',
               dict(schema_version=1, letters=new_entries, links=confirmed, unresolved=references))
    reader.ASSETS = ()
    reader.HOMEPAGE_EXTRAS = ()
    scans = reader.prepare(source_dir, SITE)
    if require_all_pages and len(scans) != 2216:
        raise ValueError(f'The full batch expects 2,216 JPEGs. The prepared release contains {len(scans):,}.')
    data = read(SITE / reader.CATALOGUE)
    for published, reference in zip(data['unresolved'], references, strict=True):
        source = reference['reference']
        published['reference'].update(reader.fields(source, 'kind date_as_written date_normalized date_precision'),
                                      evidence=reader.evidence(source.get('evidence', [])))
    folder, = data['folders']
    folder.update(archive_catalogue=True, is_latest=False)
    new_paths = set()
    for letter in folder['letters']:
        letter['archive_source'] = citations[letter['letter_id']]
        for scan in letter['scans']:
            if old_scans.get(scan['path']) != scan.get('revision'):
                new_paths.add(reader.SCANS + scan['path'])
    manifest, archive_files = build_archive(SITE / SUBPAGE, folder, data['links'], data['unresolved'])
    if previous_archive and set(old_scans) - {scan['path'] for row in folder['letters'] for scan in row['scans']}:
        raise ValueError('A previously published archive scan would disappear')
    if snapshot and (new_paths or published_reading_ids(SITE / SUBPAGE, previous_archive) - include_text):
        raise ValueError('The snapshot changes published scans or drops a published reading. Prepare a regular release instead.')
    merged = dict(original, folders=[f for f in original['folders'] if f['name'] != BATCH],
                  links=[link for link in original['links'] if link['from_letter'] not in public_ids],
                  unresolved=[ref for ref in original['unresolved'] if ref['from_letter'] not in public_ids])
    reader.write_changed(SITE / reader.CATALOGUE, reader.json_bytes(merged))
    if not snapshot:
        json_write(ids_file, public_id_map)
        stage_layout(reader, SITE)
    new_archive_files = archive_files - set(previous_archive.get('files', []))
    previous_layout = previous_archive.get('layout', {})
    changed_layout = [name for name in LAYOUT_FILES if not snapshot
                      and previous_layout.get(name) != sha256((SITE / name).read_bytes()).hexdigest()]
    sources = [*[scan for scan in scans if scan in new_paths],
               *[f'{SUBPAGE}/{file}' for file in sorted(new_archive_files)],
               *[file for file in changed_layout if file not in ENTRY_FILES]]
    catalogue = [reader.CATALOGUE] if not snapshot and (SITE / reader.CATALOGUE).read_bytes() != BASELINE.read_bytes() else []
    manifest_changed = sha256((SITE / MANIFEST).read_bytes()).hexdigest() != previous_archive.get('manifest_sha256')
    entry_files = [name for name in ENTRY_FILES if name in changed_layout]
    manifest_files = [MANIFEST] if manifest_changed else []
    approved_files = {name: sha256((SITE / name).read_bytes()).hexdigest()
                      for name in [*sources, *entry_files, *manifest_files, *catalogue]}
    if snapshot:
        atomic_bytes(FROZEN_EXPORT, payload)
    json_write(UPLOAD_PLAN, dict(baseline_sha256=sha256(BASELINE.read_bytes()).hexdigest(),
                       archive_baseline_sha256=previous_archive.get('manifest_sha256'), assets=sources,
                       manifest=manifest_files, entries=entry_files, catalogue=catalogue, files_sha256=approved_files,
                       export_sha256=sha256(payload).hexdigest(), snapshot=snapshot,
                       exported_at=export.get('exported_at'),
                       records=manifest['records'], scans=manifest['pages']))
    print(f'Prepared {len(new_entries)} source records, {len(include_text)} transcripts, and {len(scans)} JPEGs. '
          f'{len(new_paths)} new JPEGs, {len(new_archive_files)} new archive JSON files, and {len(changed_layout)} updated reader files.')


def verify_release():
    plan = read(UPLOAD_PLAN)
    command = [sys.executable, str(PROJECT / 'scripts/verify_cmu_release.py'), '--require-all-pages']
    if plan.get('snapshot'):
        command.append('--archive-only')
    subprocess.run(command, check=True)
    if not plan.get('snapshot'):
        subprocess.run([sys.executable, str(WORK / 'batch.py'), 'manifest'], check=True)


def release(publisher, args):
    if args.action == 'prepare':
        prepare(publisher, require_all_pages=args.require_all_pages, snapshot=args.snapshot)
    elif args.action == 'prepare-layout':
        stage_layout(publisher, SITE)
        print('\n'.join(LAYOUT_FILES))
    elif args.action == 'publish-layout':
        publish_layout(publisher)
    elif args.action == 'verify':
        verify_release()
    else:
        plan = read(UPLOAD_PLAN)
        allowed_asset = rf'{re.escape(SUBPAGE)}/data/(?:list|record|terms)-[a-f0-9]{{64}}\.json'
        if (plan['catalogue'] not in ([], [publisher.CATALOGUE]) or plan['manifest'] not in ([], [MANIFEST]) or
            any(name not in ENTRY_FILES for name in plan['entries']) or not all(
            name in LAYOUT_FILES or re.fullmatch(allowed_asset, name) or
            re.fullmatch(r'scans/Correspondence/Diplodocus and Earl Douglass/[^/]+\.jpg', name)
            for name in plan['assets']
        )):
            raise ValueError('Unexpected public upload path')
        verify_staged_export(plan, WORKING_EXPORT, FROZEN_EXPORT)
        paths = set(plan['assets'] + plan['entries'] + plan['manifest'] + plan['catalogue'])
        if paths != set(plan['files_sha256']) or any(
            sha256((SITE / name).read_bytes()).hexdigest() != plan['files_sha256'][name] for name in paths
        ):
            raise ValueError('The staged release files changed. Prepare a fresh release.')
        if plan.get('snapshot') and (plan['entries'] or plan['catalogue'] or
                                     any(not re.fullmatch(allowed_asset, name) for name in plan['assets'])):
            raise ValueError('A transcription snapshot may publish archive data only')
        homepage = []
        if args.action == 'publish':
            import requests
            if plan['catalogue']:
                live_response = requests.get('https://ericlaslo.com/birds/letter-reader/catalogue.json',
                                             headers={'Cache-Control': 'no-cache'}, timeout=20)
                live_response.raise_for_status()
                if sha256(live_response.content).hexdigest() not in {plan['baseline_sha256'], plan['files_sha256'][publisher.CATALOGUE]}:
                    raise ValueError('The live catalogue changed after staging')
            previous_digest = plan['archive_baseline_sha256']
            if previous_digest:
                archive_response = requests.get('https://ericlaslo.com/birds/' + MANIFEST,
                                                headers={'Cache-Control': 'no-cache'}, timeout=20)
                archive_response.raise_for_status()
                if sha256(archive_response.content).hexdigest() not in {previous_digest, plan['files_sha256'].get(MANIFEST)}:
                    raise ValueError('The live archive manifest changed after staging')
            if plan['entries']:
                home = requests.get('https://ericlaslo.com/birds/', headers={'Cache-Control': 'no-cache'}, timeout=20)
                home.raise_for_status()
                original_homepage = home.content.decode('utf-8')
                updated_homepage = homepage_entry(original_homepage)
                if updated_homepage != original_homepage:
                    publisher.write_changed(SITE / 'index.html', updated_homepage.encode('utf-8'))
                    homepage = ['index.html']
        command, env = publisher_connection(publisher)
        batches = [('Archive scans, immutable records, and search shards', plan['assets']),
                   ('Archive manifest', plan['manifest']), ('Reader entry pages', plan['entries']),
                   ('Existing correspondence catalogue', plan['catalogue'])]
        publisher.transfer_batches(SITE, [(label, paths) for label, paths in batches if paths],
                                   args.action == 'dry-run', command, publisher.DESTINATION, env)
        if homepage:
            current = requests.get('https://ericlaslo.com/birds/', headers={'Cache-Control': 'no-cache'}, timeout=20)
            current.raise_for_status()
            if current.content != home.content:
                raise ValueError('The homepage changed during publication. The archive is live. Reconcile its homepage links in the website project.')
            publisher.transfer_batches(SITE, [('Homepage archive entry', homepage)], False, command, publisher.DESTINATION, env)
        if args.verify:
            verify_release()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'dry-run', 'publish', 'verify', 'prepare-layout', 'publish-layout'])
    parser.add_argument('--require-all-pages', action='store_true')
    parser.add_argument('--snapshot', action='store_true', help='Stage completed readings during transcription')
    parser.add_argument('--verify', action='store_true', help='Verify before releasing the publication lock')
    args = parser.parse_args()
    if args.snapshot and args.action != 'prepare':
        parser.error('--snapshot requires prepare')
    if args.verify and args.action != 'publish':
        parser.error('--verify requires publish')
    sys.path.insert(0, str(WEBSITE))
    import publish_webpage as publisher

    with lock(WORK / 'website-release.lock'):
        release(publisher, args)
