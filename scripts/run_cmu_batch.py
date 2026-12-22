"""Plan and resume the CMU correspondence queue in catalogue date order."""

import argparse
from collections import Counter
from datetime import date
from pathlib import Path
import re
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))

from correspondence.cli import parser as correspondence_parser, run
from correspondence.execution import InterruptedRequest, uncheckpointed_attempts
from correspondence.review import current_records
from correspondence.storage import Store, read_json
from scripts.cmu_collections import COLLECTIONS, DUPLICATE_SOURCE_NODES, catalogue_dates, source_manifest
from scripts.cmu_duplicates import duplicate_groups, duplicate_targets


BATCH = 'Diplodocus and Earl Douglass'
WORK = Path('local/cmu-diplodocus-douglass')
MONTHS = 'january february march april may june july august september october november december'.split()
DATE = re.compile(r'(?:(?:(\d{1,2})\s+)?([a-z]+)\s+)?(\d{4})(?: \(year approximate\))?', re.I)


def date_key(source_date):
    source_date = source_date.strip()
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', source_date):
        try:
            value = date.fromisoformat(source_date)
            return value.year, value.month, value.day
        except ValueError:
            return (9999, 13, 32)
    match = DATE.fullmatch(source_date)
    if not match:
        return (9999, 13, 32)
    day, month, year = match.groups()
    month = (month or '').lower()
    if month and month not in MONTHS:
        return (9999, 13, 32)
    return (int(year), MONTHS.index(month) + 1 if month else 13, int(day) if day else 32)


def reading_guide(item):
    genre = ' '.join(item['metadata'].get('Genre', [])).lower()
    if 'photograph' in genre:
        return 'photo'
    if re.search(r'map|drawing', genre):
        return 'map'
    if re.search(r'financial|claims|receipt', genre) or re.search(r'Proof of labor|Bill of lading', item['title'], re.I):
        return 'form'
    if re.search(r'report|list|schedule', genre):
        return 'report'
    if re.search(r'clipping|publication|press release', genre):
        return 'print'
    return 'letter'


def pending_items(items, records, nodes=(), awaiting_outcome=(), *, batch=BATCH, duplicates=None):
    by_id = {record['letter_id']: record for record in records
             if record['active'] and record['hints']['folder'] == batch}
    duplicates = duplicates or {}
    excluded = DUPLICATE_SOURCE_NODES | duplicate_targets(duplicates).keys()
    item_ids = {str(item['node']): item.get('catalogue_id') for item in items}
    counts = Counter()
    queue = []
    for item in items:
        node = str(item['node'])
        if node in excluded:
            continue
        if nodes and node not in nodes:
            continue
        identifier = item.get('catalogue_id')
        record = by_id.get(identifier)
        status = record['execution'] if record else 'not inventoried'
        if record and (donor := duplicates.get(node, {}).get('reading')):
            if by_id.get(item_ids[donor['node']], {}).get('execution') == 'complete':
                status = 'complete'
        if identifier in awaiting_outcome and status not in ('complete', 'interrupted', 'not inventoried'):
            status = 'awaiting outcome'
        counts[status] += 1
        if record and status != 'complete':
            archive_date = next(iter(catalogue_dates(item)[0]), '')
            queue.append(dict(node=node, letter_id=identifier, date=archive_date, title=item['title'],
                              pages=len(item['pages']), guide=reading_guide(item), status=status))
    return sorted(queue, key=lambda item: (*date_key(item['date']), item['node'].zfill(10))), counts


def snapshot(store, items, nodes, *, batch=BATCH, duplicates=None):
    inventory = store.latest('inventory')
    if not inventory:
        raise ValueError('The active CMU inventory is unavailable.')
    records = current_records(store, inventory)
    pending = uncheckpointed_attempts(store.events())
    awaiting_outcome = {lid for lid, attempts in pending.items() if not (attempts[-1][1] or {}).get('response')}
    return pending_items(items, records, nodes, awaiting_outcome, batch=batch, duplicates=duplicates)


def print_counts(counts):
    complete = counts['complete']
    pending = sum(value for status, value in counts.items() if status not in ('complete', 'not inventoried'))
    detail = ', '.join(f'{value:,} {status}' for status, value in sorted(counts.items()) if status != 'complete')
    print(f'Saved state has {complete:,} complete and {pending:,} pending' + (f' ({detail}).' if detail else '.'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int, default=0)
    parser.add_argument('--config', default='local/config.json')
    parser.add_argument('--archive-item', action='append', default=[])
    parser.add_argument('--collection', choices=COLLECTIONS)
    parser.add_argument('--plan-only', action='store_true')
    recovery = parser.add_mutually_exclusive_group()
    recovery.add_argument('--retry-interrupted', action='store_true')
    recovery.add_argument('--retry-interrupted-item', help='Allow a retry for one CMU item while keeping queue order')
    args = parser.parse_args()
    collection = COLLECTIONS.get(args.collection, {})
    batch = collection.get('batch', BATCH)
    manifest = read_json(source_manifest(args.collection) if args.collection else WORK / 'manifest.json')
    if not manifest:
        raise ValueError('The CMU source manifest is unavailable.')
    items = [item for item in manifest['items'] if not args.collection or item['collection'] == args.collection]
    duplicates = duplicate_groups(Path('local'), items) if args.collection == 'carnegie' else {}
    store = Store('local/full-collection')
    queue, counts = snapshot(store, items, args.archive_item, batch=batch, duplicates=duplicates)
    print_counts(counts)
    chosen = queue[:args.limit] if args.limit else queue
    retry_ids = {item['letter_id'] for item in chosen if item['node'] == args.retry_interrupted_item}
    if args.retry_interrupted_item and not retry_ids:
        raise ValueError(f'CMU item {args.retry_interrupted_item} is outside the selected pending queue. '
                         'Run without that approval to continue normally.')
    if not chosen:
        print('No selected archived records are awaiting transcription.')
        return 0

    print(f'{len(chosen):,} selected in catalogue date order.')
    print(f'{"CMU item":<8}  {"Catalogue date":<24}  {"Pages":>5}  {"Saved status":<16}  Title')
    for item in chosen:
        print(f"{item['node']:<8}  {(item['date'] or 'Undated'):<24}  {item['pages']:>5}  "
              f"{item['status']:<16}  {item['title']}")
    if args.plan_only:
        for item in chosen:
            if item['letter_id'] in retry_ids:
                print(f"Retry approval applies only to CMU item {item['node']} in this plan.")
            elif item['status'] in ('interrupted', 'awaiting outcome'):
                print(f"CMU item {item['node']} may need retry approval after you check its previous attempt. "
                      f"Use -RetryInterruptedItem {item['node']} only if you accept a possible repeat charge.")
        return 0

    if batch != BATCH:
        if not manifest.get('inventory_complete'):
            raise ValueError('The selected CMU collection still has intake work pending.')
        existing = read_json(WORK / 'manifest.json')
        _, existing_counts = snapshot(store, existing['items'], ())
        if existing_counts['complete'] != len(existing['items']):
            raise ValueError('Finish the Diplodocus and Earl Douglass queue before starting another CMU collection.')
    command = ['--store', str(store.root), '--config', args.config, '--local-exports-only',
               'transcribe', '--env-file', '.env', '--output', 'local/full-exports', '--fit-request']
    if args.retry_interrupted:
        command.append('--retry-interrupted')
    guides = {name: (PROJECT / 'scripts' / 'cmu-reading-guides' / (name + '.txt')).read_text(encoding='utf-8-sig').strip()
              for name in {item['guide'] for item in chosen}}
    if context := collection.get('context'):
        guides = {name: guide + '\n\n' + context for name, guide in guides.items()}
    for item in chosen:
        command.extend(('--pending-letter', item['letter_id']))
    try:
        return run(correspondence_parser().parse_args(command),
                   reading_guides={item['letter_id']: guides[item['guide']] for item in chosen},
                   defer_unavailable=True, retry_interrupted_ids=retry_ids)
    except InterruptedRequest as error:
        item = next(row for row in chosen if row['letter_id'] == error.letter_id)
        print(f"Stopped at CMU item {item['node']} because the previous request has an unknown outcome. "
              'A retry can be billed again.', file=sys.stderr)
        selection = f'-Collection {args.collection} ' if args.collection else ''
        print(f"Resume in catalogue order with .\\scripts\\Transcribe-CmuBatch.ps1 {selection}"
              f"-RetryInterruptedItem {item['node']}", file=sys.stderr)
        return 1
    finally:
        print_counts(snapshot(store, items, args.archive_item, batch=batch, duplicates=duplicates)[1])


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print('Interrupted. Completed readings and request history are saved.', file=sys.stderr)
        sys.exit(130)
    except (OSError, ValueError, RuntimeError, ImportError, TypeError, KeyError) as error:
        sys.exit(f'Error: {error}')
