"""Prepare the site's shared letter route for CMU records."""

from textwrap import dedent, indent

from scripts.cmu_collections import COLLECTIONS, LEGACY_COLLECTIONS


DIRECTORY = 'diplodocus-and-earl-douglass'
ANALYTICS_PATH = f'/birds/letter-reader/{DIRECTORY}/'


def replace_once(text, original, replacement):
    if text.count(original) != 1:
        raise ValueError(f'The website baseline does not contain exactly one {original.splitlines()[0]!r}')
    return text.replace(original, replacement, 1)


def reader_script(text):
    def change(original, replacement):
        nonlocal text
        margin = min(len(line) - len(line.lstrip(' ')) for line in original.splitlines() if line.strip())
        text = replace_once(text, original, indent(dedent(replacement).strip('\n'), ' ' * margin))

    change("const randomLetter = document.getElementById('random-letter');", f"""
    const randomLetter = document.getElementById('random-letter');
    const archiveURL = new URL('./{DIRECTORY}/', readerURL);
    let archiveRandomPool, currentArchiveId;
    """)
    change('function renderShareLink(parent, id) {', """
    function renderArchiveShareLink(parent, id) {
      const address = new URL('/letter/' + encodeURIComponent(id), location.origin).href;
      const button = element('button', null, parent, 'archive-share');
      button.type = 'button';
      button.title = 'Share record';
      button.setAttribute('aria-label', 'Share record');
      const namespace = 'http://www.w3.org/2000/svg';
      const icon = document.createElementNS(namespace, 'svg');
      for (const [name, value] of Object.entries({viewBox: '0 0 24 24', width: 18, height: 18, fill: 'none',
        stroke: 'currentColor', 'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true'})) {
        icon.setAttribute(name, value);
      }
      const mark = document.createElementNS(namespace, 'path');
      const sharePath = 'M12 15V3m-5 5 5-5 5 5M4 13v7h16v-7';
      mark.setAttribute('d', sharePath);
      icon.append(mark);
      button.append(icon);
      const status = element('span', null, parent, 'archive-share-status');
      status.setAttribute('role', 'status');
      let reset;
      button.addEventListener('click', async () => {
        try {
          await navigator.clipboard.writeText(address);
        } catch {
          window.prompt('Copy record link', address);
          return;
        }
        mark.setAttribute('d', 'm5 12 4 4L19 6');
        button.dataset.copied = 'true';
        status.textContent = 'Record link copied.';
        clearTimeout(reset);
        reset = setTimeout(() => {
          mark.setAttribute('d', sharePath);
          delete button.dataset.copied;
          status.textContent = '';
        }, 2000);
      });
    }

    function renderShareLink(parent, id) {
    """)
    change('function renderNavigation(root, navigation, position) {',
           'function renderNavigation(root, navigation, position, letter) {')
    change("  const back = element('a', '← All letters', nav, 'button');\n  back.href = readerURL.href + (navigation ? '?folder=' + encodeURIComponent(navigation.folder) : '');", """
      const archived = Boolean(navigation?.archive);
      const back = element('a', archived ? 'All archive records' : '← All letters', nav, 'button');
      back.href = archived ? archiveURL.href : readerURL.href + (navigation ? '?folder=' + encodeURIComponent(navigation.folder) : '');
    """)
    change("  element('span', folderLabel(navigation.folder) + (navigation.position ? ' · Letter ' + navigation.position + ' of ' + navigation.total : ' · Retired record'), nav, 'nav-position');", """
      const count = navigation.position + ' of ' + navigation.total.toLocaleString();
      const label = archived ? 'Record ' + count : folderLabel(navigation.folder) + (navigation.position ? ' · Letter ' + count : ' · Retired record');
      element('span', label, nav, 'nav-position');
    """)
    change("[['previous', '← Previous letter'], ['next', 'Next letter →']]",
           "[['previous', archived ? '← Previous' : '← Previous letter'], ['next', archived ? 'Next →' : 'Next letter →']]")
    change("    } else element('span', label, steps, 'button disabled').setAttribute('aria-disabled', 'true');\n  }\n}\nfunction relationshipLabel", """
        } else element('span', label, steps, 'button disabled').setAttribute('aria-disabled', 'true');
      }
      if (archived && position === 'top') renderArchiveShareLink(nav, letter.letter_id);
    }
    function relationshipLabel""")
    change("  if (result.navigation) element('p', folderLabel(result.navigation.folder), heading, 'eyebrow');\n  element('h2', displayValue(letter, 'sender') + ' → ' + displayValue(letter, 'recipient'), heading);\n  element('p', displayValue(letter, 'date') + ' · ' + countLabel(letter.scans.length, 'page'), heading, 'muted');\n  if (letter.sort_basis === 'filename hint') element('p', 'Filename hint · unverified', heading, 'field-note');\n  renderNavigation(root, result.navigation, 'top');", """
      const archive = letter.archive_source;
      if (result.navigation && !archive) element('p', folderLabel(result.navigation.folder), heading, 'eyebrow');
      element('h2', letter.display_title || archive?.title || (displayValue(letter, 'sender') + ' → ' + displayValue(letter, 'recipient')), heading);
      const date = archive?.date || (!archive && displayValue(letter, 'date'));
      const pagesLabel = archive ? (archive.scan_access === 'source' ? 'Scans at the source'
        : CMUArchive.pageLabel(letter.scans.length || letter.pages.length, letter.pages.length > 0))
        : countLabel(letter.scans.length, 'page');
      element('p', [date, pagesLabel].filter(Boolean).join(' · '), heading, 'muted');
      if (!archive && letter.sort_basis === 'filename hint') element('p', 'Filename hint · unverified', heading, 'field-note');
      renderNavigation(root, result.navigation, 'top', letter);
    """)
    change("  element('p', letter.summary || 'No summary is available for this letter yet.', summary);\n  const archive = letter.archive_source;", """
      if (!archive || (letter.summary && letter.summary !== archive.title)) {
        element('p', letter.summary || 'No summary is available for this letter yet.', summary);
      }
    """)
    change("    const source = element('p', null, summary, 'muted');\n    element('a', archive.source + ' source record', source).href = archive.url;\n    source.append(document.createTextNode(' · Original repository ' + archive.repository));\n    element('p', archive.collection + ' · ' + archive.rights, summary, 'muted');", r"""
        const source = element('p', null, summary, 'archive-source muted');
        const scan = element('a', archive.source === 'POWER Library' ? 'POWER Library scan' : 'CMU Library Scan', source);
        scan.href = archive.url;
        scan.target = '_blank';
        scan.rel = 'noopener noreferrer';
        const collection = result.navigation?.collectionLabel || archive.collection;
        if (archive.repository) element('span', archive.repository, source);
        element('span', [collection, archive.holding, archive.genre].filter(Boolean).join(' · '), source);
        if (archive.rights) element('span', archive.rights, source);
        if (/^https?:\/\/doi\.library\.cmu\.edu\/10\.1184\//.test(archive.persistent_url || '')) {
          const persistent = element('a', 'Persistent source link', source);
          persistent.href = archive.persistent_url;
          persistent.target = '_blank';
          persistent.rel = 'noopener noreferrer';
        }
        for (const alternate of archive.alternate_sources || []) {
          if (!/^https:\/\/digitalcollections\.powerlibrary\.org\/[A-Za-z0-9]+$/.test(alternate.url)) continue;
          const link = element('a', 'POWER Library record', source);
          link.href = alternate.url;
          link.target = '_blank';
          link.rel = 'noopener noreferrer';
        }
        if (archive.field_evidence) element('p', archive.field_evidence, summary);
        if (archive.context_link && /^https:\/\/ericlaslo\.com\/birds\/atlas\/\?layer=paleontology-[a-z]+&record=\d+$/.test(archive.context_link)) {
          element('a', archive.context_label, element('p', null, summary)).href = archive.context_link;
        }
    """)
    change("  const columns = element('div', null, pair, 'page-columns');", """
      const scanOnly = letter.archive_source && !letter.pages.length;
      const columns = element('div', null, pair, scanOnly ? 'archive-scan' : 'page-columns');
    """)
    change("  const text = element('section', null, columns, 'page-column');", """
      if (scanOnly) return;
      const text = element('section', null, columns, 'page-column');
    """)
    change("    const original = element('a', 'Open full-size scan ↗', caption);", r"""
        if (letter.archive_source) caption.append('\u00a0');
        const original = element('a', letter.archive_source ? '↗' : 'Open full-size scan ↗', caption);
        if (letter.archive_source) original.setAttribute('aria-label', 'Open full-size scan for page ' + number);
    """)
    change('function renderPage(root, scan, page, letter, number) {', r"""
    function renderTranscription(parent, text, archive) {
      if (!archive) {
        element('pre', text, parent);
        return;
      }
      const block = element('pre', null, parent, 'transcript-lines');
      text.split('\n').forEach((line, index) => {
        if (index) block.append('\n');
        element('span', line, block, 'transcript-line');
      });
    }
    function renderPage(root, scan, page, letter, number) {
    """)
    change("    element('pre', page.text, transcript);",
           '    renderTranscription(transcript, page.text, letter.archive_source);')
    change("      element('pre', note.text, transcript);",
           '      renderTranscription(transcript, note.text, letter.archive_source);')
    change("function renderMetadata(root, letter) {\n  const section = element('section', null, root, 'panel');", """
    function renderMetadata(root, letter) {
      const section = element('section', null, root, letter.archive_source ? 'panel archive-letter-details' : 'panel');
    """)
    change("  const id = element('div', null, grid); element('dt', 'Archival ID', id); element('dd', letter.letter_id, id);", """
      const id = element('div', null, grid, 'archival-id');
      element('dt', 'Archival ID', id);
      element('dd', letter.letter_id, id);
    """)
    change('  if ((letter.notes || []).length) {',
           '  if (!letter.archive_source && letter.notes?.length) {')
    change('function renderLetter(result) {', r"""
    function renderArchiveNote(list, note) {
      const item = element('li', null, list, 'preserve');
      let from = 0;
      for (const match of note.matchAll(/https?:\/\/(?:[^\s<>"“”()\[\]{}]|\([^\s<>"“”()]*\))+/gi)) {
        const address = match[0].replace(/[.,;:!?]+$/, '');
        let url;
        try {
          url = new URL(address);
        } catch {
          continue;
        }
        item.append(note.slice(from, match.index));
        element('a', address, item).href = url.href;
        from = match.index + address.length;
      }
      item.append(note.slice(from));
    }

    function renderLetter(result) {
    """)
    change("  const metadata = renderMetadata(root, letter);\n  renderShareLink(metadata, letter.letter_id);", """
      if (archive && letter.notes?.length) {
        const notes = element('section', null, root, 'panel archive-notes');
        element('h3', 'Separate notes', notes);
        const list = element('ul', null, notes);
        for (const note of letter.notes) renderArchiveNote(list, note);
      }
      if (!archive || letter.pages.length) {
        const metadata = renderMetadata(root, letter);
        if (!archive) renderShareLink(metadata, letter.letter_id);
      }
    """)
    change("  const related = element('section', null, root, 'panel');", """
      const related = element('section', null, root, 'panel');
      related.hidden = Boolean(archive && !result.links.length && !result.unresolved.length);
    """)
    change("  const details = element('details', null, root, 'provenance');", """
      const details = element('details', null, root, 'provenance');
      details.hidden = Boolean(archive && !letter.pages.length);
    """)
    change('  ornisTopics(root, letter);', '  if (!archive) ornisTopics(root, letter);')
    change('function openLetter(id) {', 'async function openLetter(id) {')
    change('    const position = folder.letters.findIndex(letter => letter.letter_id === id);',
           '    if (folder.archive_catalogue) continue;\n    const position = folder.letters.findIndex(letter => letter.letter_id === id);')
    change("    window.CMBirdsAnalytics?.record(document.getElementById('record'));", """
        window.CMBirdsAnalytics?.page('/birds/letter-reader/');
        window.CMBirdsAnalytics?.record(document.getElementById('record'));
    """)
    change("  document.getElementById('message').textContent = 'This letter is absent from the published catalogue.';", f"""
      const message = document.getElementById('message');
      if (/^ltr_[a-f0-9]{{32}}$/.test(id)) {{
        try {{
          const [records, collections] = await Promise.all([CMUArchive.records(), CMUArchive.collections()]);
          const position = records.findIndex(record => record.id === id);
          if (position >= 0) {{
            const row = records[position];
            const entry = await CMUArchive.read(row);
            archiveRandomPool = records;
            currentArchiveId = id;
            document.title = row.display_title || row.title;
            document.body.dataset.cmuRecord = 'true';
            if (randomLetter) {{
              randomLetter.setAttribute('aria-label', 'Open a random transcribed record');
              randomLetter.title = 'Open a random transcribed record';
              randomLetter.disabled = !records.some(record => record.has_text && record.id !== id);
            }}
            const headerLink = document.getElementById('reader-home');
            headerLink.textContent = 'Correspondence archives';
            headerLink.href = archiveURL.href;
            document.getElementById('archive-reader-shortcut')?.remove();
            const neighbor = item => item && {{letter_id: item.id}};
            renderLetter({{...entry, letter: {{...entry.letter, display_title: row.display_title}},
              navigation: {{archive: true, collectionLabel: collections[row.collection], position: position + 1,
              total: records.length, previous: neighbor(records[position - 1]), next: neighbor(records[position + 1])}}}});
            window.CMBirdsAnalytics?.page('{ANALYTICS_PATH}' + row.collection + '/');
            return;
          }}
        }} catch {{
          message.textContent = 'The archive record could not be loaded. Reload to try again.';
          return;
        }}
      }}
      message.textContent = 'This letter is absent from the published catalogue.';
    """)
    change('  if (letter) return openLetter(letter);', """
      if (letter) return openLetter(letter);
      if (parameters.get('folder') === 'Diplodocus and Earl Douglass') {
        location.replace(archiveURL.href);
        return;
      }
    """)
    change('  const folders = catalogue.folders.map(folder => ({',
           '  const folders = catalogue.folders.filter(folder => !folder.archive_catalogue).map(folder => ({')
    change('async function start() {', """
    async function showArchiveCounts() {
      const rows = await CMUArchive.records().catch(() => null);
      if (!rows) return;
      for (const span of document.querySelectorAll('[data-archive-letter-count]')) {
        const letters = rows.filter(row => row.collection === span.dataset.archiveLetterCount &&
          CMUArchive.documentGroup(row.genre) === 'letters').length;
        span.textContent = letters.toLocaleString() + (letters === 1 ? ' letter or telegram' : ' letters and telegrams');
      }
    }

    async function start() {
    """)
    change('  loadFolders(query.value, shortcuts.get(bare));', """
      loadFolders(query.value, shortcuts.get(bare));
      showArchiveCounts();
    """)
    change('  const letters = catalogue.folders.flatMap(folder => folder.letters);', """
      if (archiveRandomPool) {
        const row = CMUArchive.randomRecord(archiveRandomPool, currentArchiveId);
        if (row) location.assign(new URL('/letter/' + row.id, location.origin));
        return;
      }
      const letters = catalogue.folders.filter(folder => !folder.archive_catalogue).flatMap(folder => folder.letters);
    """)
    return text


def reader_index(text, collection_keys=LEGACY_COLLECTIONS, in_progress=()):
    folders = []
    for key in collection_keys:
        name = COLLECTIONS[key]['title']
        label = COLLECTIONS[key]['label'] + ' archive'
        url = f'./{DIRECTORY}/?collection={key}'
        status = ' <span class="muted">· Scans available, transcription in progress</span>' if key in in_progress else ''
        folders.append(f'''        <details class="folder">
          <summary>{label} <span class="folder-count" data-archive-letter-count="{key}"></span>{status}</summary>
          <div class="archive-shortcut-links">
            <p class="muted">{name}</p>
            <a class="button" href="{url}&amp;type=letters">Browse letters and telegrams</a>
            <a class="button" href="{url}">Browse all records</a>
          </div>
        </details>''')
    shortcuts = '\n'.join(folders)
    text = replace_once(text, '      <div id="results"></div>',
                        f'      <div id="results"></div>\n'
                        f'      <nav class="archive-shortcuts" aria-label="More letter archives">\n'
                        f'{shortcuts}\n      </nav>')
    text = replace_once(text, '<a href="./">Museum correspondence transcriptions',
                        '<a id="reader-home" href="./">Museum correspondence transcriptions')
    text = replace_once(text, '    </h1>\n  </header>',
                        '    </h1>\n'
                        f'    <a id="archive-reader-shortcut" href="./{DIRECTORY}/" '
                        'data-analytics="navigation-correspondence">Correspondence archives</a>\n'
                        '  </header>')
    text = replace_once(text, '<script src="../assets/analytics.js?v=3" defer>',
                        f'<script src="./{DIRECTORY}/analytics.js?v=1" defer>')
    text = replace_once(text, '<script src="./reader.js?v=3" defer>',
                        f'<script src="./{DIRECTORY}/archive-data.js?v=5" defer></script>\n'
                        '  <script src="./reader.js?v=15" defer>')
    return replace_once(text, '<link rel="stylesheet" href="../assets/birds.css">',
                        '<link rel="stylesheet" href="../assets/birds.css">\n'
                        f'  <link rel="stylesheet" href="./{DIRECTORY}/catalogue.css?v=17">')


def reader_analytics(text):
    records = '\n'.join(f'    "{ANALYTICS_PATH}{key}/": "{config["label"]} archive record",'
                        for key, config in COLLECTIONS.items())
    text = replace_once(text, '    "/birds/letter-reader/": "Museum correspondence",',
                        '    "/birds/letter-reader/": "Museum correspondence",\n'
                        f'    "{ANALYTICS_PATH}": "CMU Libraries Correspondence",\n{records}')
    return replace_once(text, '      page(here);',
                        '      const pendingLetter = reader === "correspondence" && (here.searchParams.has("letter") ||\n'
                        '        here.searchParams.get("folder") === "Diplodocus and Earl Douglass");\n'
                        '      if (!pendingLetter) page(here);')


def homepage_entry(text, collection_keys=LEGACY_COLLECTIONS, in_progress=()):
    pending = '<p class="pending">Andrew Carnegie <span>in preparation</span></p>'
    if 'carnegie' in in_progress and pending in text:
        return replace_once(text, pending,
                            f'<p class="pending"><a data-analytics="navigation-correspondence" '
                            f'href="./letter-reader/{DIRECTORY}/?collection=carnegie">Andrew Carnegie</a>'
                            ' <span>Scans available. Transcription in progress.</span></p>')
    links = {name for name in collection_keys
             if f'{DIRECTORY}/?collection={name}' in text}
    if len(links) == len(collection_keys):
        return text
    if links == set(LEGACY_COLLECTIONS):
        # The existing homepage may link to both archives from other project tiles.
        # Add the new collection in the shared reader navigation in that case.
        return text
    if links:
        raise ValueError('The homepage has only one archive link. Reconcile that entry in the website project before publishing.')
    anchor = '        <article aria-labelledby="letters-title">'
    buttons = '\n'.join(
        f'            <a class="button" href="./letter-reader/{DIRECTORY}/?collection={key}">'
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
