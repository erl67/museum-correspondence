"""Stage and check the public correspondence interface, separately from archive data."""

from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re

from scripts.cmu_reader import DIRECTORY, LETTERS, reader_analytics, reader_index, reader_script


DISCOVERY = 'assets/discovery.js'
LAYOUT_RECEIPT = 'source/verified-reader-layout.json'
READER = f'{LETTERS}/reader.js'
READER_INDEX = f'{LETTERS}/index.html'
ANALYTICS = f'{DIRECTORY}/analytics.js'
PEOPLE = f'{DIRECTORY}/people.html'
ARCHIVE_INDEX = f'{DIRECTORY}/index.html'
ENTRY_FILES = (PEOPLE, ARCHIVE_INDEX, READER_INDEX)
SUBPAGE_FILES = tuple(f'{DIRECTORY}/{name}' for name in (
    'index.html', 'catalogue.css', 'catalogue.js', 'archive-data.js', 'calendar.js', 'calendar.css', 'favicon.svg',
    'touch-icon.png', 'people.html', 'people.js', 'people.css'))
LAYOUT_FILES = (DISCOVERY, *SUBPAGE_FILES, READER, READER_INDEX, ANALYTICS)
READER_ASSETS = tuple(name for name in LAYOUT_FILES if name not in ENTRY_FILES)


class Head(HTMLParser):
    """Check the final tags even if a template used different quoting or attribute order."""

    def __init__(self, html):
        super().__init__()
        self.canonical, self.discovery, self.titles, self.descriptions = [], [], [], []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'link' and 'canonical' in values.get('rel', '').lower().split():
            self.canonical.append(values.get('href'))
        if tag == 'script' and 'assets/discovery.js' in values.get('src', ''):
            self.discovery.append(values['src'].split('?')[0])
        if tag == 'meta':
            if values.get('property', '').lower() == 'og:title':
                self.titles.append(values.get('content'))
            if values.get('name', '').lower() == 'description':
                self.descriptions.append(values.get('content', '').strip())


def check_entry(name, page):
    html, end, _ = page.decode('utf-8').partition('</head>')
    head = Head(html)
    title = re.findall(r'<title>([^<]+)</title>', html)
    canonical = ['https://cmbirds.org/' + PEOPLE] if name == PEOPLE else []
    script = '../../' if name == READER_INDEX else '../'
    if (not end or len(title) != 1 or head.titles != [unescape(title[0].strip())]
            or len(head.descriptions) != 1 or not head.descriptions[0]
            or head.canonical != canonical or head.discovery != ([] if canonical else [script + DISCOVERY])
            or re.search(r'noindex|nofollow|noarchive', html, re.I)):
        raise ValueError(f'Unexpected public metadata in {name}. Rebuild the layout before verification.')


def stage(reader, site, dist, source, collection_keys, in_progress):
    # Import at publication time, through the same website checkout as publish_webpage.
    from discovery_publish import metadata

    files = {name: (source / Path(name).name).read_bytes() for name in SUBPAGE_FILES}
    files[DISCOVERY] = (dist / DISCOVERY).read_bytes()
    if not files[DISCOVERY].strip():
        raise ValueError('Empty website discovery script')
    files[READER] = reader_script((dist / READER).read_text(encoding='utf-8')).encode('utf-8')
    index = (dist / READER_INDEX).read_text(encoding='utf-8')
    files[READER_INDEX] = reader_index(index, collection_keys, in_progress).encode('utf-8')
    analytics = (dist / 'assets/analytics.js').read_text(encoding='utf-8')
    files[ANALYTICS] = reader_analytics(analytics).encode('utf-8')
    for name in ENTRY_FILES:
        page = metadata(name, files[name])
        check_entry(name, page)
        if metadata(name, page) != page:
            raise ValueError(f'Website metadata is not stable for {name}')
        files[name] = page
    for name in LAYOUT_FILES:
        reader.write_changed(site / name, files[name])
    return {name: sha256(data).hexdigest() for name, data in files.items()}


def check_staged(site, hashes):
    if set(hashes) != set(LAYOUT_FILES) or any(
            sha256((site / name).read_bytes()).hexdigest() != hashes[name] for name in LAYOUT_FILES):
        raise ValueError('The staged reader layout changed during publication.')


def check_primary_page(name, response):
    check_entry(name, response.content)
    if re.search('noindex|nofollow|noarchive', response.headers.get('X-Robots-Tag', ''), re.I):
        raise ValueError(f'Indexing blocked on the primary site for {name}')


def verified_layout(work, manifest):
    """A separate layout publication applies only to its verified data release."""
    path = work / LAYOUT_RECEIPT
    if path.is_file():
        receipt = json.loads(path.read_bytes())
        if receipt['manifest_sha256'] == sha256(manifest).hexdigest():
            return receipt['layout']


def verify_layout(site, fetch, *, alternate=None):
    """Accept one complete build. Never mix staged files with an earlier layout."""
    layout = {}
    mismatches = []
    for name in LAYOUT_FILES:
        path = name.removesuffix('index.html') if name.endswith('/index.html') else name
        response = fetch('/' + path)
        if not (site / name).is_file() or response.content != (site / name).read_bytes():
            mismatches.append(name)
        if name in ENTRY_FILES:
            check_primary_page(name, response)
        layout[name] = sha256(response.content).hexdigest()
    if mismatches and layout != alternate:
        raise ValueError(f'Hosted reader differs from the staged release: {", ".join(mismatches)}')
    return layout
