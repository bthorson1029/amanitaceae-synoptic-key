# Benchmark

Repeatable scoring of the key's engine against test cases (plan item 3).

| File | What it is |
|---|---|
| `run_benchmark.py` | Drives the built `web/amanita_key.html` headlessly, runs every case under four inputs (field, full, field with base masked, field with annulus masked), scores them and writes `results/`. |
| `make_self_consistency.py` | Generates `cases/self_consistency_v0.json`: each key taxon described by its own coded description, plus a leave-one-out copy that simulates a taxon absent from the key. **Circular — an engine check, not accuracy.** |
| `reviewer_template.csv` | Blank sheet for blind trait scoring of vouchers. |
| `ingest_reviews.py` | Turns filled sheets plus the curator's reference file into a case file, and fixes the dev / held-out split in `split.json`. |
| `REVIEW_PROTOCOL.md` | How vouchers are chosen and scored blind. |
| `report_vouchers.py` | Validation report for blind-scored vouchers: Wilson 95% intervals, confirmed vs provisional references, held-out withheld by default, failure review notes. |
| `stats.py` | Wilson interval and quartiles used by the report. |
| `vouchers/feasibility_v1.json` | Frozen first tranche of 50 collections (`vouchers/FEASIBILITY_V1.md` explains the choice and its biases). |
| `vouchers/dna_confirmation_v1.csv` | Curator sheet for confirming each reference against its sequence. Blank = provisional. |
| `vouchers/scripts/make_packets.py` | Blind photo packets and per-scorer worksheets, written to the git-ignored `vouchers/private/`. |
| `results/BASELINE.md` | The current baseline report. |
| `results/frozen/dataset-0.2.1/` | The baseline as it stood at dataset 0.2.1 (commit `90ebcb5`), saved before phase-2 matrix review. Never regenerated; compare later runs case by case against it. |
| `trace_single_candidate.js` | Re-runs the three leave-one-out cases that left one candidate on 0.2.1 and records why (`tests/fixtures/regressions/single_candidate.json`, `docs/single-candidate-regressions.md`). |

```
pip install playwright        # Python package only; set PW_CHROMIUM to a Chrome/Chromium binary if Playwright has none
python3 benchmark/make_self_consistency.py
python3 benchmark/run_benchmark.py --baseline
```

## Case format

```json
{"dataset_version": "vouchers_v1",
 "cases": [{
   "case_id": "v1", "collection_group": "g1", "source": "https://…", "condition": "mature",
   "reference": {"taxon_id": "amanita_phalloides", "name": "Amanita phalloides",
                 "section": "Phalloideae", "finest_rank": "species", "in_key": true},
   "observations": {"volva_form": ["saccate membranous"], "pileus_diameter": {"min": 50, "max": 90}},
   "observation_status": {"bulb_form": "not_observable"}}]}
```

A character absent from `observations` is genuinely missing. Masking in the
`*_masked` inputs is simulated by the harness and is reported separately; it
only ever removes characters the case actually observed. Optional fields:
`split` (`dev`/`heldout`), `simulated_out_of_scope` with `withhold_taxa`
(removes taxa from the candidate pool for that case).

Scoring rules are written out at the top of every report.

### Single-candidate results

Up to dataset 0.2.1 the report had one column, "Definitive ID", that counted any
out-of-scope case leaving exactly one candidate. A lone survivor is often a stub
kept only by missing data, so the report now has three separate figures, for
out-of-scope and in-key cases alike: **single** (one candidate remains),
**zero-support single** (it has no documented match; the app leads with
"Insufficient evidence for a species identification") and **looks definitive**
(one candidate with documented matches, shown without that lead). The last comes
from the app's own `ENGINE.resultSummary`, so it measures what the interface says.

## Voucher candidates (`vouchers/`)

`vouchers/voucher_candidates.csv` lists 199 iNaturalist observations (186
collections) that carry the "DNA Barcode ITS" field: 87 matched to key taxa
(17 of the 30 have any), 71 lookalikes outside the key, 32 provisional names and
9 whose barcode-inferred name disagrees with the community name. They are
**candidates only**. The reference identifications are iNat community IDs, not
independent expert review, and the DNA field being filled in does not prove the
sequence matches the name. See `vouchers/SUMMARY.md` for counts, queries and limits.

```
python3 benchmark/vouchers/scripts/make_review_sheets.py   # -> voucher_refs.csv (curator) + reviewer_worksheet.csv (blind)
# reviewers fill copies of reviewer_worksheet.csv, then:
python3 benchmark/ingest_reviews.py benchmark/vouchers/voucher_refs.csv reviews/*.csv \
    --dataset vouchers_v1 --out benchmark/cases/vouchers_v1.json
python3 benchmark/run_benchmark.py benchmark/cases/vouchers_v1.json --split dev
```

The 50-collection feasibility tranche, DNA confirmation sheet, blind packets and the
validation report are described step by step at the end of `REVIEW_PROTOCOL.md`.
Tests: `python3 tests/test_vouchers.py` (synthetic data only).

`split.json` already reserves the held-out set (71 of 199 cases, by collection
group) so it is fixed before any tuning. The fetch scripts in `vouchers/scripts/`
re-query the iNaturalist and NCBI APIs (≤1 request/s) and cache raw responses
in `vouchers/scripts/cache/`, which is not committed.
