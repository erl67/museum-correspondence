# Correspondence Explorer and Page Pairs

Handoff from the homepage redesign, 17 December 2026. Future correspondence
layout decisions belong in **museum-correspondence**. Read the repository
[instructions](../../AGENTS.md) and [project handoff](../PROJECT_HANDOFF.md)
and check the current working tree before editing. This document records the
local package reviewed on that date. It does not establish what is live.

## Start here

The owner chose the **Explorer** catalogue and **Page Pairs** reader. Both
are implemented in the working tree. Keep the design. The first follow-up
should be an editorial review of the three items below, before publishing
this package. The handoff itself authorizes no changes or publication.

1. **Check the 19 September 1909 Douglass letter.** Node 87237,
   `ltr_1a6a4825ff055c2b9b6d97850df3d922`, has one staged page ending
   mid-sentence. The prototype attributed the selection to Carpenter (2013),
   p. 153. I could not locate “parts of skeletons” on that page. The reader
   presents it as a letter excerpt. Verify the continuation or cite the
   study separately. Otherwise remove the quotation and revise the summary,
   its companion text and the related August teaser to fit the evidence.
2. **Check the 10 November 1909 quotation.** Node 87243,
   `ltr_dd72e19879ed511398d13a715a84d434`. The wording spans scans 4–5.
   The manuscript appears to say “the same bed” while the guide ends in
   “beds.” Check the original before quoting. The prototype referred to a
   published discussion of the sketch.
3. **Reconcile “Who owns the quarry?”** The card promises 1912–1915, a
   rehearing and a telegram. Only the 1912 claim and 1913 letter are linked.
   The prototype's 1915 entries were based on a study. Two staged records
   share the proposed 28 August 1915 date and correspondents (87392 and
   87393). No 16 September 1915 telegram was identified in this index.
   Match documents by evidence or narrow the copy and dates to the two
   linked records. Avoid assigning an ID from a date alone.

## Biographies in Page Pairs

Names in the heading change color on interaction. A brief hover, keyboard
focus or tap displays the name, available life dates and
text from the index. Select a name in the popup to open that person's entry
in the index. Where an article has been matched, the Wikipedia link opens
in a new tab. The reader makes no Wikipedia request to show a biography.
Joint headings show the profiles together. Move the
pointer onto the popup to keep reading. Click or tap a name to keep it
open until a second activation, an outside tap, a scroll in the reader
or navigation. Escape dismisses the popup before leaving the letter.

## Where to edit

The maintained reader files are in
[website/correspondence/](../../website/correspondence/).
The existing path serves Diplodocus, Earl Douglass and Andrew Carnegie.
The manifest controls which tabs and counts appear.
The [data guide](archive-data.md) covers first pages, ID lookup, filtering and cleanup.

| File | Responsibility |
| --- | --- |
| [index.html](../../website/correspondence/index.html) | Explorer structure, search controls, links, header illustration, viewer and dialog containers, asset versions |
| [catalogue.css](../../website/correspondence/catalogue.css) | Shared reader styling and the redesign scoped under `body.archiveExplorer`. Keep the older reader usable. |
| [catalogue.js](../../website/correspondence/catalogue.js) | Explorer, filters, story selections, specimen references, record details, navigation, page pairing, zoom and transcription display |
| [archive-data.js](../../website/correspondence/archive-data.js) | Manifest, index and record reads, term postings, archive membership check for legacy bookmarks |
| [people.html](../../website/correspondence/people.html), [people.js](../../website/correspondence/people.js) and [people.css](../../website/correspondence/people.css) | Index of correspondents, name search, collection filters and sorting. The sidebar link carries a single selected collection. See the [index guide](archive-data.md#index-of-correspondents) for editorial changes. |
| [calendar.js](../../website/correspondence/calendar.js) and [calendar.css](../../website/correspondence/calendar.css) | Scrolling calendar, activity chart, reader month and shared letter previews. `catalogue.js` loads both files and handles record links and browser history. |
| [favicon.svg](../../website/correspondence/favicon.svg) | Fossil Mount browser tab icon for Explorer and Page Pairs |
| [touch-icon.png](../../website/correspondence/touch-icon.png) | 180-pixel Fossil Mount icon for link previews in Messages and other Apple surfaces |

The favicon and the [source designs](../../website/correspondence/favicon-options/)
carry `CC0-1.0` notices in their source files. To switch designs, replace
`favicon.svg`, render the matching `touch-icon.png` at 180 by 180 pixels,
and bump the icon URLs in `index.html` and the folder reader template in `cmu_reader.py`.
With ImageMagick, use the `SVG:` input prefix. Compare the PNG against the SVG
before release to check that the tail, body and legs rendered.

```powershell
magick -background none -density 576 "SVG:website/correspondence/favicon.svg" -resize 180x180 -strip "PNG32:website/correspondence/touch-icon.png"
```

The standalone mockups were design references. The reader files above implement
the chosen design using real records. No mockup, old website mirror, exported
HTML or ZIP is a runtime dependency. Preserve concurrent work, especially
the existing Andrew Carnegie and publishing changes. The owner wants layout
changes kept separate from transcription, rights, relationship and export work.

## What to preserve

- Keep the restrained cream and green layout, serif headings and legible
  rows with date, people or title and a substantial summary preview. The
  title opens the reader. Below the preview, show the collection on the left,
  the document type in the center and a small **Details** button on the right.
  Retain the credited Catesby bird in the Bird collection projects header.
- Keep search prominent. Support people, place references, summaries,
  specimen links and text, plus dates, collections, language, availability
  and document type. Keep quoted phrases, pagination, random selection,
  URL state and return to the filtered results. Full-text
  search uses term indexes and checks candidate records for phrases.
  The Sender and Recipient dropdowns let readers find and check multiple
  catalogue name variants, or clear a field before applying filters.
  Each collection tab shows how many records choosing that collection
  would return with the other filters in place. **Browse by type** shows
  the equivalent counts for document types in the selected collections.
  **Random record** draws from the current results. With all types selected,
  it draws from transcribed letters when available.
- Keep **Explore by date** above the stories. The calendar follows the chosen
  collections across years. It opens where the most collections overlap,
  favoring the busiest month, or restores the month from `?calendar=YYYY-MM`.
  The reader month outlines the open record's day in rust. It outlines
  **Day unknown** for a month-only date. Its heading opens the full calendar.
  Both views use collection colors and let readers page
  through every record on a date. Use **Day unknown** within a month and
  **Other dates** for records outside the month grid.
  The chips below the calendar heading remove individual filters. Each
  selected sender or recipient has its own chip in both views.
  **Clear all filters** restores the full selection for the chosen
  collections and keeps the current month in view. **View on calendar**
  outlines the record's date or its date group when the day is unknown.
- Keep **Explore by story** collapsed below **Browse by type**. The reader
  links to the story after the letter, with chronological routes, context
  and onward reading. Put **Licensing & attribution** in the footer. The
  reader offers **Letter details** or **Record details** at the bottom.
  That panel retains the record's rights and sources with a collapsible
  citation. Preserve source data, credits and share links. Avoid CMU Libraries
  branding, a Wyoming promotion or an Atlas switch in the header.
- Pair each scan with its own text by `image_id`, in scan order. Desktop
  shows scan and transcription side by side. Small screens stack each pair.
  Retain Both, Scan and Text controls where applicable, page navigation,
  zoom, full scan, text sizing, find, translations and original line breaks.
  Reading view adjusts display whitespace and joins some split words.
  Original-line mode and page copy use the underlying selected text.
  The arrow in the lower-right corner opens the full scan. The archival
  reference is available in Details.
  Keep partial pages, annotations, uncertainty marks and source-only states.
- For a saved translation, keep the **Text language** selector beside
  **Transcription**. On a readable page of a record with at least one known
  non-English language, offer the **Google Translate** link in that row,
  including when the selector is present. The link opens the selected page's
  original text with its saved line breaks in a new tab. If the link would
  be too long, switch to the source language and copy a passage to paste
  there. Language metadata describes the whole record, so the automatic
  link is omitted on mixed-language records.
- Keep Smith and Shufeldt on the original reader via `./letters/?Smith` and
  `./letters/?Shufeldt`. Below those folders, a divider marks the dropdowns
  that open each imported collection in the Explorer with all document types.
  New shares open the selected reader directly with `?letter=<id>`.
  Old individual bookmarks enter the folder reader. Only IDs present in the
  archive move on to Page Pairs. See the [Bird Projects handoff](../bird-projects-handoff.md)
  for the two site roots, source files and publication boundaries.

## Calendar events in GoatCounter

The header and footer share Previous and Next record controls. The footer
also opens the full calendar at the record's month when available.
Search and filters carry across the archive, records and both calendars.
Successful Previous and Next actions report `correspondence-letter-previous`
and `correspondence-letter-next` once per navigation, from either set of controls.

Look for `correspondence-calendar-` in Events. Both calendars use the existing
GoatCounter script. [cmu_reader.py](../../scripts/cmu_reader.py) registers
the fixed names and titles at release time. The table omits the common prefix.

| Full calendar | Reader calendar | What counts |
| --- | --- | --- |
| `view` | | Opening or returning to the full calendar, including direct links. Changing collections or restoring a calendar behind an open letter does not add a view. |
| | `mini-use` | First interaction with the small calendar on a given reader visit. |
| `preview` | `mini-preview` | A loaded preview stays open for 400 ms after a hover, or the reader selects it directly. Pinning an already counted preview adds no second hit. |
| `letter-open` | `mini-letter-open` | A record selected in a preview opens successfully. For a new tab or window the original tab counts the request when the link is activated. |
| `month` | `mini-month` | A change of displayed month. Rapid changes within 350 ms of one another count once. Initial layout and resizing are excluded. |
| `collection-all`, `collection-diplodocus`, `collection-douglass`, `collection-carnegie` | | A switch to the named collection tab. Selecting the active tab again adds no hit. |
| | `mini-expand` | Selecting the month heading to open the full calendar. |

These are aggregate actions. One visitor can contribute several. The existing
`correspondence-letter-view` total already includes letters opened through
either calendar. Keep the source counts separate from that total. The event
labels use only actions and configured collections. They omit letter dates,
letter titles, correspondent fields, record IDs and search terms. The shared
script handles opt-outs on both domains.

## What the layout adds to the records

**Editorial content** in the browser is also used by the publisher to
calculate sort order, stories, first pages and metadata search. Use a data
release for changes to those fields. Layout-only publication is suitable for
presentation changes independent of the generated data.

The existing [publication code](../../scripts/cmu_publication.py) builds
`display_title`, sender and recipient from the shorter part of the source
title when possible, with explicit metadata as a fallback. Many initials
were already present. Browse rows limit summaries to 360 characters and suppress a summary identical to the catalogue title.

In `catalogue.js`, `entryFor` prefers the stable-ID entry in `guides`, then
the indexed names. It displays **sender to recipient** if both are known,
otherwise the display title or catalogue title. For example, node 86751
changes from “D. Stewart → W.J. Holland” to “Douglas Stewart to W. J.
Holland.” The original name fields remain searchable. Display names can
also reach citations. Recheck every personal expansion against the record.

The staged snapshot had 3,373 records (594 Diplodocus, 548 Earl Douglass,
2,231 Andrew Carnegie), 5,993 local scans, 252 records with 463 transcribed
pages, and 12 records with scans only at source. These counts will change.

| First available preview in `entryFor` | Records | What the visitor sees |
| --- | ---: | --- |
| `guide.summary` | 15 | Editorial summaries written for the selected mockup. Five take precedence over existing summaries and ten describe scan-only items. |
| `row.summary` | 247 | Existing index copy. The browser shortens 25 with an ellipsis. The other 222 fit. |
| `row.evidence` | 8 | Existing evidence notes, including comparisons of duplicate invoices. |
| Catalogue context | 3,103 | Available title prefix, series, holding or title. This does not describe unread contents. |

`excerpt` collapses whitespace and cuts long previews at a word boundary
around 355 characters. The reader and Details each render one full summary.
Both prefer a guide summary when available, followed by the full saved
summary and then the browse description or catalogue context. The edited
Stewart preview shifts emphasis to the metric-system joke, shipping
estimates and Founder's Day. Review guides when the saved record changes.

The 16 guide entries contain 15 custom summaries with name and search fields,
plus one story-only selection (87300). Nine have excerpts. Three match
existing transcriptions after normalizing spacing and line breaks (86751,
86749, 86755). Of the other six, the excerpts for 87234 (p. 3), 85912
(p. 1), 86172 (p. 2) and 87621 (p. 1) can be located on the staged scans.
The remaining two need the checks above. The reader can search these
snippets even without a full transcription. Consider labelling editorial
summaries, quoted passages, study-based notes and catalogue context separately.

## Story and specimen connections

The four story introductions live in `paths`. Membership lives in
`guides[id].stories`. These are curated reading lists, independent of the
processed reply and enclosure relationships. The table uses source node
numbers for lookup. The actual keys are stable `ltr_…` IDs. Only records
present in the loaded index appear. New records need explicit selection.

| Story | Key | Staged source nodes in reading order |
| --- | --- | --- |
| One skeleton, then a quarry | `quarry` | 87234, 87237, 87243, 87621 |
| Moving Dippy | `shipping` | 86658, 86749, 86751, 86172 |
| A dinosaur for Europe | `gifts` | 85912, 85998, 86452, 86727, 86172 |
| Who owns the quarry? | `claim` | 87300, 87318 |

There are 14 distinct records in 15 story placements. Node 86172 appears
twice. Nodes 86755 and 86269 have custom copy without a story. The reader
uses the first matching story for its featured link. Details can show both.

`specimenRef` links directly to the Atlas by layer and catalogue number.
For nodes 86654 and 86663, [CM 84](https://cmbirds.org/atlas/?layer=paleontology-types&record=84)
and [CM 94](https://cmbirds.org/atlas/?layer=paleontology-axial&record=94)
give historical context drawn from existing evidence. For node 87234,
[CM 3018](https://cmbirds.org/atlas/?layer=paleontology-types&record=3018)
is a likely identification inferred from research. Keep the qualification,
the evidence link and the distinction between contextual and explicit
identifications. These labels add no verified relationship to the store.

## Test and release

- Use the current source with the published-format local files under
  `local/cmu-diplodocus-douglass/batch-site/`. Stage a separate local
  preview with `stage_layout` in [publish_cmu_release.py](../../scripts/publish_cmu_release.py).
  Keep the active batch, journal and existing release plan intact. Use
  loopback HTTP and avoid external traffic. The preview needs existing
  site assets, public indexes, records and scans.
- Run both repository suites and `node --test test/test_cmu_catalogue.cjs test/test_cmu_people.cjs`.
  The [publication tests](../../test/test_cmu_layout.py) use the sibling website checkout
  and simulate both publishers against local files. Run
  `.venv/Scripts/python.exe -B test/run_cmu_browser.py` with Node Playwright, Edge and the
  local public batch to check both host layouts. The browser runs offline, intercepts all
  requests and substitutes test images. It checks direct letter text before interaction,
  canonical URLs, descriptions and titles through navigation and history, including a
  synthetic new collection. Search crawlers need JavaScript to render individual letters.
  Also check the UI in a browser. Try
  Chicago, “one huge fellow”, German translations, a scan-only item, a
  source-only item, story navigation, the older reader and archive bookmarks.
  Check collection filters, dates with multiple letters, the month arrows,
  touch previews and returning from a letter to the same calendar position.
  Verify title navigation, the full summary in the reader and Details, citation
  copy, zoom and back navigation at desktop and phone widths. The staged
  archive uses the website preview’s original-letter catalogue and scans.
  Run `python preview.py --correspondence` in the website checkout with both
  public releases prepared for a combined preview.
- Follow [the release notes](../outputs.md#correspondence-explorer).
  The existing operator command `./scripts/Publish-CmuBatch.ps1 -PublishLayout`
  **uploads to production**. Run only with explicit authorization. It
  rebuilds from source and transfers the scripts, styles and icons before the three
  entry pages. The shared reader wrapper is generated by
  [cmu_reader.py](../../scripts/cmu_reader.py). Preserve its legacy behavior.
- The expanded calendar needs a [new date index](archive-data.md#correspondence-calendar)
  from a data build. Later presentation changes can use `-PublishLayout`.
- [cmu_layout.py](../../scripts/cmu_layout.py) builds 15 files for all publication paths.
  It reads the original reader templates, analytics and discovery script from the
  website checkout, applies its metadata function before hashing and requires a second
  pass to leave each page byte-identical. Keep the website’s script unchanged and bump
  affected reader asset versions when editing. The 12 assets precede the three HTML pages.
- The data plan continues to protect the approved data hashes. Rebuild the layout even
  for a frozen snapshot or an interrupted release. Check the layout hashes immediately
  before transfer and verify the published files on the primary domain. A successful
  layout-only update with a verified data baseline saves
  `local/cmu-diplodocus-douglass/source/verified-reader-layout.json`. Only a separate
  `-Verify` can accept that complete layout for the matching manifest in place of the
  batch layout. A new data publication must match its own staged files.
