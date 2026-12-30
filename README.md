# Museum correspondence

Transcription and cataloguing of historical museum correspondence, with searchable text,
structured metadata, and connections between letters. The application inventories scanned
letters, reads their ordered pages, and builds a searchable catalogue. Letters may be filed
under different correspondents; relationship matching searches the whole saved collection.

Routine commands leave source scans unchanged. An explicitly authorized naming migration
can rename files with byte verification and identity reconciliation. Filename names and dates
are provisional hints. The document reading, normalized search values, and staff corrections
remain separate.

The Python command line processes the working collection on Google Drive. The public website
serves mirrored copies of the scans and transcription outputs. The former Google Apps Script
viewer is retained as a reference. Explore the collections on
[cmbirds.org](https://cmbirds.org/correspondence/).
The [original letter folders](https://cmbirds.org/correspondence/letters/) keep their separate reader.
In Explorer, **Explore by date** opens a continuous calendar for the selected collections.
Remove individual filters and selected names with their chips. **Clear all filters** shows the whole selected collection.
Hover over or tap a colored day to preview a record, then select the preview to read it.
The month beside the record works the same way. The calendar includes every document type,
with separate entries for partial dates. It uses the [published calendar index](docs/cmu/archive-data.md#correspondence-calendar).
The [GoatCounter event guide](docs/cmu/reader-layout.md#calendar-events-in-goatcounter)
lists the separate usage counts for the full calendar and the reader calendar.
The [archive data guide](docs/cmu/archive-data.md) explains the static search indexes,
grouped records and automatic retirement of superseded JSON. Preparing a data release
uses Python and Node.js. Transcription and reading the website do not require Node.js.
See the [Bird Projects handoff](docs/bird-projects-handoff.md) for links, redirects and publisher responsibilities.

The current `test/inputs` contains 25 tracked JPEGs
in two correspondent folders, forming eight provisional letters with 2, 4, 2, 4, 2, 7, 3,
and 1 ordered pages. The original six scans remain byte-identical after their external move
into `Shufeldt, Percy` and relabelling from A–D to numeric page suffixes. These are source
fixtures, not verified reference transcriptions, and do not establish confirmed reply links.

## Common tasks

| Task | Guide |
| --- | --- |
| Transcribe CMU archive material or inspect its Gemini prompt | [CMU archive transcription guide](docs/cmu/README.md) |
| Check Andrew Carnegie catalogue coverage, staging and duplicate decisions | [Andrew Carnegie intake](docs/cmu/andrew-carnegie.md) |
| Maintain the Correspondence Explorer and Page Pairs reader | [Reader layout handoff](docs/cmu/reader-layout.md) |
| Prepare and publish the latest saved CMU transcriptions | [CMU publication workflow](docs/outputs.md#correspondence-explorer) |
| Add a newly scanned correspondent folder | [Add a batch to the existing collection](docs/drive-transcription.md#add-a-new-folder-to-the-existing-collection) |
| Reread one letter or a selected set | [Rerunning letters](docs/rerunning.md) |
| Supply recognition notes for an individual writer | [Handwriting recognition and writer profiles](docs/handwriting.md) |
| Understand how IDs are created and retained | [Letter IDs, image IDs and revisions](docs/schema.md#identity-and-inventory) |
| Understand report and viewer updates | [Outputs and automatic updates](docs/outputs.md) |
| Set up the Drive collection for the first time | [Drive transcription guide](docs/drive-transcription.md) |

## CMU Libraries Correspondence Archive

The CMU archive covers letters, telegrams, field notes, reports, forms, maps, photographs,
and printed material. The Diplodocus and Earl Douglass collections come from the Carnegie Museum
of Natural History. The Andrew Carnegie intake covers the Andrew Carnegie Correspondence Collection
held at the Carnegie Library of Pittsburgh. The batch uses Gemini to read one complete archival item
at a time.
The [CMU transcription guide](docs/cmu/README.md) follows an item from the queue through the
prompt, the response checks, and the saved transcription.

### How the Gemini prompt works

The batch reads the existing inventory and journal, sorts unfinished items by CMU catalogue date,
and selects one [document reading guide](scripts/cmu-reading-guides) per item. The guide helps
Gemini read the layout and vocabulary of a letter, form, report, map, photograph, or printed item.
For example, the form guide asks it to keep quantities, weights, and consignees aligned with
their rows. The letter guide emphasizes fossil names, quarry labels, dates, and enclosures.

[The prompt builder](correspondence/prompt.py) assembles four text sections in this order.

1. **Shared transcription rules.** Read all pages in the original language, preserve spelling and
   page boundaries, compare repeated letterforms, and mark unresolved text with markers such as
   `[uncertain: reading]` and `[illegible]`.
2. **Document reading guidance.** Insert the selected guide for the item.
3. **Contract skeleton.** Supply a JSON template with one entry per actual image ID, in the correct
   order. It asks for page text and annotations, a summary, metadata, names and other entities,
   correspondence references, notes, and optional translations.
4. **Source context.** Include filename and folder hints, the saved page grouping, and approved
   names and aliases. The scan must support any reading or identification. A normalized value
   for search has its own field, alongside the original wording and an exact evidence quote.

The request contains that text, then a label and JPEG for each page. The default model is
`gemini-3.5-flash-lite` with high thinking and temperature `1.0`. Request preparation can shrink
submitted copies to fit the request budget while keeping every page in order. The batch saves
the exact prompt and raw response, checks the returned JSON and page coverage, and saves a
revision before refreshing the TXT, CSV, and viewer exports. A structurally complete reading and
staff approval have separate statuses. [Prompt and validation details](docs/cmu/README.md#how-the-prompt-is-built)

### Run or inspect a CMU batch

From PowerShell, use the existing CMU inventory and local configuration.

```powershell
.\scripts\Transcribe-CmuBatch.ps1 -PlanOnly -Limit 20
.\scripts\Transcribe-CmuBatch.ps1 -Limit 20
```

`-PlanOnly` lists the selected items without a Gemini request. `-ArchiveItem 86663` limits the
queue to that source catalogue number. The batch skips completed items
and resumes from saved results. At the end of a transcription run, the console shows
the token counts Gemini reported and how many attempts supplied each count. It shows
a cost estimate when configured rates and sufficient token counts are available.
Truncated responses stay pending and can use a higher
output cap on the next run. See the [CMU guide](docs/cmu/README.md#run-or-inspect-a-batch)
for configuration, retries, and where to find the exact prompt from a past attempt.
Use `-Collection carnegie` to select the Andrew Carnegie intake after it joins the working inventory.
The [intake guide](docs/cmu/andrew-carnegie.md) covers staging and the handoff to the shared queue.
The Beatty and Franks letters of April 18–19, 1907 are approved for display
with all three scans and their searchable transcriptions.

Read the [CMU archive](https://cmbirds.org/correspondence/) or
see the [website release workflow](docs/outputs.md#correspondence-explorer).

The correspondence and website publishers can run independently in either order.
To publish reader and search metadata changes alone, run
`scripts/Publish-CmuBatch.ps1 -PublishLayout`. It includes the website’s shared discovery
script and checks all three public entry pages. No follow-up website publication is needed.

Run `scripts/Publish-CmuBatch.ps1 -PublishAll` to publish the latest completed readings and
current reader layout together. **Publication complete** means the release passed its
website checks. The publisher then spends a short time cleaning up old archive JSON.
For a large backlog, `scripts/Publish-CmuBatch.ps1 -Cleanup` resumes removal of
[superseded files](docs/cmu/archive-data.md#release-maintenance) without another upload.

Under **Filters**, open **Sender** or **Recipient** and check the name variants
to include. Clear either field there, then select **Apply filters**.
The [Index of correspondents](docs/cmu/archive-data.md#index-of-correspondents)
opens below the calendar. Search by name, choose a collection or sort by letters
sent, received or both. Select a count to see the matching letters in that
collection, oldest first.

In Page Pairs, hover over a name in the letter heading, focus it with
Tab or tap it to read the biography or identification note. Select the
name in the popup for the full index entry and references. A Wikipedia
link opens the person's article in a new tab where a match is available.
Press Escape or tap outside to dismiss the popup.
Use **Text language** to switch to saved English when available.
For readable pages in records with at least one known non-English language, use **Google Translate**
beside the transcription to open the original text in a new tab, including when a saved
translation is available. [Reader layout handoff](docs/cmu/reader-layout.md)

## Scan filenames

Use `Sender-Recipient_YYYYMMDD_01.jpg` for new scans, for example
`Smith,D-Todd_19031105_01.jpg`. Number every scan, including single-page letters,
with at least two digits. Keep the same letter stem and increase `_01`, `_02`, etc.
Use `YYYYMM`, `YYYY`, or `undated` when the date is incomplete; use `-a`, `-b`
before the page suffix for separate letters with the same sender, recipient and date.
See the [naming guide](docs/naming.md) for examples and migration safeguards.

The reader supports both date separators. The existing Shufeldt scans and reports use
the earlier hyphen before the date. Individual TXT reports follow their letter's scan
stem with the compact date and omit the page suffix.

## Install on Windows

Use Python **3.12 or newer**. From PowerShell:

```powershell
Set-Location "C:\Users\x5769\Documents\GitHub\museum-correspondence"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m correspondence --help
```

The sibling egg-slip checkout is not needed at runtime. Node.js is needed only for viewer
tests. There is no database server or web service to run locally.

## Start with the collection, without service requests

```powershell
.\.venv\Scripts\python.exe -m correspondence dry-run --input "test/inputs"
.\.venv\Scripts\python.exe -m correspondence inventory --input "test/inputs"
.\.venv\Scripts\python.exe -m correspondence show
```

`dry-run` reads and decodes images, checks grouping, hashes, and whole-letter payload sizes.
It needs no credentials and creates no reports, journals, quota reservations, or output folders.
`inventory` creates the persistent local records and reports under `local/`.

For the full collection, use its actual scan directory and a separate store:

For step-by-step Windows instructions covering both Drive subfolders and `.txt` output,
see [Transcribe the Drive collection](docs/drive-transcription.md).
For existing completed letters, use [Rerun after a prompt update](docs/prompt-rerun.md);
`--pending` deliberately skips them even when the prompt changes.

```powershell
.\.venv\Scripts\python.exe -m correspondence --store "local/full-collection" inventory --input "G:\My Drive\Correspondence" --output "local/full-exports"
```

Check that the selected root contains the intended scans. Windows `desktop.ini` folder settings
are skipped; other unsupported/unreadable files
remain visible. Files in different folders are not merged just because the names/dates match.
Ambiguous groups require a [reviewed grouping override](docs/review.md) before transcription.

## Transcribe when ready

Only `transcribe` can contact Gemini. It sends the selected letter's **complete ordered image
set**, filename/folder hints, approved correspondent names/aliases from this store,
and any explicitly selected handwriting context to Google. Names are candidates for reading
initials and abbreviations, not proof of a letter's author or approved handwriting examples.
Requests may incur costs. Confirm the institution's collection-data handling arrangements and
account allocation before choosing to run them.

Set `GEMINI_API_KEY` in your local `.env` file for the commands below. The CLI also accepts
`GEMINI_API_KEY` or `GOOGLE_API_KEY` from the process environment when `--env-file` is omitted.

```powershell
.\.venv\Scripts\python.exe -m correspondence transcribe --letter "LETTER_ID_FROM_INVENTORY" --env-file .env
.\.venv\Scripts\python.exe -m correspondence transcribe --all --env-file .env
```

These commands use the default fixture store. For the Drive collection, use the commands
in the [Drive guide](docs/drive-transcription.md), including `--store "local/full-collection"`
and `--output "local/full-exports"` on each transcription/export command. The output path
from `inventory` is not remembered by later commands.

Transcription uses `gemini-3.5-flash-lite` with temperature `1.0` and high thinking.
The local allocation is 2 starts/minute
and 100 attempts/day, including retries. **It is not an additional provider allowance.**
The egg-slip application may share the same Google project quota; coordinate allocations.
See [configuration](docs/configuration.md) before using the full collection.

Repeat the same command to continue. Exactly matching complete results no more than 48 hours
old are reused without a request. Older results remain archived but a transcription rerun may
spend again. Use `export` to read or regenerate older work for free. `--fresh` explicitly
requests another transcription and retains previous revisions. Interrupted requests with an
unknown service outcome require inspection and explicit `--retry-interrupted`.
Use `transcribe --pending` to process only letters without a current complete result,
regardless of cache age. This is the usual continuation command after exporting saved work.
For a specific document layout or vocabulary, `--reading-guide PATH` adds instructions
to the selected requests. See the [Drive transcription guide](docs/drive-transcription.md#5-transcribe).
Failed readings print their saved error details in the terminal. If the batch stops, an
explicit message says that remaining letters were not attempted. A 503 high-demand response
can exhaust the bounded retries; retry `--pending` later without inventorying again.

## Handwriting recognition for individual writers

Each request reads all pages of one letter together. The reading instructions compare
repeated letterforms, capitals, joins and abbreviations across those pages, follow sentences
across page breaks, and revisit difficult passages, names and technical terms.

For a particular hand, an optional local profile supplies checked observations and up to five
text examples tied to source image IDs and hashes. Select it with `--profile` on each command.
The same profile applies to every letter selected by that command, so run different hands
separately. Profiles supply text and source references; they do not attach sample image crops.
Past transcriptions are not automatically learned or reused as handwriting examples.

The store's names and aliases are supplied automatically as name candidates. Those name
records are separate from handwriting profiles: identifying a sender does not select a hand.
See [the handwriting guide](docs/handwriting.md) for profile creation, selection and versioning.

## Rerun one letter

List the saved letters and copy the complete `ltr_...` ID beside the desired scan filenames:

```powershell
.\.venv\Scripts\python.exe -m correspondence --store "local/full-collection" show
.\.venv\Scripts\python.exe -m correspondence --store "local/full-collection" transcribe --letter "LETTER_ID_FROM_INVENTORY" --fresh --env-file .env --output "local/full-exports"
```

`--fresh` requests a new reading even when a recent result exists. Omit it to allow matching
results up to 48 hours old to be reused. Repeat `--letter` to select several letters; add
`--profile "local/handwriting/percy-v1.json"` only after creating that profile. Every selected
letter is read in full. Unchanged scans need no new inventory.

Keep the same store: a fresh reading receives a new `rev_...` revision under the existing
`ltr_...` letter ID and `img_...` page IDs. A letter ID is initially derived from the collection
namespace and exact folder/letter stem, then retained in the saved inventory. It does not
encode the current transcription or revision. [Identifier details](docs/schema.md#identity-and-inventory)
explain the construction and how renames/regrouping are handled.

All reports refresh after each saved result. If `--publish-text` has been enabled for this
store, the individual and combined Drive text files and `Correspondence_viewer.json` refresh
too. Use `export` to rebuild outputs from saved readings without another transcription.
See [rerun options and recovery](docs/rerunning.md) and [automatic updates](docs/outputs.md).

## Read, review, and connect letters

Default outputs:

| File | Use |
| --- | --- |
| `local/exports/readable/<source folder>/<letter filename>.txt` | Staff report: ordered letter text, annotations, separate plain-English notes and review status |
| `local/exports/combined.txt` | All active letter readings in one text file |
| `local/exports/letters/ltr_….txt` | Detailed diagnostic report with archival IDs, JSON evidence and technical provenance |
| `local/exports/catalogue.csv` | One row per letter, including blocked/unprocessed/failed/retired records |
| `images.csv`, `evidence.csv`, `entities.csv` | Related tables with stable IDs; current scan paths, evidence, and identifiers |
| `relationships.csv`, `unresolved.csv` | Proposed/confirmed/rejected links and references to unidentified letters |
| `records.json`, `viewer.json` | Structured export and viewer bundle |
| `local/collection/journal.jsonl`, `blobs/` | Durable history, original responses, request context and submitted image bytes; back these up |

Open CSVs using Excel's **Data → From Text/CSV** and set identifier columns to **Text** to
preserve leading zeros. Formula-like cells are prefixed with an apostrophe in CSV only.
The canonical transcription and plain-text report are unchanged.

To also save named text files beside the original scans on Drive, enable publication once
for that store:

```powershell
.\.venv\Scripts\python.exe -m correspondence --store "local/full-collection" export --output "local/full-exports" --publish-text
```

This writes `<letter filename>.txt` in each scan folder, a `<folder>_transcriptions.txt`
combined file in each correspondent folder, and `Correspondence_transcriptions.txt` at the
collection root. It also writes `Correspondence_viewer.json`, a structured copy of the local
viewer export, alongside the staff text files. Later `inventory`, `transcribe` and `export` commands for that
store refresh these copies automatically. Drive for desktop syncs these generated files.
Unowned files, edited reports and scans are never overwritten. Only exact managed output
paths are excluded from later scan discovery. See the [Drive guide](docs/drive-transcription.md).
Superseded managed Drive reports are archived in the local store before removal; edited
reports block replacement or removal. Earlier paths remain in historical provenance.
`review`, `match` and `reconcile-paths` save changes but require a subsequent `export` to
refresh these files. The [output guide](docs/outputs.md) lists every trigger and destination,
including how the working outputs feed the website mirror.

```powershell
.\.venv\Scripts\python.exe -m correspondence show --letter "LETTER_ID_FROM_INVENTORY"
.\.venv\Scripts\python.exe -m correspondence review --file "local/review.json"
.\.venv\Scripts\python.exe -m correspondence match
.\.venv\Scripts\python.exe -m correspondence export
```

Review JSON specifies the saved revision, corrected fields/text, reason/source and optional
reviewer. To correct Separate Notes or extracted names/places/species, supply complete `notes`
or `entities` arrays in the same revision-bound review; page edits do not update them
automatically. See the [review walkthrough](docs/review.md#metadata-summaries-and-current-limits).
Corrections are append-only. Metadata approval, word-for-word transcription approval,
grouping and relationship review have separate states. New source pages or a new service
revision leave prior corrections in history and require deliberate rebasing.
Changing page text returns transcription, metadata and relationship review to `in_progress`;
changing metadata, notes or entities returns metadata and relationship review to `in_progress`, unless the same
review explicitly sets their status. Moving source files outside this program leaves their
old inventory paths marked missing; it never silently merges records by matching hashes.

Reply candidates retain evidence and alternatives. They are never confirmed automatically.
A reply link points **from the reply to the earlier letter**. Staff can confirm or reject
individual links; rematching preserves those decisions. Missing referenced letters stay
unresolved. Shared subject matter alone does not establish a reply.

## Viewer and verification

Use **Copy link** in the Explorer or **Copy letter link** in the original reader.
The link keeps the visitor’s domain and the full archival ID. It omits search terms and filters.
For example, open the [November 5, 1903 letter](https://cmbirds.org/correspondence/letters/?letter=ltr_c96bfb206c5e5c608ec2f1416426d2e8).

`G:\My Drive\Correspondence` remains the main working directory for new scans, transcription,
and generated working copies. The public website reads files mirrored to its own hosting.
Google Drive and the Google Apps Script viewer are no longer used to serve the public collection.
After updating the working collection, refresh the mirror through the website project. See the
[output and mirror workflow](docs/outputs.md#how-the-website-receives-new-readings).
The CMU archive release turns recognized language names and codes into standard English labels
for its filter and letter details.

Register reusable display aliases and confirm abbreviated catalogue dates through the
[local review workflow](docs/review.md#standard-catalogue-names). These are separate from
transcription, attribution certainty and relationship matching. Normal inventory, transcription
and export commands reapply the saved names automatically, including to new letters and fresh
responses. Keep using the same collection store; no repair script is needed for reruns.
Known aliases no longer produce filename/name conflict warnings; ambiguous or different people
still do. Date confirmations survive ordinary reruns but require review after a new transcription
revision or changed evidence. A valid filename date provides a catalogue fallback when the
document date cannot be used. The former reader's setup and tests are documented in the
[legacy Apps Script guide](apps_script/viewer/README.md).

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s test -t . -v
node --test apps_script/viewer/test_viewer.cjs
```

These are offline checks for the transcription tools and legacy Apps Script reader. Check the
website mirror through the website project after publication.

More detail: [configuration](docs/configuration.md), [transcription conventions](docs/transcription.md),
[schema and identifiers](docs/schema.md), [review](docs/review.md),
[handwriting profiles](docs/handwriting.md), [relationships](docs/relationships.md),
[testing](docs/testing.md), [project handoff](docs/PROJECT_HANDOFF.md).

## Licensing & Attribution

Original content is licensed under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)
unless an individual file carries a different notice.
The [software terms](LICENSE) allow noncommercial use, modification and sharing of the code.
When sharing under those terms, credit the project by name and link to the source where practicable.
Collection materials and third-party works retain their own terms.

### CMU archive attribution

CMU Libraries provided the digitized scans from the Carnegie Museum of Natural History and the
Carnegie Library of Pittsburgh.
The Museum Correspondence project handles scan processing, Gemini transcription, and the reader.
The original documents and scans retain their applicable rights. Consult the rights statement
on each CMU source record.
[CMU Libraries Diplodocus Collection](https://digitalcollections.library.cmu.edu/cmu-collection/carnegie-museum-natural-history-diplodocus-collection) ·
[CMU Libraries Earl Douglass Collection](https://digitalcollections.library.cmu.edu/cmu-collection/carnegie-museum-natural-history-earl-douglass) ·
[CMU Libraries Andrew Carnegie Collections](https://digitalcollections.library.cmu.edu/cmu-collection/andrew-carnegie-collections)
