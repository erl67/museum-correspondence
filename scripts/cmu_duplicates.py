"""Apply reviewed matches of complete Carnegie page sequences to publication."""

from hashlib import sha256
import json

from scripts.cmu_collections import DUPLICATE_SOURCE_NODES, source_manifest


READING_FIELDS = ('pages', 'translations', 'metadata', 'notes', 'summary')


def decisions_path(local):
    return source_manifest('carnegie', local).with_name('public-duplicates.json')


def decision_digest(local):
    path = decisions_path(local)
    return sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def duplicate_groups(local, items):
    path = decisions_path(local)
    if not path.is_file():
        return {}
    decisions = json.loads(path.read_bytes())
    if decisions.get('version') != 1 or not isinstance(decisions.get('groups'), list):
        raise ValueError(f'Invalid Carnegie duplicate decisions: {path}')
    sources = {str(item['node']): item for item in items if item['collection'] == 'carnegie'}
    groups, used = {}, set(DUPLICATE_SOURCE_NODES)
    for group in decisions['groups']:
        keep, members = group['keep'], group['pages']
        if (keep not in members or len(members) < 2 or used.intersection(members)
                or not members.keys() <= sources.keys()):
            raise ValueError(f'Invalid or repeated members of Carnegie duplicate group {keep}')
        coverage = len(members[keep])
        for node, hashes in members.items():
            pages = sources[node]['pages']
            if (not coverage or len(hashes) != coverage or hashes != [p['sha256'] for p in pages]
                    or [p['position'] for p in pages] != list(range(1, coverage + 1))):
                raise ValueError(f'Page receipts changed for Carnegie duplicate {node}; review the match')
        if group.get('reading', {}).get('node', keep) not in members:
            raise ValueError(f'Transcription source is outside Carnegie duplicate group {keep}')
        if group.get('summary') and not (group['summary']['basis']
                                        and group['summary']['basis'].keys() <= members.keys()):
            raise ValueError(f'Summary evidence is outside Carnegie duplicate group {keep}')
        groups[keep] = group
        used.update(members)
    return groups


def duplicate_targets(groups):
    return {node: keep for keep, group in groups.items() for node in group['pages'] if node != keep}


def reading_digest(record):
    values = {key: record.get(key) for key in (*READING_FIELDS, 'transcribed_at', 'transcription_review')
              if key != 'summary'}
    return sha256(json.dumps(values, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


def summary_digest(record):
    value = [reading_digest(record), record.get('summary')]
    return sha256(json.dumps(value, ensure_ascii=False).encode('utf-8')).hexdigest()


def remap_images(value, images):
    """Translate page evidence by position for the public projection only."""
    if isinstance(value, list):
        return [remap_images(item, images) for item in value]
    if isinstance(value, dict):
        return {key: images[item] if key == 'image_id' and item is not None else remap_images(item, images)
                for key, item in value.items()}
    return value


def project_reading(row, record):
    source = [page['image_id'] for page in record['pages']]
    if source != [scan['image_id'] for scan in record['scans']]:
        raise ValueError(f"Transcription page order differs from the saved scan order for {record['letter_id']}")
    images = dict(zip(source, (scan['image_id'] for scan in row['scans']), strict=True))
    fields = {key: record[key] for key in (*READING_FIELDS, 'catalogue_names', 'catalogue_date')}
    return (dict(row, **remap_images(fields, images), execution='complete', transcribed_at=record['transcribed_at'],
                 transcription_review='unreviewed', metadata_review='unreviewed', relationship_review='unreviewed'),
            images)
