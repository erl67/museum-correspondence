"""Build immutable public CMU records, browse lists, and term postings."""

from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import re
import unicodedata

from scripts.cmu_data import publish_data
from scripts.cmu_collections import CATALOGUE_SENDER_CORRECTIONS, COLLECTIONS, collection_key


LANGUAGE_NAMES = {
    'English': ('en', 'eng'),
    'French': ('fr', 'fra', 'fre', 'français'),
    'German': ('de', 'deu', 'ger', 'deutsch'),
    'Italian': ('it', 'ita', 'italiano'),
    'Spanish': ('es', 'spa', 'español', 'castellano'),
}


def language_key(label):
    return ''.join(char for char in unicodedata.normalize('NFKD', label.casefold())
                   if not unicodedata.category(char).startswith('M'))


LANGUAGE_ALIASES = {language_key(alias): name for name, aliases in LANGUAGE_NAMES.items()
                    for alias in (name, *aliases)}


def verify_staged_export(plan, working_export, frozen_export):
    source = frozen_export if plan.get('snapshot') else working_export
    if sha256(source.read_bytes()).hexdigest() != plan['export_sha256']:
        raise ValueError('The prepared reading export changed. Prepare a fresh release.')


def browse_details(letter, source):
    title_parts = re.split(r'\s+--\s+', source['title'], maxsplit=1)
    short_title = title_parts[-1].replace(' -- ', ' · ')
    people = re.split(r'\s+to\s+', short_title, maxsplit=1, flags=re.I)
    correspondence = (source['title'].lower().startswith('correspondence') or
                      re.search(r'correspondence|telegram|letter|annual report', source['genre'], re.I))
    if len(people) == 2 and correspondence:
        sender, recipient = (name.strip() for name in people)
        sender = CATALOGUE_SENDER_CORRECTIONS.get(source.get('item_id'), sender)
        return dict(display_title=f'{sender} → {recipient}', sender=sender, recipient=recipient)
    details = dict(display_title=short_title)
    if correspondence:
        for role in ('sender', 'recipient'):
            field = letter.get('metadata', {}).get(role, {})
            if field.get('certainty') == 'explicit' and field.get('value'):
                details[role] = field['value']
    return details


def recorded_languages(letter):
    field = letter.get('metadata', {}).get('language') or {}
    # Keep all languages in the saved reading even if its normalized value names only one.
    for value in (field.get('value'), field.get('normalized')):
        languages = {}
        for part in re.split(r'\s*(?:[,;/+&]|\band\b)\s*', value or '', flags=re.I):
            label = ' '.join(part.split())
            key = language_key(label.rstrip('.'))
            if key in {'', 'und', 'undetermined', 'unknown'}:
                continue
            tag = re.fullmatch(r'([a-z]{2,3})(?:[-_][a-z0-9]{2,8})+', key)
            label = LANGUAGE_ALIASES.get(tag[1] if tag else key, label)
            languages.setdefault(language_key(label), label)
        if languages:
            return list(languages.values())
    return []


def build(root: Path, folder, links, unresolved, *, existing=None, aliases=None):
    lists = defaultdict(list)
    previous, documents = existing or ([], {})
    by_letter, references = defaultdict(list), defaultdict(list)
    for link in links:
        by_letter[link['from_letter']].append(link)
        by_letter[link['to_letter']].append(link)
    for reference in unresolved:
        references[reference['from_letter']].append(reference)

    for letter in folder['letters']:
        identifier = letter['letter_id']
        source = letter['archive_source']
        details = browse_details(letter, source)
        node = source.get('catalogue_item')
        if node is None:
            node = int(source['url'].rsplit('/', 1)[-1])
        collection = collection_key(source)
        languages = recorded_languages(letter)
        metadata = letter.get('metadata', {})
        if 'language' in metadata:
            label = ', '.join(languages) or None
            language = dict(metadata['language'] or {}, value=label, normalized=label)
            letter = dict(letter, metadata=dict(metadata, language=language))
        documents[identifier] = dict(letter=letter, links=by_letter[identifier], unresolved=references[identifier])
        summary = '' if letter['summary'] == source['title'] else (letter['summary'] or '')[:360]
        lists[collection].append(dict(id=identifier, node=node, collection=collection,
                                      date=source['date'], title=source['title'], genre=source['genre'],
                                      series=source['series'], holding=source['holding'], item_id=source['item_id'],
                                      summary=summary, evidence=source.get('field_evidence', ''),
                                      source_url=source['url'], scans=len(letter['scans']),
                                      has_text=bool(letter['pages']), languages=languages,
                                      **details))
    rows = [*previous, *(row for key in sorted(lists) for row in lists[key])]
    keys = {row['collection'] for row in rows}
    labels = {key: config['label'] for key, config in COLLECTIONS.items() if key in keys}
    return publish_data(root, labels, rows, documents, aliases=aliases)
