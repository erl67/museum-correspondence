"""Content-addressed data for the static correspondence reader."""

from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unicodedata

from correspondence.storage import atomic_bytes
from scripts.cmu_people import build_people

ASSET = r'data/([a-f0-9]{2})/(?:pack|browse|route|filters|terms|match|directory|first|choices|calendar|people)-\1[a-f0-9]{62}\.json'
PAGE = 64
SCOPES = ('all', 'people', 'places', 'text', 'summary', 'specimen')


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')


def asset(root, kind, data):
    payload = json_bytes(data)
    digest = sha256(payload).hexdigest()
    name = f'data/{digest[:2]}/{kind}-{digest}.json'
    destination = root / name
    if destination.is_file():
        if destination.read_bytes() != payload:
            raise ValueError(f'An immutable public file changed: {name}')
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        atomic_bytes(destination, payload)
    return name


def checked(root, name):
    if not re.fullmatch(ASSET, name):
        raise ValueError(f'Unexpected public archive path: {name}')
    payload = (root / name).read_bytes()
    if sha256(payload).hexdigest() != name[-69:-5]:
        raise ValueError(f'Incorrect public data checksum: {name}')
    return json.loads(payload)


def pack_records(root, documents):
    # Split only the ID range that grows. A corrected reading leaves other packs intact.
    def split(group, depth):
        if len(group) <= 32 and (len(group) == 1 or len(json_bytes(group)) <= 256 * 1024):
            name = asset(root, 'pack', group)
            locations.update(dict.fromkeys(group, name))
            return
        children = defaultdict(dict)
        for key, doc in group.items():
            children[key[depth]][key] = doc
        for child in children.values():
            split(child, depth + 1)

    locations, groups = {}, defaultdict(dict)
    for key in sorted(documents):
        groups[key[4:6]][key] = documents[key]
    for group in groups.values():
        split(group, 6)
    return locations


def bucket(text):
    code = 0
    for char in text:
        code = (code * 31 + ord(char)) % 256
    return f'{code:02x}'


def add_text(index, document, number):
    words = set()
    for page in document['letter']['pages']:
        for section in [page, *page.get('annotations', [])]:
            text = unicodedata.normalize('NFD', section['text'].lower())
            plain = ''.join(c for c in text if not unicodedata.category(c).startswith('M'))
            words.update(re.findall(r'[^\W_]{2,}', plain))
    for word in sorted(words):
        index[bucket(word[:2])][word].append(number)


def add_fields(index, fields, number):
    # Preserve substring matching. Short queries are exact, longer candidates
    # are intersected by trigram then checked against the original fields.
    masks = defaultdict(int)
    for bit, scope in enumerate(SCOPES):
        for word in set(fields[scope].split()):
            for length in (1, 2, 3):
                for start in range(len(word) - length + 1):
                    masks[word[start:start + length]] |= 1 << bit
            if len(word) > 3 and not re.fullmatch('[a-f0-9]{20,}', word):
                masks[word] |= 1 << bit
    for gram, mask in masks.items():
        index[bucket(gram)][gram].append(number * 64 + mask)


def node_executable():
    node = shutil.which('node')
    if node:
        return node
    # A desktop shell can have a smaller PATH than the project terminal.
    bundled = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
    if bundled.is_file():
        return str(bundled)
    raise ValueError('Install Node.js or add node to PATH to prepare a correspondence release.')


def publish_data(root, collections, rows, documents, *, aliases=None):
    if len(rows) != len(documents) or len({row['id'] for row in rows}) != len(rows):
        raise ValueError('Duplicate or missing public record')
    if any(not re.fullmatch(r'ltr_[a-f0-9]{32}', row['id']) for row in rows):
        raise ValueError('Invalid archival ID')
    if aliases and (aliases.keys() & documents.keys() or not set(aliases.values()) <= documents.keys()
                    or any(not re.fullmatch(r'ltr_[a-f0-9]{32}', identifier) for identifier in aliases)):
        raise ValueError('Invalid duplicate record routes')
    node = node_executable()
    locations = pack_records(root, documents)
    terms = defaultdict(lambda: defaultdict(list))
    matches = defaultdict(lambda: defaultdict(list))
    for number, row in enumerate(rows):
        row['file'] = locations[row['id']]
        add_text(terms, documents[row['id']], number)
    with TemporaryDirectory() as temp:
        source, fields, result = [Path(temp) / name for name in ('input.json', 'fields.jsonl', 'result.json')]
        source.write_bytes(json_bytes(dict(collections=collections, rows=rows)))
        subprocess.run([node, str(Path(__file__).with_name('cmu_index.cjs')), source, fields, result], check=True)
        data = json.loads(result.read_bytes())
        with fields.open(encoding='utf-8') as stream:
            for i, line in zip(range(len(rows)), stream, strict=True):
                add_fields(matches, json.loads(line), i)

    def parts(kind, groups):
        return {key: asset(root, kind, dict(sorted(values.items()))) for key, values in sorted(groups.items())}

    people = build_people(rows, data['filters'])
    order = data['filters']['orders']['Featured']
    routes = defaultdict(dict)
    for i, n in enumerate(order):
        identifier = rows[n]['id']
        routes[identifier[4:6]][identifier] = [n, order[i - 1], order[(i + 1) % len(rows)], *data['near'][n]]
    directory = dict(size=PAGE, browse=[asset(root, 'browse', rows[i:i+PAGE]) for i in range(0, len(rows), PAGE)],
                     route=parts('route', routes), terms=parts('terms', terms), match=parts('match', matches),
                     scopes=SCOPES, filters=asset(root, 'filters', data['filters']))
    if aliases:
        directory['aliases'] = dict(sorted(aliases.items()))
    first = {}
    for key in ['', *collections]:
        chosen = [n for n in order if not key or rows[n]['collection'] == key]
        first[key] = asset(root, 'first', [[n, rows[n]] for n in chosen[:50]])
    counts = data['counts']
    counts['transcribed'] = sum(bool(r['has_text']) for r in rows)
    counts['random'] = {key: sum(not key or rows[n]['collection'] == key for n in data['random'])
                        for key in first}
    manifest = dict(version=2, collections=collections, records=len(rows), pages=sum(r['scans'] for r in rows),
                    counts=counts, first=first, choices=asset(root, 'choices', data['choices']),
                    directory=asset(root, 'directory', directory))
    if rows:
        # Reuse the existing browse files without a second trip for the search directory.
        calendar = dict(data['calendar'], size=PAGE, browse=directory['browse'])
        manifest['calendar'] = dict(file=asset(root, 'calendar', calendar), years=data['calendarYears'])
    if people:
        manifest['people'] = asset(root, 'people', people)
        manifest['correspondentFilters'] = True
    files = inventory(manifest, directory, rows)
    atomic_bytes(root / 'manifest.json', json_bytes(manifest))
    return manifest, files


def inventory(manifest, directory, rows):
    files = {manifest['directory'], manifest['choices'], *manifest['first'].values(), directory['filters'],
             *directory['browse'], *directory['route'].values(), *directory['match'].values(),
             *directory['terms'].values(), *(row['file'] for row in rows)}
    if 'calendar' in manifest:
        files.add(manifest['calendar']['file'])
    if 'people' in manifest:
        files.add(manifest['people'])
    return files


def load_records(root, manifest):
    directory = checked(root, manifest['directory'])
    rows = [row for path in directory['browse'] for row in checked(root, path)]
    documents = {}
    for path in sorted({row['file'] for row in rows}):
        pack = checked(root, path)
        if documents.keys() & pack.keys():
            raise ValueError('Duplicate packed record')
        documents.update(pack)
    if len(rows) != manifest['records'] or len(rows) != len(documents) or {r['id'] for r in rows} != documents.keys():
        raise ValueError('Archive records and browse pages disagree')
    return rows, documents
