#!/usr/bin/env python3
"""Turn filled reviewer sheets into a benchmark case file, and keep the held-out split.

    python3 benchmark/ingest_reviews.py voucher_refs.csv reviews/*.csv \
        --dataset vouchers_v1 --out benchmark/cases/vouchers_v1.json

* ``voucher_refs.csv`` is kept by the benchmark curator, NOT shown to reviewers.
  Columns: case_id, collection_group, evidence_url, region, reference_name,
  reference_taxon_id (key id or blank), reference_section (blank if unknown),
  finest_rank (species|section|genus), in_key (true|false), dna_evidence.
* Each reviewer CSV follows ``reviewer_template.csv``: one row per case, one
  column per field-tier character. Cell grammar:
      blank       -> genuinely missing (reviewer did not score it)
      ?           -> not observable on this collection (e.g. base not collected)
      a | b       -> several states (reviewer unsure between them)
      12-18       -> numeric range in mm; a single number is a point
  Booleans are ``true`` / ``false``.
* Several reviewers on one case: states are pooled (union) and every reviewer is
  recorded; disagreement is kept in ``review_disagreement`` for inspection.

The held-out split is decided by a hash of ``collection_group`` (so duplicate
observations of one collection always land together) and written once to
``benchmark/split.json``. Groups already in that file keep their assignment;
tuning may only look at ``dev`` cases. Re-running never moves a group.

Blind packets (``vouchers/scripts/make_packets.py``) put a packet id in ``case_id``.
Pass the curator's ``--packet-map`` to translate it back to the collection's primary
case id; the scorer never sees that mapping.

``--confirmations`` reads the curator's DNA confirmation sheet
(``vouchers/dna_confirmation_v1.csv``). A row with ``decision`` confirm / downgrade /
replace sets ``reference.confirmed = true`` and, where given, the confirmed name, rank
and section; ``reject`` drops the case; blank or ``defer`` leaves the reference
provisional (``confirmed = false``), which reports keep apart from confirmed results.
"""
import argparse
import csv
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPLIT = os.path.join(ROOT, "benchmark", "split.json")
HELDOUT_SHARE = 0.30
META_COLS = {"case_id", "collection_group", "evidence_url", "condition", "reviewer", "notes"}


def chars():
    c = json.load(open(os.path.join(ROOT, "data", "characters.json"), encoding="utf-8"))["characters"]
    return {x["id"]: x for x in c}


def parse_cell(ch, raw):
    raw = (raw or "").strip()
    if not raw:
        return None, "missing"
    if raw == "?":
        return None, "not_observable"
    if ch["type"] == "num":
        a, _, b = raw.partition("-")
        lo = float(a)
        return {"min": lo, "max": float(b) if b else lo}, "observed"
    vals = [v.strip() for v in raw.split("|") if v.strip()]
    if ch["type"] == "bool":
        vals = [v.lower() for v in vals]
        bad = [v for v in vals if v not in ("true", "false")]
    else:
        bad = [v for v in vals if v not in ch["states"]]
    if bad:
        raise ValueError(f"{ch['id']}: unknown state(s) {bad}; allowed {ch.get('states') or ['true','false']}")
    return vals, "observed"


def split_for(group, existing):
    if group in existing:
        return existing[group]
    h = int(hashlib.sha256(group.encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF
    return "heldout" if h < HELDOUT_SHARE else "dev"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("refs")
    ap.add_argument("reviews", nargs="+")
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--packet-map", help="curator packet_map.csv: packet_id -> primary_case_id")
    ap.add_argument("--confirmations", help="DNA confirmation sheet (dna_confirmation_v1.csv)")
    a = ap.parse_args()
    C = chars()
    refs = {r["case_id"]: r for r in csv.DictReader(open(a.refs, encoding="utf-8"))}
    pmap = None
    if a.packet_map:
        pmap = {r["packet_id"]: r["primary_case_id"] for r in csv.DictReader(open(a.packet_map, encoding="utf-8"))}
    conf = {}
    if a.confirmations:
        for r in csv.DictReader(open(a.confirmations, encoding="utf-8")):
            if r["case_id"].startswith("#"):
                continue
            d = (r.get("decision") or "").strip().lower()
            if d and d not in ("confirm", "downgrade", "replace", "reject", "defer"):
                sys.exit(f"{a.confirmations}: case {r['case_id']}: unknown decision {d!r}")
            conf[r["case_id"]] = dict(r, decision=d)
    split = json.load(open(SPLIT, encoding="utf-8")) if os.path.exists(SPLIT) else {}

    cases = {}
    for path in a.reviews:
        for row in csv.DictReader(open(path, encoding="utf-8")):
            if row["case_id"].startswith("#"):
                continue  # header-note row
            cid = row["case_id"].strip()
            if pmap is not None:
                if cid not in pmap:
                    sys.exit(f"{path}: packet {cid} is not in the packet map")
                cid = pmap[cid]
            if cid not in refs:
                sys.exit(f"{path}: case {cid} has no reference row")
            c = cases.setdefault(cid, {"obs": {}, "status": {}, "reviewers": [], "per": {}, "cond": set()})
            c["reviewers"].append(row.get("reviewer", ""))
            if row.get("condition"):
                c["cond"].add(row["condition"].strip())
            for k, raw in row.items():
                if k in META_COLS or k not in C:
                    continue
                val, st = parse_cell(C[k], raw)
                c["per"].setdefault(k, []).append(raw.strip())
                if st == "observed":
                    if isinstance(val, dict):
                        cur = c["obs"].get(k)
                        c["obs"][k] = val if not cur else {"min": min(cur["min"], val["min"]),
                                                           "max": max(cur["max"], val["max"])}
                    else:
                        c["obs"][k] = sorted(set(c["obs"].get(k, [])) | set(val))
                    c["status"][k] = "observed"
                elif k not in c["status"] or c["status"][k] == "missing":
                    c["status"][k] = st

    out, rejected = [], []
    for cid, c in sorted(cases.items()):
        ref = dict(refs[cid])
        cf = conf.get(cid, {})
        confirmed = cf.get("decision") in ("confirm", "downgrade", "replace")
        if cf.get("decision") == "reject":
            rejected.append(cid)
            continue
        if confirmed:
            if cf.get("confirmed_reference"):
                ref["reference_name"] = cf["confirmed_reference"]
            if cf.get("confirmed_finest_rank"):
                ref["finest_rank"] = cf["confirmed_finest_rank"]
            if cf.get("confirmed_section"):
                ref["reference_section"] = cf["confirmed_section"]
        group = ref["collection_group"] or cid
        split[group] = split_for(group, split)
        out.append({
            "case_id": cid, "collection_group": group, "split": split[group],
            "source": ref["evidence_url"], "region": ref.get("region", ""),
            "dna_evidence": ref.get("dna_evidence", ""),
            "condition": " / ".join(sorted(c["cond"])) or None,
            "reference": {"taxon_id": ref.get("reference_taxon_id") or None,
                          "name": ref["reference_name"],
                          "section": ref.get("reference_section") or None,
                          "finest_rank": ref.get("finest_rank") or "species",
                          "in_key": ref.get("in_key", "").lower() == "true",
                          "confirmed": confirmed,
                          "confirmation": ({k: cf.get(k, "") for k in ("decision", "method", "best_match_identity_pct",
                                                                       "confirmed_by", "confirmed_on")}
                                           if cf else None)},
            "observations": c["obs"],
            "observation_status": {k: v for k, v in c["status"].items() if v != "missing"},
            "reviewers": c["reviewers"],
            "review_disagreement": {k: v for k, v in c["per"].items() if len(set(v)) > 1},
        })
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"dataset_version": a.dataset, "kind": "blind-reviewed-vouchers", "cases": out},
                  f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(SPLIT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(dict(sorted(split.items())), f, indent=1)
        f.write("\n")
    n_held = sum(1 for x in out if x["split"] == "heldout")
    n_conf = sum(1 for x in out if x["reference"]["confirmed"])
    print(f"Wrote {a.out}: {len(out)} cases ({n_held} held out, {n_conf} with a confirmed reference"
          + (f", {len(rejected)} rejected" if rejected else "") + "); split recorded in benchmark/split.json")


if __name__ == "__main__":
    main()
