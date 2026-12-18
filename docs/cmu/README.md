# CMU Libraries Correspondence Archive

This guide explains how the Museum Correspondence project reads material from the Carnegie
Museum of Natural History's Diplodocus and Earl Douglass collections and the Carnegie Library
of Pittsburgh's Andrew Carnegie Correspondence Collection with Gemini. The same
batch handles letters, telegrams, field notes, reports, forms, maps, photographs, and printed
material. An item can contain more than one kind of page. The program reads the whole set
together and keeps the transcription associated with each individual scan.

## Run or inspect a batch

The CMU batch uses the existing archive inventory, `local/cmu-diplodocus-douglass/manifest.json`,
the journal in `local/full-collection`, and `local/config.json`. See the
[main README](../../README.md#install-on-windows) for Python setup. A transcription run uses the
Gemini key in the local `.env` file.

```powershell
.\scripts\Transcribe-CmuBatch.ps1 -PlanOnly -Limit 20
```

The plan lists up to 20 pending items without contacting Gemini. The default queue sorts across
Diplodocus and Earl Douglass by catalogue date, oldest first. A month-only or year-only entry sorts at the end of
its stated period. Undated items come last, and the CMU catalogue number breaks ties. Each run
consults the journal and skips items with a current complete result. The active local
configuration uses the model's full 65,536-token output cap, high thinking, and 450
attempts per Pacific quota day, including retries. A response ending in `MAX_TOKENS`
stays pending with its partial text.

```powershell
.\scripts\Transcribe-CmuBatch.ps1 -Limit 20
```

Add `-ArchiveItem 86663` to either command to limit the queue to that catalogue number. For a
deliberate reread of an already completed record, see [rerun options](../rerunning.md). CMU's
catalogue number appears in the public `/node/86663` URL, the batch plan, and the reader's search
index. The digital object identifier from the CMU manifest is used for page grouping and to derive
the project's `ltr_…` record ID. The `img_…` IDs identify individual scans in the request and the
returned transcription. [Identifier and revision details](../schema.md#identity-and-inventory)

Use `-Collection carnegie -PlanOnly` to inspect Andrew Carnegie after the
[intake and inventory handoff](andrew-carnegie.md). The collection adds source context about
Carnegie's correspondents, philanthropic work and institutional names to the selected reading guide.

## How the prompt is built

The normal path takes six local steps and sends one request per item. Attempts can be retried
through the same execution layer.

| Step | What the code does |
| --- | --- |
| 1. Select the item and guide | [Transcribe-CmuBatch.ps1](../../scripts/Transcribe-CmuBatch.ps1) starts [run_cmu_batch.py](../../scripts/run_cmu_batch.py). The runner joins the pending records to the CMU manifest and picks one guide by catalogue genre or, for some forms, a title phrase. |
| 2. Gather context | [cli.py](../../correspondence/cli.py) uses the inventoried page IDs and order, filename and folder hints, the saved grouping record, and the store's approved names and aliases. The CMU batch freezes the name list for the run and sets `handwriting_profile` to `null`. The shared command can take a separately approved [handwriting profile](../handwriting.md). |
| 3. Build the text | [prompt.py](../../correspondence/prompt.py) uses the shared `correspondence-1.2` policy, the item guide, an item-specific JSON skeleton from [schema.py](../../correspondence/schema.py), and the source context. |
| 4. Fit the request | [images.py](../../correspondence/images.py) checks each scan against its inventory checksum. It prepares JPEGs in memory, applies orientation when needed, and tries smaller submitted copies if the whole request exceeds its byte budget. A complete page set that still exceeds the limit is blocked before dispatch. |
| 5. Save the attempt | [execution.py](../../correspondence/execution.py) records the submitted images and request details, reserves the local quota, and writes the exact prompt and checksum into the attempt journal before sending. |
| 6. Send to Gemini | [provider.py](../../correspondence/provider.py) sends one message with the prompt first, then a label and its inline JPEG for each page. [config.py](../../correspondence/config.py) provides the defaults of `gemini-3.5-flash-lite`, high thinking, temperature `1.0`, and a 16,384-token output limit. The CMU runner uses the selected local configuration. |

### 1. Shared transcription rules

Gemini is asked to read the pages together in the source language and preserve wording,
spelling, abbreviations, punctuation, numbers, and meaningful paragraphs. This includes
printed headings, handwriting, dates, signatures, postscripts, stamps, and marginal notes.
The instructions ask it to compare repeated letterforms and reread difficult passages within
the same response. They also specify plain text and the markers `[uncertain: reading]`,
`[illegible]`, `[deleted: readable text]`, `[inserted: text]`, and `[blank]`. The shared policy
includes advice on historical bird names. The CMU guides add the archival vocabulary and
layout instructions below. [Full shared policy](../../correspondence/prompt.py)

### 2. Document reading guidance

The runner inserts the first matching guide in this order. The whole item uses that guide,
including any enclosures or different page layouts within it.

| Guide | Selection | Reading instructions |
| --- | --- | --- |
| [Photograph](../../scripts/cmu-reading-guides/photo.txt) | Photograph genre | Preserve captions, stamps, numbers, handwriting, reverses, and attached labels. Keep a page entry even when a photo has no writing. |
| [Map or drawing](../../scripts/cmu-reading-guides/map.txt) | Map or drawing genre | Group titles, scales, directions, labels, and measurements. Describe visible spatial relationships in notes. |
| [Form](../../scripts/cmu-reading-guides/form.txt) | Financial, claim, or receipt genre, or a title containing `Proof of labor` or `Bill of lading` | Keep handwritten entries, printed conditions, weights, and consignees with the correct rows. Preserve blank entries, leading zeros, and abbreviations. |
| [Report, list, or schedule](../../scripts/cmu-reading-guides/report.txt) | Report, list, or schedule genre | Preserve strata, quarry labels, taxa, measurements, and identifiers. Distinguish the period covered from the date of writing. |
| [Printed material](../../scripts/cmu-reading-guides/print.txt) | Clipping, publication, or press release genre | Read in column order and keep headlines, captions, datelines, and notes. Mark where a clipped edge interrupts the text. |
| [Letter](../../scripts/cmu-reading-guides/letter.txt) | Default | Check fossil names, quarry and specimen numbers, localities, dates, and enclosures against the scan. Keep corrections and marginal notes. Require evidence for a proposed reply. |

### 3. Contract skeleton

The prompt contains a JSON example with `schema_version: 1`, the actual image IDs in the
correct order, and empty fields for Gemini to fill. Gemini is asked to return one JSON object.

| Field | Required shape and purpose |
| --- | --- |
| `pages` | Each image ID appears once and in the supplied order, with a status (`text`, `blank`, `unrelated`, or `illegible`), text or a marker, and an annotations array. |
| `metadata` | Sender, recipient, date, place written, addresses, affiliations, language, document type, attributed author, and physical writer. Each field has the original reading, a normalized value where supported, certainty, and evidence. |
| `summary` | A short interpretation, kept separate from the transcription. |
| `entities` and `references` | People, organizations, places, specimens, catalogue numbers, subjects, and references to other correspondence. The prompt asks for a role or description, certainty, and evidence. |
| `notes` and `translations` | Separate notes and optional page-specific translations. The original-language reading is preserved. |

The evidence format is an image ID and a short exact quote from the transcription or an
annotation on that page. Certainty is `explicit`, `inferred`, `uncertain`, or `unknown`.
A supported name expansion goes in the normalized field and the
initials stay in the page text. The date has a precision field so a year-only or ambiguous
reading can stay that way. [Response contract](../schema.md)

### 4. Source context and scan attachments

The final text section contains `filename_and_folder_hints`, `grouping_review`,
`handwriting_profile`, and `known_correspondents`. A CMU catalogue title and date can inform
filename hints. The prompt tells Gemini to rely on the page evidence when it identifies a
person, dates an item, or resolves an apparent conflict. Approved names and aliases are
candidates Gemini can consider when reading signatures and initials.

This is the shape of the outgoing message. The JPEGs are separate message parts immediately
after their page labels.

```text
Shared correspondence-1.2 instructions

DOCUMENT READING GUIDANCE:
Text of the selected CMU guide

CONTRACT SKELETON:
JSON template with the item's ordered image IDs

SOURCE CONTEXT (not authority):
JSON with hints, grouping, profile, and approved names

PAGE image_id=img_…; original relative path=…_01.jpg
[First JPEG]
PAGE image_id=img_…; original relative path=…_02.jpg
[Second JPEG]
```

## What happens to the response

The program saves the raw response before validating it. It checks that Gemini finished,
that the returned JSON is valid, and that the page IDs, order, and field types match the
contract. A retryable structural error can trigger one correction using the original
request plus a `FORMAT CORRECTION` section that lists the errors. A quote that cannot be
found verbatim in the returned page text is flagged for review. The check establishes
consistency within the returned data. A reviewer compares the reading with the handwriting.
[Response checks](../../correspondence/execution.py) · [Evidence validation](../../correspondence/schema.py)

The journal preserves the result as a revision. Working TXT reports, CSVs, and `viewer.json`
in `local/full-exports` are rebuilt from current readings and applicable staff corrections.
Failed and partial responses remain available locally. The `attempt_start` event in
`local/full-collection/journal.jsonl` records the exact `prompt` and the request-blob path for
that attempt. The request blob records the page labels, submitted-image checksums, and
effective model settings. [Request and attempt records](../schema.md)

An isolated 503 leaves the item pending after its retries. Three such items in a row pause
the queue. Retries count toward the local daily allocation, which is shared across runs on
the same quota day. At the end of a run the console shows reported token subtotals with
attempt counts, including when errors leave some usage unknown. If rates are absent, the
cost line says the estimate is unavailable. [Usage and costs](../configuration.md#usage-and-costs)

For an unknown outcome after an interruption,
inspect the saved attempt before choosing `-RetryInterruptedItem <number>`. [Batch recovery](../drive-transcription.md#5-transcribe)

The [archive reader](https://ericlaslo.com/birds/correspondence/) displays
the saved readings and original scans after a separate [website release](../outputs.md#correspondence-explorer).
Release preparation standardizes recognized language names and codes for the filter and record
pages. It preserves language evidence, certainty and the original readings in the working store.
The repository carries the batch code, shared prompt, six guides, and reader source. Keep
working inventories, credentials, quota files, request history, and generated exports in ignored
local paths.

## Attribution

CMU Libraries provided the digitized scans. The Museum Correspondence project handles scan processing, Gemini transcription,
and the reader. The original documents and scans retain their applicable rights. Consult the
rights statement on each CMU source record.

- [CMU Libraries Diplodocus Collection](https://digitalcollections.library.cmu.edu/cmu-collection/carnegie-museum-natural-history-diplodocus-collection)
- [CMU Libraries Earl Douglass Collection](https://digitalcollections.library.cmu.edu/cmu-collection/carnegie-museum-natural-history-earl-douglass)
- [CMU Libraries Andrew Carnegie Collections](https://digitalcollections.library.cmu.edu/cmu-collection/andrew-carnegie-collections)
