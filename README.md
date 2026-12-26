# Pathway

Career and study guide for students and families. Phase 1 adds a local, static college directory to the existing app. Read [GAPS.md](GAPS.md) for coverage, fee discrepancies and source links. The app uses vanilla JavaScript, HTML and CSS. No build server, database migration or administrator key is required. The offline importer uses Python 3.10+ and its standard library.

## GitHub checkout of the bundled directory

Use a fresh checkout for each batch. From the repository root, run:

```sh
python catalogue.py --unpack
python catalogue.py data/hyderabad --dry-run
python -m unittest discover -s tests -v
```

This recovers directory-data.js and generates the reviewed seed CSVs in data/hyderabad and empty templates in data/templates. The folder name identifies this initial snapshot. Check area and state in the rows if future releases extend coverage. Unpacking preserves existing CSVs. The 50-campus release has 444 records (50 campuses, 100 programmes, 188 admission rows and 106 cost rows) and should show zero changes on replay. Only manually reviewed data should be staged.

After promoting a batch locally, build a candidate and test it with the steps in Tests below:

```sh
python catalogue.py --bundle
```

The output is staging/index.html with staging/pathway-auth-sdk.js. Keep both files together. The browser checks the SDK integrity before using it for sign-in or session recovery. The SDK is unchanged from the earlier inline version. The command leaves the homepage untouched and does not deploy anything. Use a fresh local feature branch for intentional updates. Never commit private exports, credentials, staging or unreviewed data. The packaged, multi-file development download already has its CSVs and uses directory-data.js directly, so omit --unpack and --bundle there.

For a guest check select Colleges, search MGIT and shortlist CSE. Go back, find IIIT Hyderabad and shortlist ECE. In Shortlist, tick both programmes and compare them. Guest course and programme bookmarks stay in browser storage until cleared. Only verified adults can save their guide in the cloud. College programmes are excluded from cloud saving. The normal app can contact live services. The automated browser test blocks external HTTPS requests.

## Add one campus

Use an empty working folder. The following reproducible example stages just MGIT from the reviewed files. On this checkout it should report zero changes because MGIT is present. For a new campus replace these rows with its verified records before running the import.

```sh
python -c "import shutil;shutil.copytree('data/templates','one')"
python -c "from pathlib import Path; import csv; tables=['colleges','programmes','admissions','fees']; [Path('one',t+'.csv').write_text(''.join(line for i,line in enumerate(Path('data/hyderabad',t+'.csv').read_text(encoding='utf8').splitlines(True)) if i==0 or line.startswith(('tg:MGIT,','tg:MGIT:'))),encoding='utf8') for t in tables]"
python catalogue.py one --dry-run
python catalogue.py one
python -m json.tool staging/review.json
```

Review the source, check date, row changes, blanks and any warnings. Only then run:

```sh
python catalogue.py --promote
python catalogue.py one --dry-run
```

Promotion only replaces local directory-data.js. It does not publish. Retain the reviewed CSV batch under data in your feature branch. Do not commit staging, unreviewed downloads or personal information.

## Import another state or a permitted AISHE export

1. Get the authorised survey-year export and reuse terms specified in GAPS.md. Reconcile counts against state and institution-type totals. Keep the original source and licence with the review record. National coverage must never be inferred from a sample.
2. Start a state batch. The command below uses Karnataka as a folder name. It does not create any institutions.

```sh
python -c "import shutil;shutil.copytree('data/templates','data/karnataka')"
```

3. Manually review and map the permitted export to data/karnataka/colleges.csv. Use one line per campus, UTF-8, quoted CSV and unchanged headers. Map official code to aishe and use aishe:CODE as source_id for new institutions. Use a reviewed campus suffix if the same code covers multiple sites. Reconcile aliases and existing IDs first. For example, keep tg:MGIT when attaching additional evidence to the existing campus. Populate aishe_source with the export URL. Keep city, district and state separate. area is a search group, not a district. Leave programmes.csv, admissions.csv and fees.csv header-only for directory-only imports. Do not copy unrestricted text or guess missing values.
4. Run the following commands for the batch. Apply the same process to each other state. Staging is a single local workspace, so finish one review before starting another.

```sh
python catalogue.py data/karnataka --dry-run
python catalogue.py data/karnataka
python -m json.tool staging/review.json
```

5. Resolve any discrepancies in the source CSVs, then restage. Once reviewed, promote locally and confirm idempotency.

```sh
python catalogue.py --promote
python catalogue.py data/karnataka --dry-run
python catalogue.py --bundle
```

The importer writes a static snapshot. Filtering and six-campus pagination run in the browser. Before releasing national coverage, test download size, memory and responsiveness with the actual licensed file. No claim of national performance has been tested.

## Import contract

- Every table has a stable source_id, year (YYYY or YYYY-YY), source URL and checked date (YYYY-MM-DD). Blanks preserve existing values. IDs are strings. Never recycle them. Course and admission rows refer to parent source IDs in college and programme respectively. JSON is generated, never edited manually.
- colleges.csv uses official name and state, with optional pipe-separated aliases, AISHE code with evidence, location and website. Supply type_source for institution type. Only put Hyderabad in area after reviewing locality.
- programmes.csv uses a specific degree and branch, regular duration in years, awarding or affiliating body, programme_source for academic details and source for the cycle evidence. Supply verified intake only with scope and intake_source. For a new academic cycle use a new programme ID. The review baseline in the Colleges script is 2026–27. Review the baseline with the next cycle.
- admissions.csv records one route and cycle per observation. When present, closing_rank is a positive integer tied to year, institute and branch codes, round, category and pool. Use separate IDs for each route, round, category, quota and seat pool. Do not enter zero for missing data. Use eligibility_source for an eligibility statement.
- fees.csv is optional. Use separate IDs and sources per programme, year, scope and item (tuition, hostel or mess). Amount is whole Indian rupees. Basis is year, semester, course or month. Scope and extras describe applicability and exclusions. No fee row means Not verified. Approvals and placements have no numeric input in this release.
- Dry-run writes nothing. Normal staging writes staging/candidate.js and staging/review.json. Errors include file and line numbers. Identical repeated IDs are skipped. Conflicting repeated IDs and changed cutoff identities are blocked. Possible duplicate campus names in a state, matching AISHE codes and ambiguous changes require human review. Merge true duplicates under the reviewed stable ID and update child references. For confirmed independent records only, inspect every warning before using `python catalogue.py --promote --accept-distinct`. This accepts the entire review batch and cannot override validation errors. Never use it to skip investigation. Stage again after any snapshot change. The tool adds or updates records and does not delete by omission.

## Tests

```sh
python -m unittest discover -s tests -v
python -m pip install playwright
python -m playwright install chromium
python tests/flow.py
```

Set CHROMIUM to the absolute path of an existing Chromium executable to use it instead. Set CAPTURES to a screenshot directory, and optionally ENTRY to the generated preview file. For the local candidate use ENTRY=staging/index.html on POSIX or set $env:ENTRY="staging/index.html" in PowerShell before running the test. The test covers guest mode, pagination, combined filters, alias and district matching, bookmarking, comparing, dark mode, the existing guide, guest persistence, shared link isolation, PDF downloads, clearing and layout at 360, 390, 768 and 1366 px. A local fixture checks Google redirection, email sessions and pending versus verified cloud access without contacting the providers. No real sign-in or email is used.
