#!/usr/bin/env python3
"""Choose the 50-collection feasibility tranche from the DNA-barcoded voucher candidates.

    python3 benchmark/vouchers/scripts/select_feasibility.py           # write the files below
    python3 benchmark/vouchers/scripts/select_feasibility.py --check   # verify they are up to date

Reads   benchmark/vouchers/voucher_candidates.csv, benchmark/split.json
Writes  benchmark/vouchers/feasibility_v1.json       frozen manifest: which collections, which
                                                     observation is primary, stratum, split
        benchmark/vouchers/FEASIBILITY_V1.md         what was chosen and why, gaps and biases
        benchmark/vouchers/dna_confirmation_v1.csv   curator sheet to confirm each reference ID
                                                     against its sequence (decisions left blank)

The unit is the COLLECTION (``collection_group``), not the observation: every
observation of a chosen collection goes into the same scoring packet, and the
collection keeps the dev / held-out assignment already frozen in split.json.

Selection is deterministic. Within each stratum candidates are ordered by
evidence quality (GenBank accession verified, voucher number, research grade,
barcode-inferred name agrees, at least 3 photos, no mixed-taxon warning), then
by a seeded SHA-256 of the group id, so nobody chooses cases by looking at the
key's answer for them. Nothing here looks at photos or at how the key performs.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
VDIR = os.path.dirname(HERE)
BENCH = os.path.dirname(VDIR)
ROOT = os.path.dirname(BENCH)

TRANCHE = "feasibility_v1"
SEED = "amanita-key feasibility_v1 2026-12-16"
# Collections per stratum. in_key first takes one collection of every key taxon that has
# any, then a second collection (different state where possible) until the quota is met.
QUOTAS = {"in_key": 30, "lookalike_out_of_key": 10, "provisional_out_of_key": 6, "discordant_out_of_key": 4}
SPECIES_RANKS = {"species", "variety", "subspecies"}

CANDIDATES = os.path.join(VDIR, "voucher_candidates.csv")
SPLIT = os.path.join(BENCH, "split.json")
OUT_MANIFEST = os.path.join(VDIR, f"{TRANCHE}.json")
OUT_MD = os.path.join(VDIR, "FEASIBILITY_V1.md")
OUT_CONFIRM = os.path.join(VDIR, "dna_confirmation_v1.csv")

CONFIRM_COLS = ["case_id", "collection_group", "evidence_url", "genbank_accession", "genbank_organism",
                "voucher_number", "inat_community_id", "barcode_inferred_name", "proposed_reference",
                "proposed_finest_rank", "in_key", "key_taxon_id",
                # filled by the person confirming the reference:
                "decision", "confirmed_reference", "confirmed_finest_rank", "confirmed_section",
                "method", "best_match_identity_pct", "confirmed_by", "confirmed_on", "notes"]
DECISIONS = "confirm | downgrade | replace | reject | defer"


def h(s):
    return hashlib.sha256(f"{SEED}|{s}".encode("utf-8")).hexdigest()


def quality(rows):
    """Lower sorts first. Uses the best observation in the collection."""
    def one(r):
        bi = (r.get("barcode_inferred_name") or "").strip().lower()
        ref = r["reference_identification"].strip().lower()
        return (
            0 if r["genbank_verified"] == "true" else 1,
            0 if r["voucher_number"] else 1,
            0 if r["quality_grade"] == "research" else 1,
            0 if (bi and (bi == ref or ref in bi or bi in ref)) else 1,
            0 if int(r["photo_count"] or 0) >= 3 else 1,
        )
    warn = any("WARNING" in (r["notes"] or "") for r in rows)
    return (1 if warn else 0,) + min(one(r) for r in rows)


def primary(rows):
    """Observation whose reference row represents the collection."""
    return sorted(rows, key=lambda r: (r["genbank_verified"] != "true", -int(r["photo_count"] or 0), r["case_id"]))[0]


def select(rows, split):
    groups = defaultdict(list)
    for r in rows:
        groups[r["collection_group"]].append(r)
    by_stratum = defaultdict(list)
    for g, rs in groups.items():
        classes = {r["record_class"] for r in rs}
        if len(classes) != 1:
            continue  # mixed collections are never auto-selected
        by_stratum[classes.pop()].append(g)

    def ordered(gs):
        return sorted(gs, key=lambda g: (quality(groups[g]), h(g)))

    chosen = []
    # in_key: round-robin over key taxa so every represented taxon appears before any repeats
    taxa = defaultdict(list)
    for g in ordered(by_stratum["in_key"]):
        taxa[primary(groups[g])["key_taxon_id"]].append(g)
    picked = []
    rnd = 0
    while len(picked) < QUOTAS["in_key"] and any(len(v) > rnd for v in taxa.values()):
        for t in sorted(taxa, key=h):
            if len(picked) >= QUOTAS["in_key"]:
                break
            if rnd >= len(taxa[t]):
                continue
            if rnd == 0:
                picked.append(taxa[t][0])
                continue
            seen_states = {primary(groups[x])["region_state"] for x in picked if x in taxa[t]}
            rest = [x for x in taxa[t] if x not in picked]
            fresh = [x for x in rest if primary(groups[x])["region_state"] not in seen_states]
            picked.append((fresh or rest)[0])
        rnd += 1
    chosen += [(g, "in_key") for g in picked]

    # out-of-key strata: one collection per distinct reference name, names in seeded order
    for stratum in ("lookalike_out_of_key", "provisional_out_of_key", "discordant_out_of_key"):
        names = defaultdict(list)
        for g in ordered(by_stratum[stratum]):
            names[primary(groups[g])["reference_identification"]].append(g)
        name_order = sorted(names, key=lambda n: (quality(groups[names[n][0]]), h(n)))
        chosen += [(names[n][0], stratum) for n in name_order[:QUOTAS[stratum]]]

    out = []
    for g, stratum in chosen:
        rs = sorted(groups[g], key=lambda r: r["case_id"])
        p = primary(rs)
        rank = p["reference_rank"]
        out.append({"collection_group": g, "stratum": stratum, "split": split[g],
                    "primary_case_id": p["case_id"], "case_ids": [r["case_id"] for r in rs],
                    "species_level_eligible": rank in SPECIES_RANKS})
    out.sort(key=lambda x: x["collection_group"])
    return out, groups


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def render(rows, split, check_only=False):
    sel, groups = select(rows, split)
    manifest = {
        "tranche": TRANCHE,
        "purpose": "feasibility target of 50 independently identified collections (Phase 2 plan, v0.4 item 3)",
        "unit": "collection_group; every observation of a collection is scored together as one case",
        "seed": SEED, "quotas": QUOTAS,
        "inputs": {"voucher_candidates.csv_sha256": sha(CANDIDATES), "split.json_sha256": sha(SPLIT)},
        "frozen": "Do not edit by hand. Later tranches go in new files; these 50 keep their split forever.",
        "n_collections": len(sel),
        "n_by_split": dict(sorted(Counter(x["split"] for x in sel).items())),
        "collections": sel,
    }
    files = {OUT_MANIFEST: json.dumps(manifest, ensure_ascii=False, indent=1) + "\n"}

    # DNA confirmation sheet, one row per collection (primary observation), decisions blank
    buf = io.StringIO()
    w = csv.DictWriter(buf, CONFIRM_COLS, lineterminator="\n")
    w.writeheader()
    w.writerow({"case_id": "# allowed ->", "decision": DECISIONS,
                "confirmed_finest_rank": "species | complex | section | genus",
                "method": "BLAST nt | UNITE | tree placement | lab record | other",
                "notes": "Leave every decision blank until a person has checked the sequence. "
                         "Rows left blank stay PROVISIONAL and are reported separately."})
    byid = {r["case_id"]: r for r in rows}
    for x in sel:
        p = byid[x["primary_case_id"]]
        w.writerow({"case_id": p["case_id"], "collection_group": x["collection_group"],
                    "evidence_url": p["evidence_url"], "genbank_accession": p["genbank_accession"],
                    "genbank_organism": p["genbank_organism"],
                    "voucher_number": p["voucher_number"], "inat_community_id": p["reference_identification"],
                    "barcode_inferred_name": p["barcode_inferred_name"],
                    "proposed_reference": p["reference_identification"],
                    "proposed_finest_rank": p["reference_rank"], "in_key": p["in_key"],
                    "key_taxon_id": p["key_taxon_id"]})
    files[OUT_CONFIRM] = buf.getvalue()
    files[OUT_MD] = summary_md(sel, byid, groups, manifest)
    return files


def summary_md(sel, byid, groups, manifest):
    P = lambda x: byid[x["primary_case_id"]]
    n = len(sel)
    L = ["# Feasibility tranche `feasibility_v1` — 50 DNA-barcoded collections", "",
         "Generated by `benchmark/vouchers/scripts/select_feasibility.py`. **No traits have been scored and no "
         "reference identification has been confirmed.** Every reference below is the iNaturalist community ID "
         "and stays provisional until a person fills `dna_confirmation_v1.csv`.", "",
         "**Scorers must not open this file, `feasibility_v1.json`, `voucher_refs.csv`, "
         "`voucher_candidates.csv` or `dna_confirmation_v1.csv`.** They receive packets only "
         "(see `REVIEW_PROTOCOL.md`).", "",
         "## Composition", "",
         "| Stratum | Collections | dev | held-out | Observations | Species-level eligible |",
         "|---|---:|---:|---:|---:|---:|"]
    for s in QUOTAS:
        xs = [x for x in sel if x["stratum"] == s]
        L.append(f"| {s} | {len(xs)} | {sum(x['split'] == 'dev' for x in xs)} | "
                 f"{sum(x['split'] == 'heldout' for x in xs)} | {sum(len(x['case_ids']) for x in xs)} | "
                 f"{sum(x['species_level_eligible'] for x in xs)} |")
    L.append(f"| **total** | **{n}** | {sum(x['split'] == 'dev' for x in sel)} | "
             f"{sum(x['split'] == 'heldout' for x in sel)} | {sum(len(x['case_ids']) for x in sel)} | "
             f"{sum(x['species_level_eligible'] for x in sel)} |")
    L += ["", "Splits come from the existing `benchmark/split.json` (frozen before any voucher was scored). "
          "Collections with several observations are one case; their photos go in one packet.", "",
          "## In-key taxa", "",
          "| Key taxon | Section | Collections | Splits | States |", "|---|---|---:|---|---|"]
    tax = defaultdict(list)
    for x in sel:
        if x["stratum"] == "in_key":
            tax[P(x)["key_taxon_id"]].append(x)
    for t, xs in sorted(tax.items(), key=lambda kv: (P(kv[1][0])["key_section"], kv[0])):
        L.append(f"| {t} | {P(xs[0])['key_section'] or '—'} | {len(xs)} | "
                 f"{', '.join(x['split'] for x in xs)} | {'; '.join(P(x)['region_state'] or '?' for x in xs)} |")
    L += ["", "Key taxa with no DNA-barcoded candidate at all, so no voucher can test them yet: "
          "amanita_caesarea, amanita_vaginata, amanita_pantherina, amanita_grauiana, amanita_umbrinella, "
          "amanita_hemibapha, amanita_ceciliae, amanita_pseudovolvata, amanita_sagittaria, amanita_arenaria, "
          "amanita_virosa, amanita_strobiliformis, amanita_vittadinii (13 of 30). Results cannot speak for "
          "these taxa or for sects. Amidella and Arenariae.", "",
          "## Out-of-key collections", "",
          "| Stratum | Reference (provisional) | iNat section | Rank | Split |", "|---|---|---|---|---|"]
    for x in sel:
        if x["stratum"] != "in_key":
            p = P(x)
            L.append(f"| {x['stratum']} | {p['reference_identification']} | {p['inat_section'] or '—'} | "
                     f"{p['reference_rank']} | {x['split']} |")
    sec = Counter((P(x)["key_section"] if x["stratum"] == "in_key" else P(x)["inat_section"]) or "(none)" for x in sel)
    L += ["", "## Coverage by section", "", "| Section | Collections |", "|---|---:|"]
    L += [f"| {k} | {v} |" for k, v in sorted(sec.items())]
    country = Counter(P(x)["region_country"] or "(obscured)" for x in sel)
    state = Counter(P(x)["region_state"] for x in sel if P(x)["region_country"] in ("United States", "Canada"))
    L += ["", "## Regional bias", "",
          "Countries: " + ", ".join(f"{k} {v}" for k, v in country.most_common()) + ".", "",
          "US/Canada states and provinces: " + ", ".join(f"{k} {v}" for k, v in state.most_common()) + ".", "",
          "The barcoded pool comes mostly from MycoMap / FunDiS projects, so this tranche is weighted toward "
          "eastern and midwestern North America (Indiana above all). It cannot measure performance for the key's "
          "European, Asian or Australasian concepts. Quote results as North American unless later tranches "
          "add other regions.", "",
          "## What this tranche does not yet cover", "",
          "- **Specimen condition** is unknown until scorers record it. The plan asks for mature, immature, "
          "weathered, atypical and damaged material; the report counts conditions as scored, and the next "
          "tranche should fill whichever are missing.",
          "- **Unresolved complexes**: collections with a complex or subsection reference are excluded from "
          "species-level scoring (`species_level_eligible: false`) but still count for section placement.",
          "- **Discordant collections** have a barcode-inferred name that differs from the community ID. They "
          "are deliberate hard cases and must be confirmed or downgraded before any species-level use.",
          "- The remaining 136 candidate collections are **reserved** for later tranches and revisions. Do "
          "not score or inspect them against the key until a later tranche is frozen.", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="fail if the written files are out of date")
    a = ap.parse_args()
    rows = list(csv.DictReader(open(CANDIDATES, encoding="utf-8")))
    split = json.load(open(SPLIT, encoding="utf-8"))
    files = render(rows, split)
    if a.check:
        stale = [p for p, txt in files.items()
                 if not os.path.exists(p) or open(p, encoding="utf-8", newline="").read() != txt]
        if stale:
            sys.exit("out of date: " + ", ".join(os.path.relpath(p, ROOT) for p in stale))
        print("feasibility_v1 files are up to date")
        return
    for p, txt in files.items():
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(txt)
    m = json.loads(files[OUT_MANIFEST])
    print(f"{m['n_collections']} collections ({m['n_by_split']}) -> "
          + ", ".join(os.path.relpath(p, ROOT) for p in files))


if __name__ == "__main__":
    main()
