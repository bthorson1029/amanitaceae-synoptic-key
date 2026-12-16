#!/usr/bin/env python3
"""Release metadata, the field-data audit and the landing page — all from one set of numbers.

    python3 pipeline/build_release.py [OUT_DIR]

Reads data/ (machine matrix, taxa, conflicts, characters, sections, reviews) and writes

    data/release.json       dataset version, release date, data hash and every public count
    data/field_audit.json   one row per taxon × field character: machine status + review status
    FIELD_COVERAGE.md       the coverage table by character and section, with unresolved gaps
    index.html              the GitHub Pages landing page (from web/index.template.html)

The landing page, the app (build_web.py inlines release.json) and the coverage table all read
the same release.json, so their counts cannot disagree. With OUT_DIR, everything is written
there instead (tests/check_build.py uses that to detect a stale build).

Bump DATASET_VERSION and RELEASED whenever the released data changes. Nothing here reads the
clock, so the build is byte-for-byte reproducible.
"""
import hashlib
import html
import json
import os
import sys
from collections import Counter, OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import review  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

DATASET_VERSION = "0.2.1"
RELEASED = "2026-12-16"
SOURCE = "https://dikarya.us/amanitaceae/"
# A taxon has usable field data when at least this many of the eight field characters hold a
# clean or reviewed value (see review.usable). Below it, the key can say little about the taxon.
USABLE_MIN = 3

MACHINE_ORDER = ["documented", "documented-absent", "ambiguous", "conflicting",
                 "missing-not-coded", "missing-no-source-text"]
REVIEW_ORDER = ["unreviewed", "accepted", "corrected", "rejected", "confirmed-missing", "deferred",
                "needs-re-review"]
MACHINE_GLOSS = {
    "documented": "the source states a value and it was coded cleanly",
    "documented-absent": "the source states the structure is absent (a real value, not silence)",
    "ambiguous": "coded, but flagged: the wording did not fit the vocabulary cleanly",
    "conflicting": "the coder found contradictory or unmappable wording (see conflicts.json)",
    "missing-not-coded": "the source describes this part of the mushroom, but no value was coded",
    "missing-no-source-text": "the source page has no text for this part of the mushroom",
}


def dump_json(obj, path):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def data_hash(names):
    h = hashlib.sha256()
    for n in names:
        h.update(n.encode())
        p = os.path.join(DATA, n)
        if os.path.exists(p):
            h.update(open(p, "rb").read().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:12]


def section_key(row, taxa_by_id):
    t = taxa_by_id[row["taxon"]]
    return t.get("section") or (t["genus"] if t["genus"] != "Amanita" else "section not recorded")


def build(out_dir=None):
    chars = review.load("characters.json", "characters")
    vocab = {c["id"]: c for c in chars}
    taxa = review.load("taxa.json", "taxa")
    matrix = review.load("matrix.json")
    conflicts = review.load("conflicts.json", "conflicts")
    sections = review.load("sections.json")
    reviews = review.load_reviews()
    review.validate(reviews, vocab, {t["id"] for t in taxa})

    released, rstatus = review.apply(matrix, reviews, review.load_passages())
    fchars = review.field_characters(sections)
    rows = review.audit(matrix, released, rstatus, taxa, conflicts, fchars, reviews.get("proposals", []))
    by_id = {t["id"]: t for t in taxa}

    usable_per_taxon = Counter(r["taxon"] for r in rows if review.usable(r))
    n_usable_taxa = sum(1 for t in taxa if usable_per_taxon[t["id"]] >= USABLE_MIN)
    prior_sections = [s for s in sections["sections"] if s.get("status") == "prior"]

    release = OrderedDict([
        ("dataset_version", DATASET_VERSION),
        ("released", RELEASED),
        ("data_sha256", data_hash(["characters.json", "taxa.json", "matrix.json", "conflicts.json",
                                   "sections.json", "reviews.json", "source_passages.json"])),
        ("source", SOURCE),
        ("taxonomy", "Cui et al. 2018"),
        ("counts", OrderedDict([
            ("taxa", len(taxa)),
            ("taxa_with_usable_field_data", n_usable_taxa),
            ("usable_field_data_rule", f"at least {USABLE_MIN} of the {len(fchars)} field characters "
                                       "hold a clean or reviewed value"),
            ("characters", sum(1 for c in chars if not c.get("display_only"))),
            ("field_characters", len(fchars)),
            ("sections", len(prior_sections)),
            ("subgenera", len({s["subgenus"] for s in prior_sections})),
            ("field_cells", len(rows)),
            ("field_cells_usable", sum(1 for r in rows if review.usable(r))),
            ("field_cells_by_machine_status", OrderedDict(
                (k, sum(1 for r in rows if r["machine_status"] == k)) for k in MACHINE_ORDER)),
            ("field_cells_by_review_status", OrderedDict(
                (k, sum(1 for r in rows if r["review_status"] == k)) for k in REVIEW_ORDER)),
            ("extraction_conflicts", len(conflicts)),
            ("reviewer_decisions", len(reviews.get("reviews", []))),
            ("open_proposals", len(reviews.get("proposals", []))),
        ])),
        ("field_character_ids", fchars),
    ])

    out_dir = out_dir or None
    paths = {
        "release": os.path.join(out_dir or DATA, "release.json"),
        "audit": os.path.join(out_dir or DATA, "field_audit.json"),
        "coverage": os.path.join(out_dir or ROOT, "FIELD_COVERAGE.md"),
        "index": os.path.join(out_dir or ROOT, "index.html"),
    }
    dump_json(release, paths["release"])
    dump_json({"about": "Generated by pipeline/build_release.py — do not edit. One row per taxon × "
                        "field character. machine_status is what extract.py read; review_status is "
                        "the reviewer decision from data/reviews.json.",
               "dataset_version": DATASET_VERSION, "rows": rows}, paths["audit"])
    open(paths["coverage"], "w", encoding="utf-8", newline="\n").write(
        coverage_md(release, rows, by_id, vocab, fchars, usable_per_taxon))
    open(paths["index"], "w", encoding="utf-8", newline="\n").write(landing(release))
    c = release["counts"]
    print(f"release {DATASET_VERSION} ({RELEASED}, data {release['data_sha256']}): {c['taxa']} taxa, "
          f"{c['taxa_with_usable_field_data']} with usable field data, {c['characters']} characters, "
          f"{c['sections']} sections; field cells {c['field_cells_usable']}/{c['field_cells']} usable, "
          f"{c['field_cells_by_review_status']['unreviewed']} unreviewed")
    return release


def coverage_md(release, rows, by_id, vocab, fchars, usable_per_taxon):
    c = release["counts"]
    L = [f"# Field-data coverage — dataset {release['dataset_version']} ({release['released']})", "",
         "Generated by `pipeline/build_release.py` from `data/field_audit.json`; do not edit by hand.",
         f"Data hash `{release['data_sha256']}`. Every one of the {c['field_cells']} field cells "
         f"({c['taxa']} taxa × {c['field_characters']} field characters, the Simple route's questions) "
         "has a machine status and a review status.", "",
         f"**{c['taxa_with_usable_field_data']} of {c['taxa']} taxa have usable field data** "
         f"({c['usable_field_data_rule']}). {c['field_cells_usable']} of {c['field_cells']} field cells "
         "are usable.", "", "## Status key", ""]
    for k in MACHINE_ORDER:
        L.append(f"- **{k}** ({c['field_cells_by_machine_status'][k]}): {MACHINE_GLOSS[k]}")
    L += ["", "Review status: " + ", ".join(f"{k} {v}" for k, v in c["field_cells_by_review_status"].items()),
          "", "## By character", "",
          "| character | " + " | ".join(MACHINE_ORDER) + " | usable |",
          "|---|" + "---:|" * (len(MACHINE_ORDER) + 1)]
    for cid in fchars:
        rs = [r for r in rows if r["character"] == cid]
        cnt = Counter(r["machine_status"] for r in rs)
        L.append(f"| {vocab[cid]['label']} (`{cid}`) | " + " | ".join(str(cnt.get(k, 0)) for k in MACHINE_ORDER)
                 + f" | {sum(1 for r in rs if review.usable(r))}/{len(rs)} |")
    secs = []
    for r in rows:
        s = section_key(r, by_id)
        if s not in secs:
            secs.append(s)
    L += ["", "## By section", "",
          "Usable cells / all cells for each field character. A section with few taxa or few usable "
          "cells is thinly documented; do not read its ranking as validated.", "",
          "| section | taxa | " + " | ".join(f"`{c}`" for c in fchars) + " |",
          "|---|---:|" + "---:|" * len(fchars)]
    for s in secs:
        rs = [r for r in rows if section_key(r, by_id) == s]
        n = len({r["taxon"] for r in rs})
        cells = []
        for cid in fchars:
            x = [r for r in rs if r["character"] == cid]
            cells.append(f"{sum(1 for r in x if review.usable(r))}/{len(x)}")
        L.append(f"| {s} | {n} | " + " | ".join(cells) + " |")
    L += ["", "## By taxon", "", "| taxon | section | usable field cells |", "|---|---|---:|"]
    for tid, t in by_id.items():
        L.append(f"| *{t['name']}* | {t.get('section') or t['genus']} | {usable_per_taxon[tid]}/{len(fchars)} |")
    gaps = [r for r in rows if not review.usable(r) and r["machine_status"] != "missing-no-source-text"]
    L += ["", "## Unresolved gaps", "",
          "Cells where the source has text but the key has no usable value, or where review is "
          "still needed. Cells with no source text at all are counted above but not listed — they "
          "need a better source description, not a reviewer.", "",
          "| taxon | character | machine status | review | value | note |", "|---|---|---|---|---|---|"]
    for r in gaps:
        note = "; ".join(r.get("conflicts", [])) or (f"flag: {r['flag']}" if r.get("flag") else "")
        if r.get("proposal"):
            note += (" · " if note else "") + f"proposed: {r['proposal'].get('decision')} " \
                    f"{json.dumps(r['proposal'].get('value'), ensure_ascii=False) if 'value' in r['proposal'] else ''}".rstrip()
        v = json.dumps(r.get("machine_value"), ensure_ascii=False) if r.get("machine_value") is not None else "—"
        L.append(f"| *{by_id[r['taxon']]['name']}* | `{r['character']}` | {r['machine_status']} | "
                 f"{r['review_status']} | {v.replace('|', '/')} | {note.replace('|', '/')} |")
    L += ["", "To record a decision, add it to `data/reviews.json` (format in `pipeline/review.py`) "
          "and rebuild; see README › Reviewing the data.", ""]
    return "\n".join(L)


def landing(release):
    tpl = open(os.path.join(ROOT, "web", "index.template.html"), encoding="utf-8").read()
    c = release["counts"]
    subs = {
        "VERSION": release["dataset_version"], "RELEASED": release["released"],
        "HASH": release["data_sha256"], "TAXA": c["taxa"], "USABLE": c["taxa_with_usable_field_data"],
        "CHARACTERS": c["characters"], "FIELD_CHARACTERS": c["field_characters"],
        "SECTIONS": c["sections"], "SUBGENERA": c["subgenera"],
        "UNREVIEWED": c["field_cells_by_review_status"]["unreviewed"], "FIELD_CELLS": c["field_cells"],
    }
    for k, v in subs.items():
        tpl = tpl.replace("{{" + k + "}}", html.escape(str(v)))
    if "{{" in tpl:
        raise SystemExit("web/index.template.html has an unknown {{placeholder}}")
    return tpl


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else None)
