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
viewer is retained as a reference. The correspondence reader links to the Diplodocus and
Earl Douglass archives below its letter folders. See [the archive reader](docs/outputs.md#diplodocus-and-earl-douglass).
The current `test/inputs` contains 25 tracked JPEGs
in two correspondent folders, forming eight provisional letters with 2, 4, 2, 4, 2, 7, 3,
and 1 ordered pages. The original six scans remain byte-identical after their external move
into `Shufeldt, Percy` and relabelling from A–D to numeric page suffixes. These are source
fixtures, not verified reference transcriptions, and do not establish confirmed reply links.

## Common tasks

| Task | Guide |
| --- | --- |
| Add a newly scanned correspondent folder | [Add a batch to the existing collection](docs/drive-transcription.md#add-a-new-folder-to-the-existing-collection) |
| Reread one letter or a selected set | [Rerunning letters](docs/rerunning.md) |
| Supply recognition notes for an individual writer | [Handwriting recognition and writer profiles](docs/handwriting.md) |
| Understand how IDs are created and retained | [Letter IDs, image IDs and revisions](docs/schema.md#identity-and-inventory) |
| Understand report and viewer updates | [Outputs and automatic updates](docs/outputs.md) |
| Set up the Drive collection for the first time | [Drive transcription guide](docs/drive-transcription.md) |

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
account allocation before choosing to run them. No live requests were made while implementing
this version.

Copy `.env.example` to `.env` and enter your own key locally. The example contains no key.
If `.env` already exists, keep it rather than replacing it with the empty example.
The program reads that file only when explicitly passed; it also supports `GEMINI_API_KEY`
or `GOOGLE_API_KEY` in the process environment. Never commit credentials.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Edit .env locally; do not paste its contents into a report or commit.
.\.venv\Scripts\python.exe -m correspondence transcribe --letter "LETTER_ID_FROM_INVENTORY" --env-file .env
.\.venv\Scripts\python.exe -m correspondence transcribe --all --env-file .env
```

These commands use the default fixture store. For the Drive collection, use the commands
in the [Drive guide](docs/drive-transcription.md), including `--store "local/full-collection"`
and `--output "local/full-exports"` on each transcription/export command. The output path
from `inventory` is not remembered by later commands.

Defaults are `gemini-3.5-flash-lite`, temperature `1.0`, high thinking. There is no automatic
provider/model substitution. The local allocation is 2 starts/minute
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
The [CMU batch workflow](docs/outputs.md#diplodocus-and-earl-douglass) covers manual PowerShell
transcription batches and incremental publication of their readings.
Failed readings print their saved error details in the terminal. If the batch stops, an
explicit message says that remaining letters were not attempted. A 503 high-demand response
can exhaust the bounded retries; retry `--pending` later without inventorying again.

To explicitly try Gemini 3.8 Flash, use the [alternate-model configuration](docs/configuration.md#opt-in-gemini-38-flash).
Its example uses one attempt per letter and a 20-attempt daily allocation. The normal model
remains `gemini-3.5-flash-lite`; models never switch automatically.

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

Read the public catalogue at **[ericlaslo.com/birds/letters](https://ericlaslo.com/birds/letters)**.
Share individual letters as `https://ericlaslo.com/letter/<archival-id>` using the full `ltr_…` ID.
For example, open the [November 5, 1903 letter](https://ericlaslo.com/letter/ltr_c96bfb206c5e5c608ec2f1416426d2e8).

`G:\My Drive\Correspondence` remains the main working directory for new scans, transcription,
and generated working copies. The public website reads files mirrored to its own hosting.
Google Drive and the Google Apps Script viewer are no longer used to serve the public collection.
After updating the working collection, refresh the mirror through the website project. See the
[output and mirror workflow](docs/outputs.md#how-the-website-receives-new-readings).
For changes limited to the CMU reader interface, use `.\scripts\Publish-CmuBatch.ps1 -PublishLayout`.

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

Original content is licensed under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
The [software terms](LICENSE) allow noncommercial use, modification and sharing of the code.
Credit the project by name and link to the source where practicable.
Collection materials and third-party works retain their own terms.
