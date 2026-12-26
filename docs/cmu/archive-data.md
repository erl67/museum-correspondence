# Publishing data for Correspondence Explorer

The [release commands](../outputs.md#correspondence-explorer) are unchanged.
The publisher uses Python and Node.js to build static files locally. Node must
be on PATH or available in the desktop runtime. No npm install is required.
The transcription service, archival store, Drive exports and public scan paths
are independent of the reader's storage format. Original folder letters still
use the separate `correspondence/letters/catalogue.json`.

## Opening and searching the archive

A first visit requests `manifest.json`, the filter choices and one prepared
page of up to 50 results. The same shortcut works for a single collection.
The manifest holds collection, document and transcription counts. The
original reader can show archive counts without downloading the Explorer.
**Browse by type** counts all matches in the selected collections. A
search or other filter narrows the counts across all result pages. Each
number previews switching to that type with the other filters applied.
Collection-only counts use the manifest where available.

A permanent record link uses the archival ID in `?letter=`. The directory
locates a small lookup table using the first two hex digits after `ltr_`.
An entry gives the row number, neighboring records in featured order and
nearby transcribed records in the collection. The browser can open a shared
letter without downloading every summary or running a search. Older ID links
first check the original reader's catalogue, then the archive lookup.

For more pages, filters and other sort orders the reader loads a table of
numbers and precomputed orders. The table omits the summaries and full letters.
The Sender and Recipient dropdowns use the existing filter choices. A record
can match any checked variant in each field and must satisfy both fields when
both are used. Selected names travel in repeated `sender` or `recipient` URL
parameters. Older links with a single value still open the same filter.
A browse file holds up to 64 rows. A record file groups up to 32 documents
by ID prefix. Groups split further above 256 KiB unless only one document
remains. Each document retains its full archival ID, original page order,
transcription, uncertainty, links, evidence, references and source information.

Metadata search narrows results using one-, two- and three-character sequences
and whole-word matches across the supported fields. The reader checks ambiguous
matches in the original browse rows. Transcription and annotation words are
indexed by their first two characters. Quoted phrases can require additional
document reads. Broad searches, more distinct filter choices, and a greater
share of transcribed records can still increase processing and transfer sizes.

## Correspondence calendar

The `calendar` entry gives the year ranges per collection in `years` and
a content-addressed index in `file`. A new data release adds every public
record to the calendar. The reader also accepts older indexes containing
dated letters only.

Each record belongs to one date group based on its catalogue date.

- `days` holds `[YYYYMMDD, collection position, browse row number]` for
  records with a valid day.
- `monthOnly` holds `[YYYYMM, collection position, browse row number]` for
  records dated to a month. Each month exposes those records under **Day unknown**.
- `otherDates` holds `[collection position, browse row number]` for remaining
  records, including year-only dates, ranges, invalid dates and undated items.
  **Other dates** shows the catalogue date in each preview.

The collection position indexes `groups`. The `size` and `browse` fields
reuse the directory's page size and file names. Row numbers and collection
positions belong to the same release as the manifest.

The calendar code, styles and index load when a reader opens either calendar.
Page Pairs opens at the record's catalogue month and marks its day when known.
Only the visible months and up to two on each side have grids in the page.
Browsing months and changing collections use the loaded index. A preview
reuses a loaded row or fetches its browse page directly. Records on that
page share the request. Previews use the existing summary or availability
note and link to the stable record. The scan and full text load on opening it.

## Index of correspondents

The sidebar link to `people.html` appears when a release includes the optional
`people` asset. Introduce the page with a data and layout release together.
The page reads only the manifest and one content-addressed JSON file.
It builds a profile's text and links when opened. Search accepts initials,
alternate spellings and either name order. Select a result or press Enter
to isolate a match. Clearing the search keeps the collection and sort order.

Page Pairs uses the optional `bios` field on a browse row. It holds two
lists of positions in this release's `people` file, sender first. The
builder resolves the names once and refreshes positions even on reused
rows. The positions never identify people across releases. The letter
view requests the file on the first hover, focus or tap and reuses it
for later letters in that tab. Older rows and names without a profile
stay plain text. The archive and calendar lists do not request profiles.

[cmu_people.py](../../scripts/cmu_people.py) reads the public sender and
recipient fields in the Explorer collections. An entry can have zero letters
if the person only appears in another document type. Counts include undated
and partly dated letters.
Each catalogue record contributes at most once per person per role.
Separate copies count separately. Joint signatures credit each named person.
Only the primary exchange counts in titles that also describe enclosures.
Total adds sent and received. No count uses mentions in transcribed text.

Each count links to the archive with the exact index name in `correspondent`,
a `role` of `sent`, `received` or `total`, the current collection selection,
`type=letter` and `order=Oldest first`. The letter-only filter excludes
telegrams. The existing `type=letters` still includes telegrams. Removing
the type filter shows other document types for the same person.

The builder writes sender and recipient row positions for each name in
`filters.correspondents`, including joint headings and aliases. These
positions are local to the release. The archive uses them without loading
biographies. Rebuild data with the reader for the first release. Earlier
manifests lack `correspondentFilters` and show plain counts.

Maintain public names, aliases, life years, prose and references in
[cmu_people.json](../../scripts/cmu_people.json). Use a surname-first key
and include the catalogue spelling in `aliases`. Keep names with different
identities separate. For example, the two La Plata records headed A. Herrera
are distinguished by node from the Mexico City correspondence. Review new
abbreviations, institutional headings and joint names against the underlying
records before grouping them. An unrecognized personal name gets an archive
note and a link. Bracketed and question-mark attributions stay in the
counts and are flagged in the expanded entry.

Write up to two short paragraphs in an encyclopedic style. Cover the person's
career and accomplishments and describe any documented work with the
Carnegie Museum. Distinguish museum work from service to the library,
technical schools or other Carnegie institutions. Explain specialist terms
in plain language and cite biographical references in `sources`.

For a confirmed identity, use the optional `wikipedia` field for a direct
HTTPS article URL. Check names, dates and occupation against the article.
Prefer English when available. The reader marks other languages with
their code. Omit the field for uncertain identifications, namesakes and
articles about related people or organizations. When the evidence establishes
only a name, a possible identity or a single transaction, set
`identificationOnly` to true and put a concise identification note in `bio`.
Both the index and letter heading label these notes. Avoid inferring a career
from a letter's subject. Each collection links to a representative record, preferring
letters with a clear attribution and a date. These editorial choices do
not alter catalogue titles, transcriptions, reviews or handwriting context.
Prepare fresh data after changing the profiles or matching rules.

## Release maintenance

- [cmu_publication.py](../../scripts/cmu_publication.py) projects public
  records. [cmu_data.py](../../scripts/cmu_data.py) groups records, writes
  indexes and calculates the inventory. [cmu_index.cjs](../../scripts/cmu_index.cjs)
  uses the reader's own name, date, sort and editorial rules. Rebuild the
  data with `-Publish` when changing those rules, indexed editorial text
  or story membership. Reserve `-PublishLayout` for presentation edits.
- The version 2 manifest references immutable JSON under
  `correspondence/data/xx/`. The folder is the first byte of the file's
  SHA-256 digest in hexadecimal. File names include the full digest.
  Numeric row positions apply only to their release. Never use these numbers
  or file paths for citations or relationships.
- The publisher compares file names with the previous verified release and
  transfers new data before switching the manifest. The verified baseline
  includes published IDs, reading coverage, file inventory, layout hashes
  and scan revisions. The directory also resolves saved links to
  [consolidated Carnegie copies](andrew-carnegie.md#consolidating-complete-copies).
  `-Verify` checks a completed transfer and can finish
  recording the baseline after an interruption.
- [cmu_cleanup.py](../../scripts/cmu_cleanup.py) records superseded files in
  `local/cmu-diplodocus-douglass/source/retired-archive-data.json`. Files
  become eligible after seven days. Reused files drop off the list.
  After **Publication complete**, the publisher starts a separate cleanup
  process if files are due. It stops starting new files after 10 seconds.
  The publisher allows 20 seconds total, including SFTP connection setup.
  The verification-only and layout-only commands never delete hosted files.
- Use [`-Cleanup`](../outputs.md#correspondence-explorer) to process all files
  currently due without the publication time limit. It takes the publication
  lock, checks the staged manifest and inventory against the saved verification,
  and checks the hosted manifest, paths and checksums before removing generated
  archive JSON. Run it before staging a different release. Progress is saved
  after every 20 files and after the final partial batch. An interrupted batch
  can be checked again, including files already missing from the host.
  Keep the publisher's SFTP setup and website backup dependencies available.

## Hosting capacity

Folder distribution helps file management. Grouping records reduces file
usage. Budget separately for scans, which normally require one file per hosted
page. Count the other projects on the same account, directories, new uploads
and files awaiting retirement when planning capacity. The December 2026
account limit was 300,000 files. Keep the stable external IDs and page
revisions as the keys for any future change of search or storage service.
