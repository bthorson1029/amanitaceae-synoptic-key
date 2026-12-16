#!/usr/bin/env python3
"""Split the voucher candidates into the curator's reference file and a blind reviewer sheet.

    python3 benchmark/vouchers/scripts/make_review_sheets.py

Reads  benchmark/vouchers/voucher_candidates.csv
Writes benchmark/vouchers/voucher_refs.csv         curator only: reference IDs, for ingest_reviews.py
       benchmark/vouchers/reviewer_worksheet.csv   for reviewers: case id, collection group and
                                                   evidence link only, trait columns left blank

The reference identification, rank, section and DNA evidence never go into the reviewer
sheet. iNaturalist pages show the community name, so reviewers must work from the
cropped photo packets described in benchmark/REVIEW_PROTOCOL.md, not the live page.
Every reference is PROVISIONAL until a curator confirms it against the sequence.
"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
VDIR = os.path.dirname(HERE)
BENCH = os.path.dirname(VDIR)
ROOT = os.path.dirname(BENCH)

KEY_SECTIONS = {s["id"] for s in json.load(open(os.path.join(ROOT, "data", "sections.json"), encoding="utf-8"))["sections"]
                if s.get("status") == "prior"}

rows = list(csv.DictReader(open(os.path.join(VDIR, "voucher_candidates.csv"), encoding="utf-8")))

refs = []
for r in rows:
    in_key = r["in_key"].lower() == "true"
    sec = r["key_section"] if in_key else (r.get("inat_section") if r.get("inat_section") in KEY_SECTIONS else "")
    rank = (r["proposed_finest_rank"] or "").replace("(needs review)", "").strip()
    dna = f"GenBank {r['genbank_accession']}" if r.get("genbank_accession") else "iNat field: DNA Barcode ITS"
    region = ", ".join(x for x in (r.get("region_state"), r.get("region_country")) if x)
    refs.append({"case_id": r["case_id"], "collection_group": r["collection_group"],
                 "evidence_url": r["evidence_url"], "region": region,
                 "reference_name": r["reference_identification"],
                 "reference_taxon_id": r["key_taxon_id"] if in_key else "",
                 "reference_section": sec, "finest_rank": rank,
                 "in_key": "true" if in_key else "false", "dna_evidence": dna,
                 "status": "provisional - awaiting curator confirmation"})

with open(os.path.join(VDIR, "voucher_refs.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, list(refs[0]), lineterminator="\n"); w.writeheader(); w.writerows(refs)

tpl = list(csv.reader(open(os.path.join(BENCH, "reviewer_template.csv"), encoding="utf-8")))
header, allowed = tpl[0], tpl[1]
with open(os.path.join(VDIR, "reviewer_worksheet.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(header); w.writerow(allowed)
    # group order, so duplicate observations of one collection sit together
    for r in sorted(refs, key=lambda x: (x["collection_group"], x["case_id"])):
        row = dict.fromkeys(header, "")
        row.update(case_id=r["case_id"], collection_group=r["collection_group"], evidence_url=r["evidence_url"])
        w.writerow([row[h] for h in header])

print(f"{len(refs)} cases -> voucher_refs.csv (curator) and reviewer_worksheet.csv (blind)")
