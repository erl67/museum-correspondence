# Bird Projects handoff · 17 December 2026

The correspondence move is live. The Bird Projects homepage, ORNIS search links,
GoatCounter paths, both publishers and both hosting configurations have been updated.
The two domains serve the same files under `public_html/birds/`. Keep links relative
to the page so readers stay on the domain they opened.

| Destination | cmbirds.org |
| --- | --- |
| Explorer and Page Pairs | [Open archive](https://cmbirds.org/correspondence/) |
| Original letter folders | [Open folders](https://cmbirds.org/correspondence/letters/) |

## Links from the Bird Projects index

| Link | Relative destination |
| --- | --- |
| Correspondence heading | `./correspondence/` |
| Diplodocus | `./correspondence/?collection=diplodocus` |
| Earl Douglass | `./correspondence/?collection=douglass` |
| Andrew Carnegie | `./correspondence/?collection=carnegie` |
| Smith and Shufeldt | `./correspondence/letters/?Smith` and `./correspondence/letters/?Shufeldt` |
| Archive record | `./correspondence/?letter=<archival-id>` |
| Original letter | `./correspondence/letters/?letter=<archival-id>` |

Use the full `ltr_` ID. Copy link and Copy citation build an absolute address from
the current reader directory, without copying the visitor’s filters. ORNIS still
searches the original folders at `../correspondence/letters/?q=…`.

## Release responsibilities

- **website** owns the index, shared assets, ORNIS links, routing and
  original reader templates in `dist/correspondence/letters/`. The website’s
  `--web-only` command protects both reader trees while allowing targeted search
  metadata updates on the three public entry pages. Its `--correspondence` command
  publishes the original letters’ catalogue and scans. The compatibility command
  `publish_correspondence.py` uses the same publisher.
- **museum-correspondence** owns [Explorer sources](../website/correspondence/).
  [Publish-CmuBatch.ps1](../scripts/Publish-CmuBatch.ps1) builds all three hosted pages,
  the original reader’s archive navigation and the collection analytics module
  using the current website checkout. See [publication options](outputs.md#correspondence-explorer).
  The local batch directory keeps its historical name. Use the updated checkouts
  together. Earlier ZIPs and transfer lists have obsolete paths.
- **New collections** use the same Explorer directory. Register their keys in
  [cmu_collections.py](../scripts/cmu_collections.py), add any new scan folder to
  `cmu_stage.py` in the website project, and check the intended homepage links.
  The manifest supplies collection tabs and the reader builds the fixed analytics
  labels from the configured collection keys.
- The scan tree remains at `scans/Correspondence/`. No Atlas, Drive or Apps Script
  deployment is part of this move. The archived Apps Script source points to the
  website because it runs on a separate origin.

**The website and correspondence publishers can run independently in either order.**
The website owns `discovery_publish.metadata`, `dist/assets/discovery.js` and whole-site
sitemap generation in `discovery.py`. Correspondence uses that same transformation and
ships the exact script with every reader layout. Both publishers leave a corrected
entry page unchanged when applying the metadata rules again. Publish the website on its
normal schedule to include new URLs in the complete sitemaps.

The shared script creates one canonical link for each Explorer or historical reader
view. It prefers `https://cmbirds.org/` on both the root and `/birds/` layouts.
Explorer supplies collection and record titles and descriptions, and uses published
manifest keys to extend that link for future collections. Public People and biography
views share the single static `/correspondence/people.html` canonical. Open Graph
titles retain the source page titles. The host’s secondary-domain `X-Robots-Tag`
exclusion remains in effect. This workflow only processes public reader pages.

## Saved bookmarks

The old `letter-reader/diplodocus-and-earl-douglass/` prefix redirects permanently
to `correspondence/`. The remaining `letter-reader/` paths redirect permanently to
`correspondence/letters/`. Both preserve queries and suffixes. The specific rule
must precede the general rule. A saved `/letter/ltr_…` goes to the original reader
for ID lookup. Only records present in the published archive continue to Page Pairs.
The bare shortcuts and broad `corr…` matching rule have been retired.

Leave the rules in `public_html/.htaccess` and `public_html/birds/.htaccess` in
place permanently. The shared file needs both host conditions even
when the parent has matching rules. The website’s `--redirects` option targets
only the shared file. The tracked parent also contains a separate ORNIS alias
that was absent on the host and was left out of this deployment.

The owner removed `public_html/birds/letter-reader/`. Redirects still work on both hosts.
The [data release guide](cmu/archive-data.md) covers the version 2 manifest, record
groups, publisher requirements and cleanup. Keep public links on the reader URLs.
The generated JSON filenames can change at every release.
