"""Prepare the site's shared letter route for CMU records."""

import json
import re

from scripts.cmu_collections import COLLECTIONS, LEGACY_COLLECTIONS


DIRECTORY = 'correspondence'
LETTERS = f'{DIRECTORY}/letters'
ANALYTICS_PATH = f'/birds/{DIRECTORY}/'
CALENDAR_EVENTS = {
    'view': 'View full correspondence calendar',
    'month': 'Change month in full calendar',
    'preview': 'Preview a record in full calendar',
    'letter-open': 'Open a record from full calendar',
    'mini-use': 'Use the calendar beside a letter',
    'mini-month': 'Change month in reader calendar',
    'mini-preview': 'Preview a record in reader calendar',
    'mini-letter-open': 'Open a record from reader calendar',
    'mini-expand': 'Expand reader calendar to full calendar',
    'collection-all': 'Show all collections in calendar',
    **{f'collection-{key}': f'Show {config["label"]} in calendar' for key, config in COLLECTIONS.items()},
}


def replace_once(text, original, replacement):
    if text.count(original) != 1:
        raise ValueError(f'The website baseline does not contain exactly one {original.splitlines()[0]!r}')
    return text.replace(original, replacement, 1)


def reader_script(text):
    requested = "  const requestedFolder = result.folders.find(folder => folder.name === parameters.get('folder'));"
    text = replace_once(text, requested, requested + '''
  const described = requestedFolder?.name || (openFolders.length === 1 && openFolders[0]);
  if (described) {
    document.querySelector('meta[name="description"]').content =
      'Browse the ' + folderLabel(described) + ' correspondence folder. Read the letters in date order with their original scans and transcriptions.';
  }''')
    text = replace_once(text, 'function openLetter(id) {', 'async function openLetter(id) {')
    text = replace_once(text, "    window.CMBirdsAnalytics?.record(document.getElementById('record'));",
                        "    window.CMBirdsAnalytics?.page('/birds/correspondence/letters/');\n"
                        "    window.CMBirdsAnalytics?.record(document.getElementById('record'));")
    missing = "  document.getElementById('message').textContent = 'This letter is absent from the published catalogue.';"
    text = replace_once(text, missing, '''  try {
    if (await CMUArchive.locate(id)) {
      const destination = new URL('../', readerURL);
      destination.search = location.search;
      destination.hash = location.hash;
      location.replace(destination);
      return;
    }
  } catch {
    document.getElementById('message').textContent = 'The archive could not be loaded. Please retry.';
    return;
  }
''' + missing)
    text = replace_once(text, '  if (letter) return openLetter(letter);', '''  if (letter) return openLetter(letter);
  if (parameters.get('folder') === 'Diplodocus and Earl Douglass') {
    location.replace(new URL('../', readerURL));
    return;
  }''')
    folders = '  loadFolders(query.value, shortcuts.get(bare));'
    return replace_once(text, folders, folders + '''
  const manifest = await CMUArchive.manifest().catch(() => null);
  if (!manifest) return;
  for (const span of document.querySelectorAll('[data-archive-letter-count]')) {
    const count = manifest.counts.letters[span.dataset.archiveLetterCount];
    if (Number.isInteger(count)) span.textContent = count.toLocaleString() +
      (count === 1 ? ' letter or telegram' : ' letters and telegrams');
  }''')


def reader_index(text, collection_keys=LEGACY_COLLECTIONS, in_progress=()):
    folders = []
    for key in collection_keys:
        title = COLLECTIONS[key]['title']
        if 'correspondence' not in title.lower():
            title += ' correspondence'
        label = COLLECTIONS[key]['label'] + ' archive'
        url = f'../?collection={key}'
        status = ' <span class="muted">· Scans available, transcription in progress</span>' if key in in_progress else ''
        folders.append(f'''        <details class="folder">
          <summary>{label} <span class="folder-count" data-archive-letter-count="{key}"></span>{status}</summary>
          <div class="archive-shortcut-links">
            <a class="button" href="{url}">Browse {title}</a>
          </div>
        </details>''')
    shortcuts = '\n'.join(folders)
    text = replace_once(text, '      <div id="results"></div>',
                        f'      <div id="results"></div>\n'
                        f'      <hr class="archive-shortcut-divider">\n'
                        f'      <nav class="archive-shortcuts" aria-label="More letter archives">\n'
                        f'{shortcuts}\n      </nav>')
    text = replace_once(text, '<a href="./">Museum correspondence transcriptions',
                        '<a id="reader-home" href="./">Museum correspondence transcriptions')
    text = replace_once(text, '<a href="../" data-analytics="navigation-correspondence">',
                        '<a id="archive-reader-shortcut" href="../" data-analytics="navigation-correspondence">')
    text, count = re.subn(r'<script src="\.\./\.\./assets/analytics\.js(?:\?v=\d+)?" defer>',
                          '<script src="../analytics.js?v=4" defer>', text)
    if count != 1:
        raise ValueError('The website reader must load the shared analytics script exactly once.')
    text = replace_once(text, '<script src="./reader.js?',
                        '<script src="../archive-data.js?v=12" defer></script>\n  <script src="./reader.js?archive=3&amp;')
    return replace_once(text, '<link rel="stylesheet" href="../../assets/birds.css">',
                        '<link rel="apple-touch-icon" href="../touch-icon.png?v=2" sizes="180x180">\n'
                        '  <link rel="stylesheet" href="../../assets/birds.css">\n'
                        '  <link rel="stylesheet" href="../catalogue.css?v=28">')


def reader_analytics(text):
    records = '\n'.join(f'    "{ANALYTICS_PATH}{key}/": "{config["label"]} archive record",'
                        for key, config in COLLECTIONS.items())
    anchor = f'    "{ANALYTICS_PATH}": "Correspondence archives",'
    text = replace_once(text, anchor, anchor + '\n' + records)
    # Register only fixed actions and configured collection keys in the shared event allowlist.
    events = '\n'.join(f'    "correspondence-calendar-{key}": {json.dumps(label)},'
                       for key, label in CALENDAR_EVENTS.items())
    events += '\n    "correspondence-letter-previous": "Open previous correspondence record",'
    events += '\n    "correspondence-letter-next": "Open next correspondence record",'
    anchor = '    "correspondence-letter-view": "Open letter",'
    text = replace_once(text, anchor, anchor + '\n' + events)
    return replace_once(text, '      page(here);',
                        '      const pendingLetter = reader === "correspondence" && (here.searchParams.has("letter") ||\n'
                        '        here.searchParams.get("folder") === "Diplodocus and Earl Douglass");\n'
                        f'      const directRecord = initial === "{ANALYTICS_PATH}" && here.searchParams.has("letter");\n'
                        '      if (!pendingLetter && !directRecord) page(here);')


def homepage_entry(text, collection_keys=LEGACY_COLLECTIONS, in_progress=()):
    pending = '<p class="pending">Andrew Carnegie <span>in preparation</span></p>'
    if 'carnegie' in in_progress and pending in text:
        return replace_once(text, pending,
                            f'<p class="pending"><a data-analytics="navigation-correspondence" '
                            f'href="./{DIRECTORY}/?collection=carnegie">Andrew Carnegie</a>'
                            ' <span>Scans available. Transcription in progress.</span></p>')
    links = {name for name in collection_keys
             if f'{DIRECTORY}/?collection={name}' in text}
    if len(links) == len(collection_keys):
        return text
    if set(LEGACY_COLLECTIONS) <= links:
        # The existing homepage may link to both archives from other project tiles.
        # Add the new collection in the shared reader navigation in that case.
        return text
    if links:
        raise ValueError('The homepage has incomplete archive links. Reconcile them in the website project before publishing.')
    anchor = '        <article aria-labelledby="letters-title">'
    buttons = '\n'.join(
        f'            <a class="button" href="./{DIRECTORY}/?collection={key}">'
        f'{COLLECTIONS[key]["label"]} archive</a>' for key in collection_keys)
    tile = f'''        <article aria-labelledby="cmu-archives-title">
          <h2 id="cmu-archives-title">Correspondence archives</h2>
          <p>Browse correspondence, field notes, and maps alongside the available transcriptions.</p>
          <div class="links viewer-links">
{buttons}
          </div>
        </article>

'''
    return replace_once(text, anchor, tile + anchor)
