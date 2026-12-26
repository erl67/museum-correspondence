# Andrew Carnegie Correspondence intake

The Carnegie Library of Pittsburgh holds the Andrew Carnegie Correspondence Collection. CMU
catalogues it under the Andrew Carnegie Collections umbrella. The import uses item-level series
and digital object identifiers to determine membership and keeps clippings, telegrams, enclosures
and other material in the same inventory as the letters.

- [CMU Libraries umbrella collection](https://digitalcollections.library.cmu.edu/cmu-collection/andrew-carnegie-collections)
- [POWER Library supplementary catalogue](https://digitalcollections.powerlibrary.org/3NF1O1gsgj1FcdXLs3tsxsevyF7/items?q=%22Andrew+Carnegie+Correspondence+Collection%22)

## Staging files

Keep the working package under `local/cmu-andrew-carnegie`. Its `source` folder preserves the
raw catalogue pages and IIIF manifests. The `items` and `jpegs` folders contain parsed source
records and ordered, full-resolution JPEGs with checksums and page receipts. The intake resumes
from these files after an interruption.

| File | What to check |
| --- | --- |
| `catalogue-selection.json` | Browse coverage and node gaps checked against item-level membership |
| `item-summary.tsv` and `inventory-audit.json` | Field coverage, source rights, expected canvases, downloaded and staged bytes, and errors |
| `supplementary-reconciliation.json` | POWER Library holdings and candidate matches by title and date |
| `power-supplement.json` and `candidate-document-mirrors.json` | Reconciled alternate sources and other complete page sequences for duplicate review |
| `attachment-and-bundle-review.json` | Source associations and multiple catalogued documents in one archival bundle |
| `cross-collection-candidates.json` | Exact hash matches and possible counterpart letters for staff review |
| `manifest.json` and `grouping.json` | Stable archival IDs, source citations, and ordered scan paths |
| `grouping-with-existing.json` | Candidate inventory overrides that include the previous groups and Carnegie |
| `reader-preview` | Shared reader layout and browse shards built locally |
| `REPORT.md` and `stage-verification.json` | Intake totals and offline verification of the staged inventory and reader |

Count catalogue records and IIIF canvases separately. A catalogue extent of one item can include
several letters, an envelope, or enclosures. Source descriptions, associated records and
individual pages provide the evidence for document boundaries. A shared title or correspondent
suggests a connection for review. Keep rights statements and flag any source restriction for
resolution before release.

The first three duplicate decisions kept the CMU entries below. The POWER Library copies
match every page in order. Both source records and scan sets remain in the intake.

| Letter | CMU item | Excluded POWER Library copy | Matching pages |
| --- | --- | --- | --- |
| Carnegie to Frew, 16 July 1896 | 85491 | `3NF9BVUZaIOSohgSdOaYBR9OYDr` | 3 |
| Clark to Carnegie, 29 November 1896 | 84918 | `3NF92TBJy4dsXasYYnsg4F8uSmt` | 4 |
| Lambie to Carnegie, 4 December 1889 | 85806 | `3NF8eaT6IigQDfDkNfwRo7vrtSg` | 1 |

## Consolidating complete copies

Record reviewed complete matches in `local/cmu-andrew-carnegie/public-duplicates.json`.
Each decision identifies a retained source and records the ordered page checksums for all
matching copies. Keep the decision file alongside the source manifests and the working store.
Changed page receipts require a fresh comparison. The batch queue skips the duplicate entries
and can reuse a selected saved reading of the same complete sequence.

Explorer lists the retained scan sequence and links to the duplicate catalogue records under
**Additional source**. An earlier Explorer link to a consolidated copy opens the retained entry.
When another copy has the stronger transcription, the release pairs that saved reading with the
retained scans by page position and links to its **Transcription source**. Its original result
and review history stay associated with the source record in the working store. An editorial
summary can draw on multiple saved readings. If the supporting reading or summary changes, a later
release uses the current selected reading's summary until staff revisit the editorial combination.

Consolidate each complete scan sequence independently. A different draft, signed version,
annotated copy, enclosure or partial scan sequence can carry its own record and citation.
Use `Publish-CmuBatch.ps1 -PrepareSnapshot` to stage a duplicate decision against a fixed reading
export and review the result before publication. A selected alternate transcription is tied to
its saved content. If that reading changes, confirm the new selection in the decision file
before preparing another release.

The telegram to S. H. Church dated 14 April 1911 has a POWER Library Date field of `1011-04-14`.
The catalogue title and the telegram's receipt stamp give 1911. The item-specific correction in
[the collection configuration](../../scripts/cmu_collections.py) supplies the reader date and
queue order. The original source metadata and the published scan path are retained.

## Scan-only release

The scan release appends the Carnegie collection to the last verified public archive. It preserves
the published browse indexes and transcriptions for the earlier collections. The main Bird Projects
index links to Andrew Carnegie and labels transcription as in progress.

The initial scan release included 2,231 Carnegie catalogue records and 3,777 hosted page images.
Twelve catalogue records link to 16 page images at their source. Two of those were flagged by
page-image false matches. The scan of Carnegie to William Nimick Frew, December 15, 1906, differs
from Loeb to Church, August 4, 1906. The scan of Frew to Carnegie, December 31, 1900, differs from
Sedgwick to Carnegie, November 9, 1904. The publisher now uses complete page sequences that pass
the denser comparison recorded in `candidate-document-mirrors.json`.

The project owner approved hosting Carnegie scans that POWER Library marks Copyright Not
Evaluated. The owner also confirmed the catalogue error for the August 1, 4 and 7, 1906 letters
from William Loeb Jr. to Samuel H. Church. Their signature blocks identify Loeb as secretary to
President Theodore Roosevelt. The reader credits William Loeb Jr. (1866–1937) and retains the
catalogues’ original creator and rights fields. The verified update added 11 page images across
six POWER Library entries and three CMU entries, bringing the Carnegie total to 3,788 hosted
page images. The CMU entries for Ellery Sedgwick
(86285), John W. Beatty (86386) and Andrew Carnegie to Robert A. Franks (86392) retain source scan
links in that release. A reading snapshot keeps the existing scan coverage.

The owner approved both scans and transcriptions for [Beatty to Carnegie](https://cmbirds.org/correspondence/?letter=ltr_62f03ef4907957d3b00de54378151d26)
(CMU 86386, 18 April 1907, two pages) and [Carnegie to Franks](https://cmbirds.org/correspondence/?letter=ltr_396a626f76ab5a94bcc9f3978fc1f9c3)
(CMU 86392, 19 April 1907, one page). `CARNEGIE_APPROVED_LETTERS` in
`scripts/cmu_collections.py` matches both the catalogue node and archival identifier.
A regular release adds the three scans. Verification compares each hosted JPEG with
its original checksum. Both letters retain CMU’s catalogue rights statements.

[Theodore Roosevelt Center biography](https://www.theodorerooseveltcenter.org/encyclopedia/politics-and-government/william-loeb-jr/)

Prepare this release with `scripts/publish_cmu_release.py prepare --scan-only --include-collection carnegie`.
Inspect the local upload plan before running the authorized publish command.

## Handoff after the earlier batch finishes

The staged scans go in the `Andrew Carnegie` folder under the correspondence Drive root. Keep
the source receipt package locally with the store. After the earlier batch finishes, merge
Carnegie's grouping rows with the current inventory overrides and refresh only the new Drive
folder. If the existing overrides have changed, rebuild the combined grouping file from the latest
inventory before refreshing. Check the plan before the live run.

```powershell
.\scripts\Transcribe-CmuBatch.ps1 -Collection carnegie -PlanOnly -Limit 20
```

Use the same command without `-PlanOnly` to enter the existing queue. It uses the same page
schema, provider settings, quota, request preparation, review and relationship history. Collection
context and the public label are defined in [the CMU collection configuration](../../scripts/cmu_collections.py).

After transcription and review, `Publish-CmuBatch.ps1 -IncludeCollection carnegie` prepares the
combined release for inspection. It uses the same record and term shards, ordered media and
stable `correspondence/?letter=<id>` links. The Andrew Carnegie filter uses `?collection=carnegie` on the existing
CMU catalogue URL. Follow the separate [website release workflow](../outputs.md#correspondence-explorer)
when the combined release is ready.
