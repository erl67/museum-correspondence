# Outputs and automatic updates

The collection store is the saved record of inventory, results and changes. Reports and
viewer JSON are generated from it. For the Drive collection, use `local/full-collection`
as the store and `local/full-exports` as the output directory on every export/transcription
command. The default `local/collection` and `local/exports` belong to the fixture workflow.
The program does not remember the last `--output` directory.

## Local files

| File beneath `local/full-exports` | Contents |
| --- | --- |
| `readable/<folder>/<letter filename>.txt` | One readable letter report with ordered page text, annotations, catalogue details and notes |
| `combined.txt` | All active letters' readable reports together |
| `letters/<ltr_ID>.txt` | Diagnostic report with IDs, request provenance and revision details |
| `catalogue.csv` | One row per letter, including status, names, date, summary and readable report path |
| `images.csv` | Ordered image IDs, current paths, source hashes and any supplied Drive mappings |
| `evidence.csv`, `entities.csv` | Metadata quotations and extracted people, places, subjects and other entities |
| `relationships.csv`, `unresolved.csv` | Saved connection decisions/candidates and unresolved references |
| `records.json` | Current records, selected results, review history, people and relationships |
| `viewer.json` | Reading bundle: text, summaries, metadata, ordered scans, availability, connections and provenance |

Local per-letter reports and structured exports also retain retired records. Combined text
and Drive per-letter publication use active letters. Use the website project's publication
workflow to prepare the files for public reading.
A status report is generated even when a complete reading is unavailable.

The viewer bundle includes `processed_at` from the latest recorded attempt end for each letter,
including failed and incomplete readings. `transcribed_at` records the saved time of a current
complete reading. Refresh existing data with `export` to pick up the new
field from the saved journal without making a transcription request.

Current generated files are rebuilt, not edited in place as authoritative records. Make
lasting text/metadata changes through the [review workflow](review.md), then export. Local
export files may be overwritten; obsolete local filenames are not automatically removed.

## Enable copies beside the scans

```powershell
.\.venv\Scripts\python.exe -m correspondence --store "local/full-collection" export --output "local/full-exports" --publish-text
```

This creates local exports first, then saves the following beneath the input root recorded
in the store (`G:\My Drive\Correspondence` for this collection):

| Published path | Contents |
| --- | --- |
| `<folder>/<letter filename>.txt` | Individual letter report, using the letter stem without the page suffix |
| `<folder>/<folder>_transcriptions.txt` | Combined reports for that output folder |
| `Correspondence_transcriptions.txt` | All active letter reports |
| `Correspondence_viewer.json` | Exact byte copy of the freshly generated local `viewer.json` |

Publication is remembered in the store's `text_publication` journal events. Later commands
that refresh outputs also publish, even when `--publish-text` is omitted. A different
`--output` directory changes the local destination, but published copies still go to the
same recorded scan root. There is currently no command-line switch to disable remembered
publication for that store.

Use the global `--local-exports-only` option before `inventory`, `transcribe`, or `export`
when the local working outputs include material awaiting publication review. It skips the
managed Drive copies for that invocation and retains their ownership history. The local output
still contains the entire collection. Pass the option on each command until the managed copies
can be refreshed safely. Use a rights-filtered input for the website mirror.


## When files refresh

| Command/action | Local exports | Published copies, when enabled |
| --- | --- | --- |
| `inventory` | After saving the inventory | Refreshed from the saved state |
| `transcribe --letter`, `--all` or `--pending` | After each returned result, including reuse, and at normal batch completion | Refreshed at the same points |
| `export` | Regenerated from saved records, with no transcription requests | Refreshed at the same time |
| `review`, `match`, `reconcile-paths` | No immediate refresh; run `export` afterward | Updated by that later export |
| `show`, `dry-run` | No changes | No changes |
| Edit a profile/configuration file | No changes to saved readings or exports by itself | No changes |

Rerunning one letter regenerates the collection-wide files using that letter's new current
result and the other letters' saved results. During a batch, outputs can contain a mixture
of already refreshed letters and letters awaiting processing. There is no background watcher
or automatic polling of local changes. A hard interruption can leave outputs behind the
saved store; use `export` to bring them up to date.

`match` recalculates correspondence candidates. Export includes the saved matching state;
it does not run a new search for candidates. After changed readings or references, run:

```powershell
.\.venv\Scripts\python.exe -m correspondence --store "local/full-collection" match
.\.venv\Scripts\python.exe -m correspondence --store "local/full-collection" export --output "local/full-exports"
```

## How the website receives new readings

The [original folder reader](https://cmbirds.org/correspondence/letters/)
serves Smith and Shufeldt letters. The [Explorer](#correspondence-explorer) serves
the larger collections. Each uses its own directory and the same archival ID format.
Use the copy button in the appropriate reader. See the [Bird Projects handoff](bird-projects-handoff.md)
for the equivalent cmbirds.org links and which publisher owns each file.

1. Add and transcribe scans in `G:\My Drive\Correspondence`. The collection store retains the
   results and the program refreshes `local/full-exports` and the enabled working copies on Drive.
2. Refresh the public mirror through the website project using the current scans and reading
   outputs. The current local reading bundle is `local/full-exports/viewer.json`, with a
   working copy at `G:\My Drive\Correspondence\Correspondence_viewer.json`. Prepared files in
   `local/viewer-deployment` and archived exports are snapshots.
3. After the website mirror is updated, open the public catalogue and the updated letter.
   Verify that the expected text and scan pages are present.

The Python commands refresh local and Drive files. Updating the website mirror is a separate
step owned by the website project. Google Drive remains the working collection. The public
reader serves the mirrored files from the website, without Apps Script or Drive file IDs.

### Correspondence Explorer

[Browse the correspondence archives](https://cmbirds.org/correspondence/).
See the [CMU transcription guide](cmu/README.md) for Gemini processing and source attribution.
The Explorer uses `correspondence/?letter=<id>` and includes the original CMU
collection, item and page citations. The browser loads a prepared first page, counts and
filter choices. It uses the archival ID to locate a single document in a small group.
Search combines indexed metadata with word-prefix matches in transcriptions and
annotations. See [how the reader loads and retires files](cmu/archive-data.md).
Open the archive from Bird Projects or from the expandable sections below the letter folders
in the correspondence reader. The sections show letter and telegram counts and link to the
correspondence or all records in each collection. In the Explorer, use the collection tabs
or the collection checklist under **Filters**. Each tab counts the records that would
match in that collection with the other filters applied. Combine text search with surname-first
sender and recipient lists, year, document type, and language. The Language list uses saved
transcription metadata. Preparing an archive release consolidates recognized language codes,
names and spellings into standard English labels in the filter and on individual record pages.
Multilingual records match each recorded language, and **Any language** also includes records
with no language recorded. Existing availability links still work.
The year is the archive catalogue year.

**Explore by date** follows the selected collections. Drag or swipe across
months or jump to one from the list. Remove a filter with its chip under
the calendar heading. Selected senders and recipients have one chip per name.
**Clear all filters** shows the full selection for the chosen collections.
Hover over or tap a colored date to preview a record. Use the preview arrows
to see other records on that date.
**Day unknown** appears in months with month-only records. **Other dates**
holds year-only dates, ranges and undated records. Select the month heading
in the reader to open the full calendar. **View on calendar** in the reader
footer outlines the record's date or its date group.

Select a record title to start reading. Each row shows a preview, its collection and document
type, and a **Details** button. **Random record** draws from the current results. With all
types selected, it draws from transcribed letters when available.
The reader shows the full summary once above the scan and transcription pairs. Use
**Letter details** or **Record details** at the end of the record for the same summary, sources,
and the optional citation. **Copy link** copies the stable record URL. **Licensing & attribution**
appears in the footer. [Reader layout handoff](cmu/reader-layout.md)
The Explorer reports record views to GoatCounter under fixed collection paths.
Search terms, names, and individual record IDs stay out of those analytics hits.
The [calendar event guide](cmu/reader-layout.md#calendar-events-in-goatcounter)
explains how to compare previews, month changes and letter opens in the two calendars.

Use the saved CMU release workflow after reviewing a new round of these transcriptions. It merges
the current batch into its own archive release and transfers the checked files through the
website project's correspondence publisher. The generic correspondence-only publish command
does not assemble the extra CMU citations, browsing page, or batch release list. The older
reader catalogue remains small and continues to serve its original records.

To publish interface changes to the existing CMU reader while transcription is in progress, run:

```powershell
.\scripts\Publish-CmuBatch.ps1 -PublishLayout
```

This publishes the current Explorer, People and historical letters pages. It reads
the folder reader templates, analytics and search metadata from the current sibling
`ericlaslo-website` checkout. It stages a temporary layout, uploads the shared discovery
script and other assets before the entry pages, then checks the published files against
the staged bytes. It uses the saved website publisher login and leaves the transcription
export, staged data and batch release plan alone. If interrupted, repeat `-PublishLayout`.

**Correspondence and website publication are independently safe in either order.**
Each correspondence release applies the website’s metadata rules to the three public
pages and includes the same `assets/discovery.js`. A website release can reapply those
rules without rewriting the corrected pages. No second publication is needed to restore
search metadata. The website project owns the complete sitemaps and updates them in its
own release cycle. See [release responsibilities](bird-projects-handoff.md#release-responsibilities).

Use a data release to update the [calendar index](cmu/archive-data.md#correspondence-calendar)
or change date rules, indexed editorial text, sort rules, specimen search or story membership.
To publish the latest completed transcriptions and current reader layout together, run the
publisher after the batch saves its working export. The same command can pick up completed
records while a batch is still running.

```powershell
.\scripts\Publish-CmuBatch.ps1 -PublishAll
```

`-PublishAll` and `-Publish` run the same release. The publisher takes a snapshot from the latest
fully written working export and sends changed archive files with the current reader layout.
Readings saved after the snapshot are picked up on the next run. The About panel counts readings
in the published archive index. A pending full or scan-only
release retains its prepared collection and scan changes. If a snapshot's manifest is already
live after an interruption, `-Publish` finishes that release before a later run takes a new snapshot.

For an optional separate review, use `-PrepareSnapshot`, inspect
`local/cmu-diplodocus-douglass/batch-website-upload.json`, then use `-Publish -UsePrepared` to
publish that exact snapshot. Keep one publication workflow open at a time.
The snapshot fixes the approved data. Full, incremental, scan-only and prepared releases
always rebuild the current reader before transfer, including when resuming an older plan.
If an interrupted upload left stale entry pages, resume the data release with `-Publish`
or use `-Publish -UsePrepared` for the reviewed snapshot. Use `-PublishLayout` alone
when the data release is already verified.

Use the separate full preparation when adding or changing scans or collections, or to refresh
relationships before publication.

```powershell
.\scripts\Publish-CmuBatch.ps1
.\scripts\Publish-CmuBatch.ps1 -Publish
```

Keep `local/cmu-diplodocus-douglass` with the store. It contains the archive item metadata and
checksums and verified public baselines. If the hosted archive changes after preparation, reconcile
the newer release and prepare again. A regular release also requires its working export to match.
The website receives the changed JSON
and any new scans before the manifest references them. Existing JPEGs are reused. A corrected
transcription updates the affected record group, browse pages and indexes. The
publisher uses Node.js to run the shared reader rules locally.
The publisher checks the existing homepage collection links. The website checkout maintains the permanent homepage entries.
If the upload finished but verification was interrupted, run `.\scripts\Publish-CmuBatch.ps1 -Verify`.
This checks the host without uploading files. Following a separate layout publication,
verification can also use the complete set of layout hashes saved for that same verified
archive manifest. A mixture of files from different layouts fails verification.

After **Publication complete**, the publisher can spend up to 20 seconds on SFTP cleanup.
If cleanup pauses or times out, the release has already passed verification. The next
publication resumes cleanup automatically. To finish a large backlog in one session,
run the following command once the publisher exits.

```powershell
.\scripts\Publish-CmuBatch.ps1 -Cleanup
```

This removes [superseded archive JSON](cmu/archive-data.md#release-maintenance) from
the host and local staging folder after seven days. It reports progress every 20 files
and at the end. You can interrupt it and run the same command again. It uses the last
verified release and does not upload files or run transcription.

Additional collections use the same manifest, browse pages and stable record URLs.
The verified baseline already includes Andrew Carnegie. Keep its source inventory and Drive
receipts alongside the earlier batch. [Andrew Carnegie intake and handoff](cmu/andrew-carnegie.md)

## Publication errors and recovery

The store records ownership hashes for published files. An unrelated or edited file at a
managed destination blocks replacement, so preserve it separately and resolve the collision
before retrying. Superseded owned Drive reports are archived into the store before removal.
Only exact managed paths are excluded from later scan discovery.
Copies that already match the regenerated content keep their existing Drive files.

Results are durable before export begins. Local exports are written before publication, so
Drive being unavailable or an output collision does not lose the saved reading. Restore the
destination and run the `export` command again. Do not rerun transcription merely to recreate
a text file or viewer bundle. Drive for desktop handles synchronization of working copies.
Refresh the public mirror separately after recovering the current outputs.
