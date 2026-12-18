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

A permanent record link uses the archival ID in `?letter=`. The directory
locates a small lookup table using the first two hex digits after `ltr_`.
An entry gives the row number, neighboring records in featured order and
nearby transcribed records in the collection. The browser can open a shared
letter without downloading every summary or running a search. Older ID links
first check the original reader's catalogue, then the archive lookup.

For more pages, filters and other sort orders the reader loads a table of
numbers and precomputed orders. The table omits the summaries and full letters.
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

## Letter calendar

The optional `calendar` entry in the version 2 manifest gives the first and
last years per collection in `years` and a content-addressed index in `file`.
Prepare a new data release to introduce it. A layout update alone leaves
the controls hidden with an older manifest. A release without dated letters
omits the entry.

The builder uses the same dates and document types as the catalogue. It
includes letters with a valid year, month and day, even when only scans are
available. Partial dates, impossible dates, telegrams and other document
types remain searchable in the catalogue. No missing day is inferred.
The index records `[YYYYMMDD, collection position, browse row number]` for
each letter, ordered by date and then archival ID. The collection position
indexes `groups`. The `size` and `browse` fields reuse the directory's page
size and file names. Row numbers and collection positions belong to the
same release as the manifest.

The catalogue uses the year ranges for its entry above **Explore by story**.
The calendar code, styles and index load on opening the calendar or a dated
letter. Only the visible months and up to two on each side have grids in
the page. Browsing months and changing collections use the loaded index.
A preview reuses a loaded row or fetches its browse page directly. Other
letters on that page share the request. Previews use the existing summary
or availability note and link to the archival ID. The scan and full text
load when a reader opens the letter.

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
  and scan revisions. `-Verify` checks a completed transfer and can finish
  recording the baseline after an interruption.
- [cmu_cleanup.py](../../scripts/cmu_cleanup.py) records superseded files in
  `local/cmu-diplodocus-douglass/source/retired-archive-data.json`. A later
  verified publication removes those still unused after seven days. Reused
  files drop off the list. The cleanup checks the hosted manifest, paths
  and checksums before removal. It only targets generated archive data.
  The verification-only and layout-only commands never delete hosted files.
  There is no scheduled cleanup job. Keep the publisher's SFTP setup and
  the website backup dependencies available for this step.

## Hosting capacity

Folder distribution helps file management. Grouping records reduces file
usage. Budget separately for scans, which normally require one file per hosted
page. Count the other projects on the same account, directories, new uploads
and files awaiting retirement when planning capacity. The December 2026
account limit was 300,000 files. Keep the stable external IDs and page
revisions as the keys for any future change of search or storage service.
