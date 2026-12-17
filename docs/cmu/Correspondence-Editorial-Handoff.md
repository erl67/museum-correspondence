# From museum letters to stories, specimens and places

**Editorial handoff for the correspondence project · 17 December 2026**

## Directive for the receiving chat

Help me bring out the history in our museum correspondence. Start with Diplodocus, Earl Douglass and Andrew Carnegie. A reader should be able to see what happened, read the actual page, follow the next development, and open the relevant specimen or place in the Collection Atlas. Keep the approved Explorer and Page Pairs design. The immediate assignment is editorial work. Keep it separate from page redesign, transcription processing and publication.

Use the **museum-correspondence** checkout. Read `AGENTS.md`, `docs/PROJECT_HANDOFF.md` and `docs/cmu/reader-layout.md`. Inspect the current state before relying on this snapshot. The implemented reader is under `website/correspondence/`. The Atlas project is a reference for link behavior. No change to Atlas, the homepage or the separate Smith and Shufeldt reader is requested.

For a first pass, bring me a small, source-checked editorial preview. Start with the Reed and Peterson letters below. Give me the two public summaries, a story introduction, reading order, one verified quotation, specimen or place links where justified, and a separate evidence note. Flag any proposed link that would overstate the evidence. Keep that work local for review. This handoff gives no authorization to publish, commit, push, modify archival data or run another transcription batch.

## How the approved version worked

The original records supplied the scans, transcriptions where available, catalogue fields, existing summaries and relationship evidence. The redesign added a small set of editorial choices in `catalogue.js`.

| Code | Current responsibility |
| --- | --- |
| `guides[letter_id]` | Display names, short descriptions, extra search vocabulary, selected excerpts and story membership |
| `paths` | Story titles, dates, teasers and introductions |
| `entryFor`, `excerpt`, `recordExtras` | Choose the list preview, limit its length and retain the fuller source description in details |
| `storySet`, `storyFor` | Order available records chronologically and choose the featured story |
| `specimenRef`, `specimenLink` | Build qualified catalogue links to Atlas |

The first package had 15 custom summaries. Five take precedence over existing text and ten describe scan-only records. Four curated stories linked 14 different documents. The transcription service did not generate these routes. A newly transcribed record can still show an older editorial summary until someone reviews it. Place links from correspondence are a proposed addition. Atlas already understands the destinations.

## Find the detail that changes the reader’s understanding

Read the whole document when possible, including the last page, enclosures and annotations. Compare nearby letters from other people. Look for a decision, a constraint, a surprise or an observation that changed someone's mind. Write down the specific evidence and the page before composing the teaser.

| What appears in the catalogue | What to look for in the document |
| --- | --- |
| Freight arrangements | What exactly was moving, how big was it, and what decision could hold it up? |
| Field report | What did the collector think was in the ground? Which later observation challenged that interpretation? |
| Staff correspondence | Who gave an order, who objected, and what could happen to the work? |
| Museum gift | Could the recipient actually fit the mount in the building? What had to be moved, recast or rebuilt? |
| Routine field note or receipt | Does it place someone at a site, narrow a date, identify a shipment or distinguish two specimens? |

Let routine records stay routine. A precise invoice description is useful. Avoid invented conflict, hindsight presented as contemporary knowledge, and claims of priority or historical importance without evidence.

## Write the list summary

Aim for two short sentences, usually 35–55 words. Put the most interesting supported fact first. The next sentence should explain its consequence or leave the reader with the real question the writer was trying to resolve. The viewer shortens previews around 355 characters. Keep the hook well inside that limit.

- The row already gives the date, collection, type and correspondents. Skip openings like “In this letter dated…” and “The author discusses various matters.”
- In the heading, expand initials only when supported. In the prose, surnames generally suffice. Preserve the exact source names, spelling variants and search aliases separately.
- Prefer active verbs, concrete objects and meaningful quantities. Preserve the difference between a plan and a completed shipment, a complaint and an established fact, or a field identification and a later taxonomic revision.
- Keep the complete archival summary and transcription available. For a scan-only record, say which page supports any new account. If only the catalogue is available, identify it as catalogue context. A summary of a study belongs under historical context with a citation.
- Put quotation marks only around words located in the document. Record page and scan ID. Preserve uncertainty and qualifiers. Check transcription line breaks, hyphenation and handwriting against the scan before quoting.

### Three worked examples

**31 March 1908 · Hampton to Holland · node 86749, p. 1**

The catalogue describes shipping arrangements. The point of the letter is an unresolved handoff.

> Thirty-four cases of plaster casts are about to leave New York for Paris aboard *La Gascogne*. The brokers need Holland to settle one last question. Who will take charge of the cargo at Le Havre?

**11 April 1908 · Douglas Stewart to W. J. Holland · node 86751, p. 1**

The formal summary ranges across museum business. A reader following the exports has a more specific reason to open it.

> Holland has teased Stewart about the metric system. Stewart answers with his arithmetic. The French specimen comes to 51 cubic yards and the German one to 49, close to the shipper’s estimate.

**20 April 1908 · Douglas Stewart to James H. Cook · node 86755, p. 2 and following**

> Utterback has resigned. Stewart offers to send Peterson to Cook’s quarry on May 1 if the museum gets exclusive access. That would pull the only available man Stewart trusts to run the Pittsburgh laboratory.

The condition and the cost make the decision interesting. This is Stewart’s account of a resignation and a proposed replacement. Neither Peterson’s departure nor Cook’s agreement is established here.

## Build a story around a question

Start with a question a reader can answer better after opening the documents. Pick the smallest set that moves it forward. Two conflicting accounts can be enough. Record what each item contributes, order the documents by supported date and mark any gap. Link an item to multiple stories when it does distinct work in each. A thematic sequence alone does not establish a reply, an enclosure or a historical causal link.

The four original paths are **One skeleton, then a quarry**, **Moving Dippy**, **A dinosaur for Europe** and **Who owns the quarry?** Keep source-backed summaries independent of the story so they still make sense in search results. Write the story introduction last. Its promises, dates and events must be supported by the documents actually linked.

### Proposed fifth story · Who was in charge at Camp Carnegie?

**27–28 May 1900 · Two letters to Holland, one day apart**

> On Sunday morning Peterson rode into camp carrying an order from Hatcher. Reed appealed to Holland that day. On Monday, Peterson wrote to Holland about the same confrontation. Reed thought a promise had been broken. Peterson had a quarry to keep running.

1. **[W. H. Reed to W. J. Holland, 27 May](https://ericlaslo.com/birds/correspondence/?letter=ltr_28cd57ab10d75093b5106b672234f374)** · node 86662 · Box 1, Folder 56, Document 1 · pp. 1–2

   > Hatcher has ordered Reed to turn over the fossils, supplies and accounts to Peterson. Reed says the order breaks a verbal agreement. He appeals to Holland and draws the line at taking orders from Peterson.

   Reed underlines his refusal on page 2. “I will never strike a pick in the ground under Mr. Peterson” is visible in the scan. Keep the following qualification in context. Reed still acknowledges Peterson’s abilities as a collector.

2. **[O. A. Peterson to W. J. Holland, 28 May](https://ericlaslo.com/birds/correspondence/?letter=ltr_ff1bfdcb9e925327953bf1ad59adcac4)** · node 86663 · Box 1, Folder 55, Document 1 · p. 1

   > Peterson says Reed agreed to surrender the museum’s quarry, cabin and tools but refused to work under him. Peterson has hired back one of the men and plans to keep digging while he waits for instructions.

**Why these two belong together.** The difference between surrendering property and accepting a new boss explains how both men could be telling the truth. These are parallel accounts sent to Holland. Neither letter settles what Holland promised or how the dispute ended. Look for Holland’s decision or Hatcher’s instructions as a possible third stop.

**Research lead.** A Camp Carnegie report, node 86660, describes 24 vertebrae in sight. The catalogue places it on 1 January 1900, but the staged page does not show that exact date. Keep the date qualification if using it as background.

## Identify the specimen without outrunning the evidence

Separate the physical fossil from a cast, a replica, a mount assembled from multiple individuals, a field number and a shipment. The name “Dippy” alone cannot identify every bone in a cast.

1. Extract the writer’s wording, field number, date, expedition, collector, quarry, rock unit and anatomy. Preserve historical names. Identify whether the writer is describing discovery, excavation, preparation or shipment.
2. Look for an explicit catalogue number. If absent, connect the field number or a distinctive combination of clues to accession records, field notes, published specimen histories and the actual Atlas card. Compare plausible alternatives. A date on a letter may follow collection by weeks.
3. Save the source page and the independent reference behind the match. Show the reason for a qualified link next to it. Preserve uncertainty even if a summary needs to be short.

| Evidence | Wording and action |
| --- | --- |
| The record names a verified catalogue number, or a unique cross-reference establishes it | Link the number itself. Give the page or cross-reference. |
| Several independent details converge, but a step remains inferential | Use **Likely specimen**, explain the inference and link the candidate. |
| Only the quarry, expedition or season agrees | Use **Related specimen** or **Field season context**. Prefer a place link if several candidates fit. |
| Evidence conflicts or only the taxon agrees | Retain a research lead. Leave the public specimen link out. |

### Three existing examples

- [CM 3018](https://ericlaslo.com/birds/atlas/?layer=paleontology-types&record=3018) · **Likely specimen**. On 26 August 1909 Douglass describes what he thinks is a single animal (87234, p. 3). The Atlas card gives *Apatosaurus louisae*, Earl Douglass and 17 August 1909. The key inference is the identification of the first quarry skeleton as field no. 1 in the [quarry history](https://npshistory.com/publications/dino/acm-v81n3-2013.pdf) (p. 153 and fig. 39). Compare the [specimen history](https://pmc.ncbi.nlm.nih.gov/articles/PMC8793732/). Never imply Douglass wrote the modern number in that passage.
- [CM 84](https://ericlaslo.com/birds/atlas/?layer=paleontology-types&record=84) · **Excavation context**. Wortman, 11 September 1899, node 86654, pp. 2–3. The card identifies the Quarry D *Diplodocus carnegii* holotype.
- [CM 94](https://ericlaslo.com/birds/atlas/?layer=paleontology-axial&record=94) · **Field season context**. Peterson, 28 May 1900, node 86663. The card lists Peterson and Gilmore, the 1900 season and Quarry D. The personnel dispute does not identify particular vertebrae.

Use the record’s actual layer and exact ID. Check the opened card. The generic URL is `/birds/atlas/?layer=<layer>&record=<encoded-id>` on ericlaslo.com and `/atlas/?layer=<layer>&record=<encoded-id>` on cmbirds.org. Preserve prefixes and leading zeros. Build the link from the viewer’s site root and use URL encoding.

## Link a dig site, city or town in the Paleontology Atlas

A place is a worthwhile destination on its own. First distinguish **where the letter was written**, **where the excavation happened**, **where a shipment went** and **where a specimen was collected**. Label that role on the link. A letter from Medicine Bow can discuss a different place. A city receiving a cast belongs in the shipping history.

### How to make the link

1. Confirm the historical place and jurisdiction using the document and an appropriate public reference. Resolve namesakes, old spellings and renamed towns. Record how precise the location is. Use a public, appropriately broad view for an estimate or sensitive site.
2. Open [Paleontology](https://ericlaslo.com/birds/atlas/paleo), choose the intended layers, and position the map. For a town or regional view, clear search and close the specimen card. For a quarry record list, search the actual locality wording and inspect the matches. Map zoom does not geographically limit the search.
3. Use **Share map view**, reopen the link in a clean tab and verify its extent, filters and panel. Check both desktop and phone. The Atlas saves the camera as **longitude, latitude, zoom**. A camera center is a viewing choice. It does not create a new locality pin or prove a findspot.
4. In the correspondence reader, link a short phrase such as **View the Jensen area**, **Explore Quarry D records** or **Written from Vernal**. Reserve the catalogue-number link for a specimen card. Keep the Atlas out of the reader header.

### Working examples checked locally

| Destination | Link | Why this choice works |
| --- | --- | --- |
| Town or field headquarters | [View the Jensen, Utah area](https://ericlaslo.com/birds/atlas/paleo#map=-109.4,40.4,9&closed=1) | Approximate regional view. Searching “Jensen” returned two collectors’ names, with localities in Powder Wash and Lily Park. The name search would mislead. |
| Specific dig site | [Explore Sheep Creek, Quarry D records](https://ericlaslo.com/birds/atlas/paleo#map=-106,42,6&q=Sheep+Creek%2C+Quarry+D&results=1) | Thirteen matching records in each local edition. The map is regional. The record list is the useful destination. |
| Broader collecting area | [Dinosaur National Monument records](https://ericlaslo.com/birds/atlas/paleo#map=-109.4,40.4,6&q=Dinosaur+National+Monument&results=1) | Both editions return records. The monument is broader than the Carnegie Quarry. |
| Confirmed precise edition only | [Carnegie Quarry search](https://ericlaslo.com/birds/atlas/paleo#map=-109.4,40.4,6&q=Carnegie+Quarry&results=1) | Returned 307 results in the local Precise edition and zero in the default edition. Use only after checking the destination edition. |

The map examples use the existing fragment format. The search belongs **after the hash**, alongside `map`. A stand-alone `?q=` does not restore the Atlas search. A shared map may include layers, padding and other state. Preserve those fields when they matter. Avoid sharing a draft query or an unrelated selected card. On cmbirds.org the equivalent map path is `/atlas/paleo`.

The local editions are `museum-atlas/dist/` and `museum-atlas/.local/atlas-precise/`. Their public locality vocabulary and marker precision differ. Check `site/app.js` for `sharedCamera`, `openAtlas` and `shareViewUrl`. These tests used loopback. They establish local behavior only. Do not export private georeferencing inputs or assume a reviewed local edition is published.

## Keep the evidence with the writing

Use the permanent `ltr_…` ID as the key. Keep public copy separate from working evidence. For each proposed entry record the following.

- **Reader copy** — short heading, summary, optional verified excerpt and story step.
- **Evidence** — scan or image ID, page, passage, source URL, whether the source is a letter, catalogue or study, and the record revision checked.
- **Connections** — story key and order, link label and target, specimen confidence and rationale, or place role, geographic precision and Atlas edition checked.
- **Review** — unresolved questions, alternative identifications and what must be checked after a new transcription arrives.

For larger batches, consider maintaining these entries as a separate editorial dataset used by the viewer. Keep original text and formal relationship decisions intact. The current publication workflow sends a fixed set of seven layout files. A separate runtime file would require explicit packaging support. Anything embedded in shipped JavaScript is public, including search terms and comments.

**Review inherited content before carrying it forward.** On node 87237, the only staged page ends mid-sentence. The mockup cited a study for the fragment “parts of skeletons.” Verify it or attribute the secondary source separately. On 87243, pp. 4–5 appear to read “the same bed” where the guide says “beds.” The quarry ownership story currently links a 1912 claim and a 1913 letter, although the text promises a 1915 appeal and telegram. Find and verify those items or narrow the promise. The earlier reader handoff records the details.

A useful final check is to open every story as a visitor. Can the reader find the fact on the page, see why the next document matters, and tell whether a link opens a particular fossil, a group of records or simply the part of the world where the story took place?
