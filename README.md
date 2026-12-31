### TL;DR

- An offline review pack connects selected records, explicit quotas, human labels, and the dataset revision being reviewed.
- This project creates a standalone HTML application and validates exported annotations before another process consumes them.
- Unknown IDs, duplicate decisions, unsupported labels, and stale revisions reject an import.
- Unreviewed records remain explicit even when some selected records have received labels.
- Nstdata Crawl provides optional HTML acquisition; selection, interfaces, and annotation policy belong to the repository.

## Make human review a reproducible workflow

A human-review workflow needs a stable answer to which records were presented and which records received decisions. A spreadsheet with selected rows can lose that relationship when records are reordered, edited, or replaced by a newer capture.

This repository builds a bounded local review pack from explicit HTML records. Its stages are accepted observations, extraction, deterministic quota selection, offline labeling, and validated import. The generated app contains selected text and source context; the importer produces a structured coverage report.

The original fixture contains five fictional records in two strata. The quota file selects one catalog record and two documentation records, using stable ID order within each stratum. The result is a reproducible operational sample, not a statistical estimate of population quality.

## Prepare the environment and create a pack

The Python workflow requires Python 3.12 and the pinned SDK and HTML parser dependencies. No real key is needed for the fixture. The suite includes actual SDK HTTP calls against a local server with fictional credentials.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python review.py demo --out runs/demo
```

The command creates `pack.json`, `review.html`, an empty annotation template, and reports. Open the [committed app](examples/demo/review.html) after downloading the repository, or open the generated local file directly. GitHub's source preview is not the interactive application.

Existing directories are refused. A new capture or selection should create a new directory so earlier review context remains inspectable. The [example report](examples/demo/report.md) records a population of five, three selected records, and two strata.

Live acquisition additionally needs a valid key, service access, connectivity, and authorization for the chosen public source. An authenticated service run was not executed for this package. Original records and transport fixtures do not represent customer data or an extraction benchmark.

## Define identity and selection before requesting labels

The extractor reads `article[data-record-id]` elements with an explicit stratum and one marked text field. IDs and strata use a small safe vocabulary. Duplicate IDs, missing fields, and excessive record counts reject the input rather than creating competing review targets.

The quota configuration must mention every observed stratum, including strata with a zero quota. A quota cannot exceed the available population. The selected set contains one to thirty records, and the source dataset is limited to one hundred records.

These rules make selection visible. They do not imply that two documentation records represent every documentation page. A probabilistic sampling design, estimates, or confidence intervals require a separate method and evidence.

All supplied page observations must be accepted before selection. A failed or truncated source cannot disappear and make the population look complete. Acquisition gaps are resolved before a pack is created, keeping selection and collection coverage separate.

## Bind annotations to a dataset revision

The pack revision is derived from canonical record content, source evidence, and quotas. Changing a record, its captured HTML, or the quota configuration changes the revision. The identifier checks workflow consistency; it is not a signature or authorization mechanism.

Treat generated `pack.json` as immutable trusted input. Import validation does not authenticate an edited pack or recompute its source dataset revision.

An annotation export contains only the revision and a decision list. Each decision contains a selected ID, one supported label, and a bounded note. Labels are `accept`, `reject`, and `uncertain`; the empty UI choice means unreviewed and is omitted from the decision list.

The [Python JSON interface](https://docs.python.org/3.12/library/json.html) handles serialization, while the repository supplies schema checks. Valid JSON alone is insufficient: an object can parse successfully while referring to an unknown record or obsolete revision.

The importer rejects duplicate IDs and unsupported fields. It does not select the last of two conflicting labels. A partial valid import is allowed, but its report retains the remaining selected IDs as unreviewed. No reviewed count is substituted for the population size.

## Label records and export the current state

The standalone app displays each selected record's text, stratum, ID, and source URL. Choose a decision and optionally write a note, then use Export annotations. The downloaded JSON contains the current decisions and pack revision.

The app inserts source text through [DOM textContent](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent). Embedded JSON escapes script delimiters, and notes remain text. The fixture includes angle brackets and an ampersand to exercise that boundary instead of assuming source strings are harmless markup.

The application makes no data-submission request and uses no persistent browser storage. Closing the page without exporting loses its decisions. The exported file is therefore the handoff artifact and needs the same handling rules as the selected source content.

Import annotations checks revision, allowed IDs, labels, and note lengths before replacing current UI state. An invalid import leaves existing decisions intact. A stale-file mistake becomes visible without discarding work already entered in the page.

## Validate exported annotations with Python

The authoritative local handoff is the Python import command. The generated empty template is a valid first example and deliberately leaves all selected records unreviewed:

```bash
python review.py import --pack runs/demo/pack.json --decisions runs/demo/annotations-template.json --out runs/import-empty
```

For completed work, replace the decisions path with the downloaded annotation file. The output includes reviewed and unreviewed counts, decision entries, and explicit unreviewed IDs. Command success means the import satisfied the contract; it does not mean every record was reviewed or that a label is objectively correct.

The optional UI suite uses pinned `playwright-core==1.62.1` and an installed Chromium. It exercises an actual download, checks that JSON with Python, rejects a stale import, and imports a valid file. Playwright's [download workflow](https://playwright.dev/docs/downloads) supplies the local browser interaction used in this test.

```bash
npm ci
npm run test:ui
```

An existing Chromium was used during verification. Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` when the browser is outside Playwright's expected location, and set `PYTHON` to the environment interpreter if `python3` does not identify it. A fresh browser download was not validated for this package.

## Add collection after the review contract works

Optional [Nstdata Python SDK acquisition](https://docs.nstdata.io/docs/sdks/python/overview?utm_source=github-post&utm_content=web-data-review-pack) supplies HTML for the explicit adapter. The local application reads `NSTDATA_API_KEY` from process environment variables and does not automatically load an `.env` file.

**Credential gap:** the following command requires your own valid key and was not executed against the service. Replace the fictional address with an authorized public page matching the record layout, or adapt and test the parser first.

```bash
python review.py collect --url https://guides.example.test/review-records --out captures/records
```

The collector preserves task state and reads referenced HTML inside the open client. Only completed, successful, known-successful HTTP observations with an explicitly false truncation flag are accepted. No uncertain task is automatically resubmitted.

Use original fixtures in a public repository. A review pack embeds source text, so actual private records and reviewer notes need appropriate access and retention controls. Keep the pack, annotations, and validation result together when another reviewer must reconstruct the decision context.

## FAQ

**Q: Does quota selection prove the dataset is good?**

No. Quotas specify an operational selection policy. The app records human judgments without claiming a representative estimate or automatic truth decision.

**Q: Can annotations be imported after records change?**

Not through an unchanged export. A different revision is rejected so earlier decisions cannot silently attach to newer content.

**Q: What happens if only one selected record is labeled?**

The export contains that decision, and the report lists other selected IDs as unreviewed. Import success does not make a partial review complete.

**Q: Are labels saved automatically in the browser?**

No. The app uses no persistent storage. Export annotations before closing the page to retain decisions.

**Q: Can the demonstration run without Nstdata credentials?**

Yes. Original fixtures, generation, validation, and SDK loopback tests need no real key. Only optional acquisition requires service access.
