# Voucher benchmark — review protocol

The benchmark measures the key against real collections. Its value depends on
the reviewers scoring what they can see, not what they know the answer to be.
Nothing in this folder is an accuracy figure until cases scored this way exist.

## Roles

- **Curator** assembles candidate vouchers and keeps `voucher_refs.csv`
  (reference identification, DNA evidence, finest defensible rank). Reviewers
  never see this file.
- **Reviewers** (at least one per case, two where possible) score observable
  traits from the evidence link into a copy of `reviewer_template.csv`.

## Selecting vouchers

- DNA-supported: an ITS (or other locus) sequence tied to the collection, with
  an accession or a lab record. Record the evidence in `dna_evidence`.
- Cover several sections, known lookalikes, immature and weathered collections,
  and taxa **absent from the key** (`in_key = false`).
- Record the **finest defensible rank**. If the sequence only resolves a complex
  or section, the reference is that rank, not a species.
- Duplicate observations of one collection (the same specimen posted to two
  sites, or two photo sets of one collection) share one `collection_group`.

## Blind scoring

1. The curator sends reviewers a list of `case_id`, `collection_group` and
   `evidence_url` only. If a page shows the name, the curator supplies photos
   with the name cropped or a screenshot of the description with the name hidden.
2. Reviewers fill one row per case using only the controlled states in the
   template's second row. Leave a cell **blank** if you did not score it; write
   **`?`** if it cannot be observed on this collection (for example the base was
   not collected). Use `a | b` when unsure between states. Measurements are in mm.
3. Record `condition` (fresh, immature, mature, weathered, damaged, base not
   collected) and anything unusual in `notes`.
4. Reviewers do not compare notes before submitting.

## Held-out split — before any tuning

`ingest_reviews.py` assigns each `collection_group` to `dev` (70%) or
`heldout` (30%) by a hash of its name and records it in `benchmark/split.json`
the first time the group is seen. Assignments never move. Weighting or ranking
changes may only be developed against `dev`:

```
python3 benchmark/run_benchmark.py benchmark/cases/vouchers_v1.json --split dev
```

Run `--split heldout` only to compare a finished candidate change with the
baseline, and record every such run in the comparison report.

## From sheets to a run

```
python3 benchmark/ingest_reviews.py voucher_refs.csv reviews/*.csv \
    --dataset vouchers_v1 --out benchmark/cases/vouchers_v1.json
python3 benchmark/run_benchmark.py benchmark/cases/vouchers_v1.json --baseline
```

Reviewer disagreement is pooled (any state a reviewer chose is selected) and
kept per character in `review_disagreement` for inspection.

## After a run

Every failure in the report carries a provisional class (source data,
observation ambiguity, coverage, ranking logic). A person confirms or corrects
each class before a result is quoted. Quote results only for the evaluated
sample, broken down by section and condition, with thin groups (n < 5) flagged.
