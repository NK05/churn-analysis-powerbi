# Rebuilding the analysis

The default run reads the included IBM CSV. It downloads nothing, trains on CPU and writes only to this checkout. Use Python 3.12 from the repository root. The scripts resolve paths relative to their own files.

```bash
python -m venv .venv
```

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1`. On macOS or Linux use `source .venv/bin/activate`.

```bash
python -m pip install -r requirements.txt
python analysis.py
python workload.py
python build_report.py
python verify.py
```

The analysis creates [customer scores](../results/customers.csv), [validation details](../results/metrics.json), segment summaries and a [calibration table](../results/calibration.csv). The workload script compares contact limits and simple rules. The report builder overwrites generated report files. Save any manual changes separately before rebuilding. The checks compare the source and scored rows, flags, confusion counts, segment totals, embedded data and visual references. Run with Python assertions enabled.

## Reading the results

Each account gets a score from one of five models trained without that account. Within each training split I used validation data to choose a model and cutoff targeting 80% recall. That objective differs from optimising the first 500 places. Pooling scores assumes they are comparable across folds. Taking 100 per fold instead finds 395 departures versus 391 overall.

The simple rules take shorter tenure first. Ties use ascending customer ID, as do equal scores in the model ranking. Random tie breaks would average 314.6 departures for monthly contracts and 379.9 for monthly fibre. The fibre rule was chosen after inspecting the model list. This sample lacks dates for a forward test and has no campaign outcomes.

The report uses the scored CSV in its original global order. Filters narrow each list without replacing excluded customers. Refresh after opening the project. Core Python packages are pinned, but indirect dependencies and hardware can affect numerical results. The original notebook used a different split. Its scores varied slightly on rerun even though the flags matched.

The workflow checks calculations and report structure. Inspect the Desktop canvas separately before publishing.

## Checks in Power BI Desktop

After refreshing, check each selection independently and clear it before exporting.

| Page | Selection | Expected result |
|---|---|---|
| 500 calls | Internet = DSL | 9 accounts, 7 left, 2 stayed |
| First 500 | Support = Yes, all internet services | 8 accounts, 50% left, average charge 100.44 |
| Broader review | Contract = One year | 122 flagged, 29 caught, 137 missed, 17.5% recall |
| Customer groups | Select the lowest monthly charge bar | 1,735 accounts, 189 left |

The benchmark bars compare full lists of 500 and stay fixed. After changing the data or model, recheck the benchmark text, README and sample counts and export the PDF and overview again.


## What changes when I switch lists?

The comparison in results/overlap.csv uses customer IDs to count the intersection and both differences. The shared group accounts for 240 departures in each list. The 12 additional departures are the difference between 151 and 139 in the two groups of 213. There are no observed intervention outcomes.

The Benchmark table is built from results/workload.csv. It stays separate from the account filters to keep the comparison at exactly 500 per strategy. Regenerate the report after rescoring. Desktop refresh loads the embedded snapshot.

The rebuild writes generated CSVs with LF line endings. Verification normalises CRLF before comparing the embedded and saved customer data, preserving differences in values and record order.
