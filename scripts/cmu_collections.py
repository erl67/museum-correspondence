"""Collection configuration shared by the CMU queue and website release."""

from pathlib import Path


COLLECTIONS = {
    'diplodocus': {
        'label': 'Diplodocus',
        'title': 'Carnegie Museum of Natural History Diplodocus Collection',
        'slug': 'carnegie-museum-natural-history-diplodocus-collection',
        'batch': 'Diplodocus and Earl Douglass',
        'work': 'cmu-diplodocus-douglass',
    },
    'douglass': {
        'label': 'Earl Douglass',
        'title': 'Carnegie Museum of Natural History Earl Douglass',
        'slug': 'carnegie-museum-natural-history-earl-douglass',
        'batch': 'Diplodocus and Earl Douglass',
        'work': 'cmu-diplodocus-douglass',
    },
    'carnegie': {
        'label': 'Andrew Carnegie',
        'title': 'Andrew Carnegie Correspondence Collection',
        'slug': 'andrew-carnegie-collections',
        'batch': 'Andrew Carnegie',
        'work': 'cmu-andrew-carnegie',
        'context': (
            'Distinguish Andrew Carnegie from family members, associates and secretaries who may '
            'write or sign on his behalf. Distinguish the Carnegie Institute, Carnegie Library of '
            'Pittsburgh, Carnegie Technical Schools, and the Carnegie Institute of Technology, '
            'using the names and dates supported by the document. Preserve the evidence for '
            'philanthropic gifts, trustees, committees, enclosures and copies. Record changes in '
            'document type or authorship across the ordered pages when the scans support them.'
        ),
    },
}

LEGACY_COLLECTIONS = ('diplodocus', 'douglass')

CATALOGUE_DATE_CORRECTIONS = {
    # The POWER Library Date field says 1011-04-14. Its title and the telegram's
    # Western Union receipt stamp both give April 14, 1911.
    'PowerLibrary_3NF8rrfVDh1lAS1eehlZ9XpZuGD': ('14 April 1911', '1911-04-14'),
}


def catalogue_dates(item):
    """Return display dates and an ISO date when the source date was corrected."""
    correction = CATALOGUE_DATE_CORRECTIONS.get(item.get('source_archive_id'))
    if correction:
        label, iso_date = correction
        return [label], iso_date
    return item['metadata'].get('Date', []), None


def source_manifest(collection, local=Path('local')):
    return local / COLLECTIONS[collection]['work'] / 'manifest.json'


def collection_key(source):
    key = source.get('collection_key')
    if key is None:
        # Earlier citation records carry only the institutional collection name.
        key = next((name for name, config in COLLECTIONS.items()
                    if source['collection'] in {config['title'], config['label']}), None)
    if key not in COLLECTIONS:
        raise ValueError(f'Unknown CMU collection for {source["url"]}')
    return key
