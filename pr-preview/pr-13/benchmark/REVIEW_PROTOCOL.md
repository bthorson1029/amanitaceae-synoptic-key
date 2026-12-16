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

## Feasibility tranche `feasibility_v1` (Phase 2, v0.4 item 3)

The first 50 collections are frozen in `vouchers/feasibility_v1.json` (summary in
`vouchers/FEASIBILITY_V1.md`): 30 in-key collections covering all 17 key taxa that have
any barcoded candidate, 10 out-of-key lookalikes, 6 provisional (undescribed) taxa and
4 discordant collections whose barcode name disagrees with the community ID. 31 are dev
and 19 held-out, taken unchanged from `split.json`. The other 136 candidate collections
are reserved for later tranches: do not score them or look at them against the key yet.
This is a feasibility target, not a sample size that guarantees any precision.

1. **Confirm references (curator, not a scorer).** For each row of
   `vouchers/dna_confirmation_v1.csv`, check the sequence (GenBank accession or the
   iNaturalist DNA field) and record `decision` (confirm / downgrade / replace / reject /
   defer), the finest defensible rank and section, method, best-match identity, your
   initials and the date. Downgrade to `complex` when the sequence does not separate the
   species; such collections still count for section placement but never for species
   scoring. Blank rows stay **provisional** and the report keeps them apart.
2. **Build packets.** Keep a random key outside the repository and run
   `python3 benchmark/vouchers/scripts/make_packets.py --key-file <key> --scorers AB,CD`.
   Output goes to `benchmark/vouchers/private/` (git-ignored). Each scorer gets
   `packets.html` (photos, photographer credit, country, month; no names, descriptions,
   identifications or numbers) and a `worksheet.csv` keyed by packet id, in an order
   unique to that scorer. Packet ids are an HMAC of the collection under your key, so the
   public files cannot be used to look them up.
3. **Check every photo before sending.** Many voucher photos show a collection slip or
   label. Work through `curator/blinding_check.csv` and crop or drop any photo that shows a
   name, determination or number, then rebuild the packet without it.
4. **Score blind** as above. Send scorers only their own `scorer_<initials>/` folder.
5. **Ingest, run and report:**

   ```
   python3 benchmark/ingest_reviews.py benchmark/vouchers/voucher_refs.csv reviews/*.csv \
       --packet-map benchmark/vouchers/private/feasibility_v1/curator/packet_map.csv \
       --confirmations benchmark/vouchers/dna_confirmation_v1.csv \
       --dataset vouchers_v1 --out benchmark/cases/vouchers_v1.json
   python3 benchmark/run_benchmark.py benchmark/cases/vouchers_v1.json --split dev
   python3 benchmark/report_vouchers.py benchmark/results/vouchers_v1_<date>_dev.json \
       --cases benchmark/cases/vouchers_v1.json
   ```

   The report gives Wilson 95% intervals, ties, top-1 and top-3 placement, false
   exclusions, zero-support retention, shortlist length and answers needed, by input
   mode, section and specimen condition, with n < 5 marked sparse. It writes a
   `_failure_reviews.csv` beside itself: a person gives every failure a class (data gap,
   observation ambiguity, ranking issue, unresolved cause) and a note, then reruns the
   report with `--failure-reviews`. Commit the case file, results JSON, review CSV and
   report together so a second contributor can rebuild the same report.

**Limits of blinding.** This repository is public, so `voucher_candidates.csv`,
`voucher_refs.csv` and the confirmation sheet can be read by anyone. Blinding relies on
scorers agreeing not to open them, not to search for the photos and not to visit the
observation pages. Record any breach in `notes` and drop that scorer's row for the case.
