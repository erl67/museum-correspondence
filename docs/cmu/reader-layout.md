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

## Where to edit

The maintained reader files are in
[website/letter-reader/diplodocus-and-earl-douglass/](../../website/letter-reader/diplodocus-and-earl-douglass/).
The existing path serves Diplodocus, Earl Douglass and Andrew Carnegie.
The manifest controls which tabs and counts appear.

| File | Responsibility |
| --- | --- |
| [index.html](../../website/letter-reader/diplodocus-and-earl-douglass/index.html) | Explorer structure, search controls, links, header illustration, viewer and dialog containers, asset versions |
| [catalogue.css](../../website/letter-reader/diplodocus-and-earl-douglass/catalogue.css) | Shared reader styling and the redesign scoped under `body.archiveExplorer`. Keep the older reader usable. |
| [catalogue.js](../../website/letter-reader/diplodocus-and-earl-douglass/catalogue.js) | Explorer, filters, story selections, specimen references, record details, navigation, page pairing, zoom and transcription display |
| [archive-data.js](../../website/letter-reader/diplodocus-and-earl-douglass/archive-data.js) | Manifest, index and record reads, term postings, archive membership check for legacy bookmarks |
| [favicon.svg](../../website/letter-reader/diplodocus-and-earl-douglass/favicon.svg) | Fossil Mount browser tab icon for Explorer and Page Pairs |

The favicon and the [source designs](../../website/letter-reader/diplodocus-and-earl-douglass/favicon-options/)
carry `CC0-1.0` notices in their source files. To switch designs, replace
`favicon.svg` and bump its version in `index.html`.

The standalone mockups were design references. They contain a small sample
and embedded media. The four working files above already implement the
chosen design using real records. No mockup, old website mirror, exported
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
  and document type. Keep quoted phrases, pagination, the random transcribed
  letter button, URL state and return to the filtered results. Full-text
  search uses term indexes and checks candidate records for phrases.
- Keep **Explore by story** visible, with chronological routes, context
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
  **Transcription**. On a readable page of a record labelled with one
  non-English language, offer the **Google Translate** link in that row,
  including when the selector is present. The link opens the selected page's
  original text with its saved line breaks in a new tab. If the link would
  be too long, switch to the source language and copy a passage to paste
  there. Language metadata describes the whole record, so the automatic
  link is omitted on mixed-language records.
- Keep Smith and Shufeldt on the existing bird reader via `../?Smith` and
  `../?Shufeldt`. The shared `/letter/<id>` route enters the older reader.
  Only confirmed archive IDs redirect into Page Pairs. Preserve folder
  shortcuts, historical bookmarks and both site hosts. Leave the homepage,
  Atlas, Ornis, egg slips, taxidermy and other projects alone.

## What the layout adds to the records

The package includes **editorial content** in browser JavaScript. A layout
release makes those words, labels and search terms public even though it
uploads no catalogue, scans or transcription files. No new transcription
run, data release, website deployment, commit or push was performed for
the redesign. Check current publication state separately if needed.

The existing [publication code](../../scripts/cmu_publication.py) builds
`display_title`, sender and recipient from the shorter part of the source
title when possible, with explicit metadata as a fallback. Many initials
were already present. The old list used the display title and a three-line
preview. The index already limited a distinct summary to 360 characters
and suppressed a summary identical to the catalogue title.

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
For nodes 86654 and 86663, [CM 84](https://ericlaslo.com/birds/atlas/?layer=paleontology-types&record=84)
and [CM 94](https://ericlaslo.com/birds/atlas/?layer=paleontology-axial&record=94)
give historical context drawn from existing evidence. For node 87234,
[CM 3018](https://ericlaslo.com/birds/atlas/?layer=paleontology-types&record=3018)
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
- In the initial check, 146 Python and 64 JavaScript tests passed with
  no skips. Three mocked SDK tests needed process-local proxy settings
  cleared for the offline rerun. Also check the UI in a browser. Try
  Chicago, “one huge fellow”, German translations, a scan-only item, a
  source-only item, story navigation, the older reader and archive bookmarks.
  Verify title navigation, the full summary in the reader and Details, citation
  copy, zoom and back navigation at desktop and phone widths. The staged
  archive omits the older Smith scan files, so the legacy routing and folder
  checks did not establish that those images load on the live site.
- Follow [the release notes](../outputs.md#diplodocus-and-earl-douglass).
  The existing operator command `./scripts/Publish-CmuBatch.ps1 -PublishLayout`
  **uploads to production**. Run only with explicit authorization. It
  rebuilds from source and transfers the scripts, styles and favicon before the two
  entry pages. The shared reader wrapper is generated by
  [cmu_reader.py](../../scripts/cmu_reader.py). Preserve its legacy behavior.
- The package is a snapshot in the ignored folder
  `local/correspondence-layout-review/Correspondence-Layout.zip`. Its seven
  files are relative to `public_html/birds/`. It omits the homepage, scans,
  records, manifest, term index and redirects. Rebuild after any corrections.
  Normal archive publication also rebuilds the reader from current source and
  verifies the hosted layout. Bump affected asset versions when editing.
