#!/usr/bin/env python3
"""Reviewer decisions, kept apart from the machine coding so a rebuild never loses them.

    data/matrix.json   machine output of pipeline/extract.py (rewritten on every crawl)
    data/reviews.json  human decisions (never written by the pipeline; edit by hand)

The two are merged at build time (build_release.py, build_web.py), so re-running the crawl
and extract.py can change what the machine reads, but cannot erase a correction. Each
decision records the machine value it was made against (``basis``); when the machine later
reads something different, the decision is reported as ``needs-re-review`` instead of being
applied silently to text the reviewer never saw.

A decision (one entry of ``reviews`` in data/reviews.json):

    {
      "taxon": "amanita_caesarea",          # taxon id, as in taxa.json
      "character": "volva_form",            # character id, as in characters.json
      "decision": "accept" | "correct" | "reject" | "confirm-missing",
      "value": ["saccate membranous"],      # required for "correct"; must fit the vocabulary
      "basis": {"value": [...]},            # the machine value you looked at (null if no cell)
      "reviewer": "Bryce", "date": "2026-12-16",
      "note": "why — quote the source if it helps"
    }

What each decision does to the released matrix:

    accept           machine cell kept, marked reviewed
    correct          value replaced; the machine value is kept under "machine" for audit
    reject           cell removed, so the taxon is *unknown* for it (never a false negative)
    confirm-missing  no cell; records that the source really is silent

Proposals (``proposals`` in the same file) are suggestions that have NOT been reviewed. They
are listed in the audit and the QA view but never change the released data.
"""
import copy
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DECISIONS = ("accept", "correct", "reject", "confirm-missing")

# States that are a *documented absence* — the source says the structure is not there.
# They are real values (rule 2: we never write value:false for silence), but a coverage table
# has to count them apart from presence states.
ABSENCE = {
    "annulus_type": {"absent"},
    "volva_form": {"absent"},
    "uv_remnants_pileus": {"absent"},
    "bulb_form": {"none"},
    "pileus_striation": {"nonstriate"},
    "margin_appendiculate": {False},
    "context_color_change": {"unchanging"},
}

# Where in a source description each field character is read, so a missing cell can say
# whether the source had anything to read (see taxa.json › source_fields).
READ_FROM = {
    "annulus_type": ("stipe › partial veil", "stipe › annulus", "partial veil"),
    "volva_form": ("stipe › universal veil", "stipe › volva"),
    "pileus_striation": ("pileus › margin",),
    "margin_appendiculate": ("pileus › margin",),
    "uv_remnants_pileus": ("pileus › universal veil",),
    "bulb_form": ("stipe › bulb",),
    "context_color_change": ("pileus › context", "stipe › context", "pileus context", "stipe context"),
    "pileus_color": ("pileus",),
}


def load(name, key=None, default=None):
    path = os.path.join(DATA, name)
    if not os.path.exists(path):
        if default is not None:
            return default
        raise SystemExit(f"missing {path}")
    obj = json.load(open(path, encoding="utf-8"))
    return obj[key] if key else obj


def load_reviews():
    return load("reviews.json", default={"reviews": [], "proposals": []})


def _norm(v):
    return sorted(v) if isinstance(v, list) else v


def validate(reviews, vocab, taxa_ids):
    """Fail loudly on a decision that names an unknown taxon/character or an illegal value."""
    errs, seen = [], set()
    for i, r in enumerate(reviews.get("reviews", [])):
        where = f"reviews[{i}] ({r.get('taxon')} / {r.get('character')})"
        if r.get("taxon") not in taxa_ids:
            errs.append(f"{where}: unknown taxon")
        spec = vocab.get(r.get("character"))
        if not spec:
            errs.append(f"{where}: unknown character")
            continue
        if r.get("decision") not in DECISIONS:
            errs.append(f"{where}: decision must be one of {DECISIONS}")
        for k in ("reviewer", "date"):
            if not r.get(k):
                errs.append(f"{where}: '{k}' is required")
        key = (r.get("taxon"), r.get("character"))
        if key in seen:
            errs.append(f"{where}: more than one decision for this cell")
        seen.add(key)
        if r.get("decision") == "correct":
            v = r.get("value")
            vals = v if isinstance(v, list) else [v]
            if v in (None, [], ""):
                errs.append(f"{where}: 'correct' needs a value")
            elif spec["type"] in ("cat1", "catN"):
                bad = [x for x in vals if x not in spec["states"]]
                if bad:
                    errs.append(f"{where}: {bad} not in the vocabulary {spec['states']}")
                if spec["type"] == "cat1" and isinstance(v, list):
                    errs.append(f"{where}: {r['character']} takes one state, not a list")
            elif spec["type"] == "bool" and not isinstance(v, bool):
                errs.append(f"{where}: value must be true or false")
            elif spec["type"] == "num" and not (isinstance(v, dict) and "min" in v and "max" in v):
                errs.append(f"{where}: value must be {{\"min\": …, \"max\": …}}")
    if errs:
        raise SystemExit("data/reviews.json is invalid:\n  " + "\n  ".join(errs))


def apply(matrix, reviews):
    """Return (released matrix, {(taxon, char): review record}). Does not modify ``matrix``."""
    out = copy.deepcopy(matrix)
    status = {}
    for r in reviews.get("reviews", []):
        tid, cid = r["taxon"], r["character"]
        cell = out.get(tid, {}).get(cid)
        machine = cell["value"] if cell else None
        basis = (r.get("basis") or {}).get("value")
        rec = {"status": None, "decision": r["decision"], "reviewer": r["reviewer"],
               "date": r["date"], "note": r.get("note", "")}
        changed = _norm(machine) != _norm(basis)
        d = r["decision"]
        if d == "accept":
            rec["status"] = "needs-re-review" if changed else "accepted"
        elif d == "correct":
            new = dict(cell) if cell else {"conf": "high", "src": "", "by": "reviewer"}
            new["value"] = r["value"]
            new.pop("flag", None)
            new["machine"] = {"value": machine, "by": cell["by"], "flag": cell.get("flag")} if cell else None
            out.setdefault(tid, {})[cid] = new
            rec["status"] = "corrected"
            if changed:
                rec["stale_basis"] = True   # the machine now reads something else; re-check
        elif d == "reject":
            out.get(tid, {}).pop(cid, None)
            rec["status"] = "rejected"
            if changed:
                rec["stale_basis"] = True
        elif d == "confirm-missing":
            rec["status"] = "needs-re-review" if cell else "confirmed-missing"
        if cid in out.get(tid, {}):
            out[tid][cid]["review"] = {k: rec[k] for k in ("status", "reviewer", "date", "note")
                                       if rec.get(k)}
        status[(tid, cid)] = rec
    return out, status


def field_characters(sections):
    """The field characters audited for the release: the Simple route's question set."""
    return [q["char"] for q in sections["simple"]["questions"]]


def machine_status(tid, cid, cell, conflict_ids, source_fields):
    if (tid, cid) in conflict_ids:
        return "conflicting"
    if cell is None:
        read = READ_FROM.get(cid, ())
        return "missing-not-coded" if any(f in source_fields for f in read) else "missing-no-source-text"
    if cell.get("flag"):
        return "ambiguous"
    vals = cell["value"] if isinstance(cell["value"], list) else [cell["value"]]
    absent = ABSENCE.get(cid, set())
    if vals and all(v in absent for v in vals):
        return "documented-absent"
    return "documented"


def audit(matrix, released, review_status, taxa, conflicts, chars, proposals=()):
    """One row per (taxon, field character): what the machine read and where review stands."""
    conflict_ids = {}
    for c in conflicts:
        conflict_ids.setdefault((c["taxon"], c["character"]), []).append(c["detail"])
    props = {(p["taxon"], p["character"]): p for p in proposals}
    rows = []
    for t in taxa:
        for cid in chars:
            cell = matrix.get(t["id"], {}).get(cid)
            rel = released.get(t["id"], {}).get(cid)
            ms = machine_status(t["id"], cid, cell, conflict_ids, set(t.get("source_fields", [])))
            rv = review_status.get((t["id"], cid))
            row = {
                "taxon": t["id"], "character": cid, "section": t.get("section") or t.get("genus"),
                "machine_status": ms,
                "review_status": rv["status"] if rv else "unreviewed",
                "value": rel["value"] if rel else None,
            }
            if cell:
                row.update({"machine_value": cell["value"], "conf": cell["conf"], "by": cell["by"],
                            "loc": cell.get("loc"), "src": cell["src"]})
                if cell.get("flag"):
                    row["flag"] = cell["flag"]
            if (t["id"], cid) in conflict_ids:
                row["conflicts"] = conflict_ids[(t["id"], cid)]
            if rv:
                row["review"] = rv
            if (t["id"], cid) in props:
                p = props[(t["id"], cid)]
                row["proposal"] = {k: p[k] for k in ("decision", "value", "note", "by") if k in p}
            rows.append(row)
    return rows


def usable(row):
    """A field cell the key can rely on: a reviewed value, or a clean machine reading."""
    if row["review_status"] in ("accepted", "corrected"):
        return True
    if row["review_status"] in ("rejected", "needs-re-review"):
        return False
    return row["machine_status"] in ("documented", "documented-absent")
