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
      "decision": "accept" | "correct" | "reject" | "confirm-missing" | "defer",
      "value": ["saccate membranous"],      # required for "correct"; must fit the vocabulary
      "basis": {"value": [...],             # the machine value you looked at (null if no cell)
                "source_sha": "1f2e…"},     # hash of the source passage you read (optional;
                                            # the review queue fills it in, see source_sha())
      "reviewer": "Bryce", "date": "2026-12-16",
      "note": "why — quote the source if it helps",   # required for correct/reject/defer
      "refs": ["https://…", "Bas 1969: 412"],         # optional supporting references
      "second_review": {"reviewer": "…", "date": "…", "note": "…"}   # optional, see below
    }

What each decision does to the released matrix:

    accept           machine cell kept, marked reviewed
    correct          value replaced; the machine value is kept under "machine" for audit
    reject           cell removed, so the taxon is *unknown* for it (never a false negative)
    confirm-missing  no cell; records that the source really is silent
    defer            nothing changes; records why the cell cannot be decided yet (the note
                     is required), so a deferral is documented rather than silently skipped

A decision goes back to **needs-re-review** when what it was made against has changed:
the machine now reads a different value than ``basis.value``, or the source passage now
hashes differently from ``basis.source_sha``. A correction or rejection keeps its effect
while it waits (a human value is safer than an unreviewed machine one); an accept, a
confirm-missing or a deferral has no effect to keep.

A correction that can newly exclude the taxon (it removes a machine state, flips a yes/no,
or codes a cell the machine left empty) is marked as needing a second reviewer until
``second_review`` is filled in. It is applied either way; the audit lists it separately.

Proposals (``proposals`` in the same file) are suggestions that have NOT been reviewed. They
are listed in the audit and the QA view but never change the released data.
"""
import copy
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DECISIONS = ("accept", "correct", "reject", "confirm-missing", "defer")
NOTE_REQUIRED = ("correct", "reject", "defer")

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


def load_passages():
    return load("source_passages.json", "passages", default={"passages": {}})


def cell_locs(cid, cell=None):
    """The source locations a reviewer reads for one cell: where the character is normally
    read from, plus wherever the machine actually found its value."""
    locs = list(READ_FROM.get(cid, ()))
    if cell and cell.get("loc") and cell["loc"] not in locs:
        locs.append(cell["loc"])
    return locs


def cell_passages(taxon_passages, cid, cell=None):
    """[(loc, text)] for one cell, in reading order; empty when the source says nothing."""
    return [(loc, taxon_passages[loc]) for loc in cell_locs(cid, cell) if loc in taxon_passages]


def source_sha(taxon_passages, cid, cell=None):
    """Short hash of the passages behind a cell. Recorded with a decision; a different hash at
    build time means the source changed under the reviewer, so the decision is re-opened."""
    import hashlib
    h = hashlib.sha256()
    for loc, text in cell_passages(taxon_passages, cid, cell):
        h.update(loc.encode() + b"\n" + text.encode() + b"\n")
    return h.hexdigest()[:12]


def can_newly_exclude(machine, value):
    """True when replacing ``machine`` with ``value`` can exclude the taxon on some answer that
    the machine value kept it for: a state removed, a yes/no flipped, or a cell created."""
    if machine is None:
        return True
    if isinstance(machine, list):
        return bool(set(machine) - set(value if isinstance(value, list) else [value]))
    return machine != value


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
        if r.get("decision") in NOTE_REQUIRED and not str(r.get("note", "")).strip():
            errs.append(f"{where}: '{r['decision']}' needs a note giving the reason")
        if "refs" in r and not (isinstance(r["refs"], list) and all(isinstance(x, str) for x in r["refs"])):
            errs.append(f"{where}: 'refs' must be a list of strings")
        sr = r.get("second_review")
        if sr is not None and not (isinstance(sr, dict) and sr.get("reviewer") and sr.get("date")):
            errs.append(f"{where}: 'second_review' needs a reviewer and a date")
        if sr and sr.get("reviewer") == r.get("reviewer"):
            errs.append(f"{where}: the second reviewer must be someone other than the first")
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


def apply(matrix, reviews, passages=None):
    """Return (released matrix, {(taxon, char): review record}). Does not modify ``matrix``.

    ``passages`` (data/source_passages.json › passages) enables the source-change check; a
    decision without ``basis.source_sha`` is only checked against the machine value.
    """
    out = copy.deepcopy(matrix)
    status = {}
    for r in reviews.get("reviews", []):
        tid, cid = r["taxon"], r["character"]
        cell = out.get(tid, {}).get(cid)
        machine = cell["value"] if cell else None
        basis = r.get("basis") or {}
        rec = {"status": None, "decision": r["decision"], "reviewer": r["reviewer"],
               "date": r["date"], "note": r.get("note", "")}
        for k in ("value", "refs", "second_review"):
            if k in r:
                rec[k] = r[k]
        stale = []
        if _norm(machine) != _norm(basis.get("value")):
            stale.append("machine value changed")
        if basis.get("source_sha") and passages is not None \
                and source_sha(passages.get(tid, {}), cid, matrix.get(tid, {}).get(cid)) != basis["source_sha"]:
            stale.append("source passage changed")
        d = r["decision"]
        if d == "accept":
            rec["status"] = "accepted"
        elif d == "correct":
            new = dict(cell) if cell else {"conf": "high", "src": "", "by": "reviewer"}
            new["value"] = r["value"]
            new.pop("flag", None)
            new["machine"] = {"value": machine, "by": cell["by"], "flag": cell.get("flag")} if cell else None
            out.setdefault(tid, {})[cid] = new
            rec["status"] = "corrected"
            if can_newly_exclude(machine, r["value"]):
                rec["second_review"] = r.get("second_review") or "needed"
        elif d == "reject":
            out.get(tid, {}).pop(cid, None)
            rec["status"] = "rejected"
        elif d == "confirm-missing":
            rec["status"] = "confirmed-missing"
            if cell:
                stale.append("the machine now codes a value")
        elif d == "defer":
            rec["status"] = "deferred"
        if stale:
            rec["status"] = "needs-re-review"
            rec["stale"] = stale
            rec["stale_basis"] = True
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
                row["proposal"] = {k: p[k] for k in ("decision", "value", "note", "by", "depends_on") if k in p}
            rows.append(row)
    return rows


def usable(row):
    """A field cell the key can rely on: a reviewed value, or a clean machine reading."""
    if row["review_status"] in ("accepted", "corrected"):
        return True
    if row["review_status"] in ("rejected", "needs-re-review"):
        return False
    # unreviewed, deferred or confirmed-missing: the machine reading decides
    return row["machine_status"] in ("documented", "documented-absent")
