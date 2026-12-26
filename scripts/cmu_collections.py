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

DUPLICATE_SOURCE_NODES = frozenset({
    '3NF9BVUZaIOSohgSdOaYBR9OYDr',  # CMU 85491, Carnegie to Frew, three matching pages.
    '3NF92TBJy4dsXasYYnsg4F8uSmt',  # CMU 84918, Clark to Carnegie, four matching pages.
    '3NF8eaT6IigQDfDkNfwRo7vrtSg',  # CMU 85806, Lambie to Carnegie, one matching page.
})

CATALOGUE_SENDER_CORRECTIONS = {
    # CMU 87391 is catalogued under E. Douglass. Page 3 is signed
    # “Pearl C. Douglass” with “Mrs. Earl Douglass” below the signature.
    'Douglass_box00001_fld00204_bdl0001_doc0001': 'Pearl Douglass',
}

CATALOGUE_DATE_CORRECTIONS = {
    # The POWER Library Date field says 1011-04-14. Its title and the telegram's
    # Western Union receipt stamp both give April 14, 1911.
    'PowerLibrary_3NF8rrfVDh1lAS1eehlZ9XpZuGD': ('14 April 1911', '1911-04-14'),
    # CMU item 86704 is catalogued as 7 October. Holland's dateline reads
    # “Den 5. October, 1907.”, as recorded in the saved transcription.
    'Diplodocus_box00002_fld00148_bdl0001_doc0001': ('5 October 1907', '1907-10-05'),
    # CMU item 86269 has no catalogue date. Its first scan shows the
    # Pittsburgh Gazette Times issue line, Sunday, November 23, 1913.
    'Carnegie_cor_box00007_fld00022_bdl0050_doc0001': ('23 November 1913', '1913-11-23'),
}

# The August 1, 4 and 7, 1906 letters identify Loeb as Secretary to the President.
# The three POWER Library records reproduce those signed pages.
LOEB_PRESIDENTIAL_RECORDS = frozenset({
    '86542', '86544', '86546',
    '3NF92OXOvz8dildQ449vxWZUEuR', '3NF92Q2J7Kvjcid5clUZvg9SEDG', '3NF92SSZ4N0LRgaQJaJAQD1A5Ax',
})
LOEB_CREATOR_CORRECTION = (
    'William Loeb Jr. (1866–1937) wrote this letter as secretary to President Theodore Roosevelt. '
    'The original catalogue lists William Loeb (1905–1981).'
)

# The project owner approved both the transcriptions and original page scans.
CARNEGIE_APPROVED_LETTERS = {
    '86386': 'Carnegie_cor_box00005_fld00015_bdl0064_doc0001',  # Beatty to Carnegie
    '86392': 'Carnegie_cor_box00005_fld00015_bdl0066_doc0001',  # Carnegie to Franks
}


def approved_carnegie_letter(item):
    expected = CARNEGIE_APPROVED_LETTERS.get(str(item['node']))
    return item['collection'] == 'carnegie' and expected is not None and item.get('source_archive_id') == expected


def carnegie_release_clearance(item):
    if item['collection'] != 'carnegie':
        return None
    if approved_carnegie_letter(item):
        return 'The project owner approved display of this letter’s scans and transcription.'
    if str(item['node']) in LOEB_PRESIDENTIAL_RECORDS:
        return 'The project owner confirmed the catalogue error and approved display of the official correspondence.'
    url = (item.get('reuse') or {}).get('url') or ''
    if item.get('digital_source') == 'POWER Library' and '/vocab/CNE/' in url:
        return 'The project owner approved display of POWER Library scans marked Copyright Not Evaluated.'
    return None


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
