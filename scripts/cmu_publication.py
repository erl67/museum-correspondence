"""Build immutable public CMU records, browse lists, and term postings."""

from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

from scripts.cmu_collections import COLLECTIONS, collection_key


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


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')


def words(text):
    plain = ''.join(char for char in unicodedata.normalize('NFD', text.lower())
                    if not unicodedata.category(char).startswith('M'))
    return (word for word in re.findall(r'[^\W_]+', plain) if len(word) >= 2)


def verify_staged_export(plan, working_export, frozen_export):
    source = frozen_export if plan.get('snapshot') else working_export
    if sha256(source.read_bytes()).hexdigest() != plan['export_sha256']:
        raise ValueError('The prepared reading export changed. Prepare a fresh release.')


def published_reading_ids(root, baseline):
    if 'transcribed_ids' in baseline:
        return set(baseline['transcribed_ids'])
    # Older verified baselines saved the immutable index paths without a reading list.
    indexes = [name for name in baseline['files'] if re.fullmatch(r'data/list-[a-f0-9]{64}\.json', name)]
    if not indexes:
        raise ValueError('The verified archive baseline is missing its browse indexes.')
    identifiers = set()
    for name in indexes:
        payload = (root / name).read_bytes()
        if sha256(payload).hexdigest() != Path(name).stem.removeprefix('list-'):
            raise ValueError(f'The previously verified archive index changed: {name}')
        identifiers.update(row['id'] for row in json.loads(payload) if row['has_text'])
    return identifiers


def asset(root, kind, data):
    payload = json_bytes(data)
    name = f'data/{kind}-{sha256(payload).hexdigest()}.json'
    destination = root / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_file():
        if destination.read_bytes() != payload:
            raise ValueError(f'An immutable public file changed: {name}')
    else:
        destination.write_bytes(payload)
    return name


def browse_details(letter, source):
    title_parts = re.split(r'\s+--\s+', source['title'], maxsplit=1)
    short_title = title_parts[-1].replace(' -- ', ' · ')
    people = re.split(r'\s+to\s+', short_title, maxsplit=1, flags=re.I)
    correspondence = (source['title'].lower().startswith('correspondence') or
                      re.search(r'correspondence|telegram|letter|annual report', source['genre'], re.I))
    if len(people) == 2 and correspondence:
        sender, recipient = (name.strip() for name in people)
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


def build(root: Path, folder, links, unresolved):
    lists = defaultdict(list)
    postings = defaultdict(lambda: defaultdict(list))
    by_letter, references = defaultdict(list), defaultdict(list)
    for link in links:
        by_letter[link['from_letter']].append(link)
        by_letter[link['to_letter']].append(link)
    for reference in unresolved:
        references[reference['from_letter']].append(reference)

    assets = set()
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
        document = asset(root, 'record', dict(letter=letter, links=by_letter[identifier],
                                              unresolved=references[identifier]))
        assets.add(document)
        summary = '' if letter['summary'] == source['title'] else (letter['summary'] or '')[:360]
        lists[collection].append(dict(id=identifier, node=node, collection=collection, file=document,
                                      date=source['date'], title=source['title'], genre=source['genre'],
                                      series=source['series'], holding=source['holding'], item_id=source['item_id'],
                                      summary=summary, evidence=source.get('field_evidence', ''),
                                      source_url=source['url'], scans=len(letter['scans']),
                                      has_text=bool(letter['pages']), languages=languages,
                                      **details))
        text = [sentence for page in letter['pages'] for sentence in
                [page['text'], *(note['text'] for note in page['annotations'])]]
        for term in sorted(set(words(' '.join(text)))):
            postings[term[:2]][term].append(node)

    indexes = {name: asset(root, 'list', rows) for name, rows in sorted(lists.items())}
    search = {prefix: asset(root, 'terms', terms) for prefix, terms in sorted(postings.items())}
    assets.update(indexes.values())
    assets.update(search.values())
    collection_labels = {key: COLLECTIONS[key]['label'] for key in COLLECTIONS if key in indexes}
    manifest = dict(version=1, indexes=indexes, collections=collection_labels, terms=search,
                    records=sum(map(len, lists.values())),
                    pages=sum(item['scans'] for rows in lists.values() for item in rows))
    payload = json_bytes(manifest)
    target = root / 'manifest.json'
    if not target.exists() or target.read_bytes() != payload:
        target.write_bytes(payload)
    return manifest, assets
