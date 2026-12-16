#!/usr/bin/env python3
"""Taxon concepts, names and their relationships — data/taxon_concepts.json.

    python3 pipeline/concepts.py            # validate the registry and print a report

The key's matrix is keyed by *taxon* (one row per source page). That is fine until a
name changes, a species is split, or a collection can only be placed in a group.
This module keeps those things apart:

* a **concept** (``TC-####``) is a name as circumscribed by one source. Its id is
  opaque and permanent; it never changes when the name does;
* a **name** (``TN-####``) is a string with its authorship and type — formal,
  provisional, temporary code (sp-T31), lineage code (sp. jack5), informal, synonym
  or misapplied. One name can label several concepts (A. jacksonii as the source page
  uses it, and A. jacksonii s.s. of the 2026 study);
* a **relationship** (``TR-####``) is one sourced assertion between them, with the
  date it was revised. Relationships are append-only: a revision adds records and
  never edits or deletes an old one, so historical voucher links stay traceable;
* a **voucher** keeps every determination it has ever had, in order.

Two rules the validator enforces, because they are where a taxonomic database
usually goes wrong:

1. **No inferred equivalence.** There is no "same as" predicate. Similar names and
   similar appearance are recorded, if a source says so, as ``compared_with`` —
   which never moves a voucher or a key result. ``concepts_for_name`` matches name
   strings exactly; it never fuzzes.
2. **Every relationship has a source and a revision date**, and ``unverified``
   relationships (worth an expert's look, stated by no source we hold) are never used
   to resolve anything.
"""
import copy
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
PATH = os.path.join(DATA, "taxon_concepts.json")

ID_RE = {"concept": re.compile(r"^TC-\d{4,}$"), "name": re.compile(r"^TN-\d{4,}$"),
         "relationship": re.compile(r"^TR-\d{4,}$"), "event": re.compile(r"^TE-\d{4,}$")}
DATE_RE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
USABLE = ("published", "provisional")       # assertions the key may act on


# =========================================================================== load / save
def load(path=PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(reg, path=PATH):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)
        f.write("\n")


def _index(reg):
    return ({c["id"]: c for c in reg["concepts"]},
            {n["id"]: n for n in reg["names"]},
            {s["id"]: s for s in reg["sources"]})


# =========================================================================== validation
def validate(reg, taxa_ids=None, section_ids=None):
    """Return a list of problems (empty when the registry is sound)."""
    errs = []
    concepts, names, sources = _index(reg)
    vocab = reg["vocab"]
    retired = set(reg["id_policy"].get("retired", []))

    def uniq(kind, items):
        seen = set()
        for x in items:
            i = x.get("id")
            if not ID_RE[kind].match(i or ""):
                errs.append(f"{kind} id {i!r} does not match {ID_RE[kind].pattern}")
            if i in seen:
                errs.append(f"duplicate {kind} id {i}")
            if i in retired:
                errs.append(f"{kind} id {i} is retired and must not be reused")
            seen.add(i)

    uniq("concept", reg["concepts"])
    uniq("name", reg["names"])
    uniq("relationship", reg["relationships"])
    uniq("event", reg["events"])

    for n in reg["names"]:
        if n["type"] not in vocab["name_type"]:
            errs.append(f"{n['id']}: unknown name type {n['type']!r}")
        if n.get("source") not in sources:
            errs.append(f"{n['id']}: unknown source {n.get('source')!r}")

    for c in reg["concepts"]:
        if c["kind"] not in vocab["concept_kind"]:
            errs.append(f"{c['id']}: unknown kind {c['kind']!r}")
        if c["status"] not in vocab["concept_status"]:
            errs.append(f"{c['id']}: unknown status {c['status']!r}")
        if c["kind"] == "complex" and c.get("field_resolvable") is False and not c.get("why_unresolved"):
            errs.append(f"{c['id']}: an unresolved complex must say why (why_unresolved)")
        if c.get("source") and c["source"] not in sources:
            errs.append(f"{c['id']}: unknown source {c['source']!r}")
        if c.get("key_taxon") and taxa_ids is not None and c["key_taxon"] not in taxa_ids:
            errs.append(f"{c['id']}: key_taxon {c['key_taxon']!r} is not in data/taxa.json")

    key_taxa = [c["key_taxon"] for c in reg["concepts"] if c.get("key_taxon")]
    for t in {t for t in key_taxa if key_taxa.count(t) > 1}:
        errs.append(f"key taxon {t} is attached to more than one concept")

    preds = vocab["predicates"]
    for r in reg["relationships"]:
        rid = r["id"]
        if r["predicate"] not in preds:
            errs.append(f"{rid}: unknown predicate {r['predicate']!r} "
                        "(there is deliberately no equivalence predicate)")
            continue
        if r.get("assertion") not in vocab["assertion"]:
            errs.append(f"{rid}: assertion must be one of {list(vocab['assertion'])}")
        if r.get("source") not in sources:
            errs.append(f"{rid}: every relationship needs a known source (got {r.get('source')!r})")
        if not DATE_RE.match(str(r.get("revised") or "")):
            errs.append(f"{rid}: every relationship needs a revision date (YYYY[-MM[-DD]])")
        p, s, o = r["predicate"], r["subject"], r["object"]
        if p == "has_name":
            if s not in concepts or o not in names:
                errs.append(f"{rid}: has_name must link a concept to a name")
            if not r.get("role"):
                errs.append(f"{rid}: has_name needs a role")
        elif p == "renamed_to":
            if s not in names or o not in names:
                errs.append(f"{rid}: renamed_to must link two names")
        elif p == "placed_in":
            if s not in concepts:
                errs.append(f"{rid}: unknown concept {s}")
            if section_ids is not None and o not in section_ids:
                errs.append(f"{rid}: section {o!r} is not in data/sections.json")
        else:
            if s not in concepts or o not in concepts:
                errs.append(f"{rid}: {p} must link two concepts ({s} -> {o})")
            elif p == "part_of" and concepts[o]["kind"] != "complex":
                errs.append(f"{rid}: part_of must point at a complex, {o} is a {concepts[o]['kind']}")
        if r.get("event") and r["event"] not in {e["id"] for e in reg["events"]}:
            errs.append(f"{rid}: unknown event {r['event']}")

    for e in reg["events"]:
        if not DATE_RE.match(str(e.get("date") or "")):
            errs.append(f"{e['id']}: event needs a date")
        if e.get("source") not in sources:
            errs.append(f"{e['id']}: unknown source {e.get('source')!r}")

    for v in reg["vouchers"]:
        if not v.get("determinations"):
            errs.append(f"voucher {v['id']}: no determinations")
        for d in v.get("determinations", []):
            if d["concept"] not in concepts:
                errs.append(f"voucher {v['id']}: determination to unknown concept {d['concept']}")
            if d.get("source") not in sources:
                errs.append(f"voucher {v['id']}: determination needs a known source")
    return errs


# =========================================================================== queries
def _rels(reg, predicate=None, subject=None, obj=None, usable_only=True):
    out = [r for r in reg["relationships"]
           if (predicate is None or r["predicate"] == predicate)
           and (subject is None or r["subject"] == subject)
           and (obj is None or r["object"] == obj)
           and (not usable_only or r.get("assertion") in USABLE)]
    # later revisions win; ties broken by id so the order is deterministic
    return sorted(out, key=lambda r: (str(r["revised"]), r["id"]))


def names_of(reg, concept_id):
    """Current names of a concept: [(name record, role)], the latest role per name."""
    _, names, _ = _index(reg)
    latest = {}
    for r in _rels(reg, "has_name", subject=concept_id):
        latest[r["object"]] = r["role"]
    return [(names[n], role) for n, role in latest.items()]


def display_name(reg, concept_id):
    """The concept's current name — or its label when that name also labels another
    concept (A. jacksonii as the source page uses it vs. A. jacksonii s.s.)."""
    order = ("accepted", "provisional", "temporary", "informal", "lineage")
    label = _index(reg)[0][concept_id]["label"]
    ns = names_of(reg, concept_id)
    for role in order:
        for n, rl in ns:
            if rl == role:
                return label if len(concepts_for_name(reg, n["string"])) > 1 else n["string"]
    return label


def concepts_for_name(reg, string):
    """Every concept that has carried this exact name string, in any role.

    Exact match only (whitespace-normalised). A name is not a concept: the answer can
    hold several concepts, and a near-miss string returns nothing rather than a guess.
    """
    want = " ".join(string.split())
    nids = {n["id"] for n in reg["names"] if " ".join(n["string"].split()) == want}
    return sorted({r["subject"] for r in reg["relationships"]
                   if r["predicate"] == "has_name" and r["object"] in nids})


def complex_of(reg, concept_id):
    """The complex a concept is placed in by a usable (published/provisional) assertion."""
    rs = _rels(reg, "part_of", subject=concept_id)
    return rs[-1]["object"] if rs else None


def members(reg, complex_id, usable_only=True):
    """Current members: superseded concepts (merged or split away) are left out; their
    history is still reachable through resolve_voucher and the relationships."""
    concepts, _, _ = _index(reg)
    return sorted({r["subject"] for r in _rels(reg, "part_of", obj=complex_id, usable_only=usable_only)
                   if concepts[r["subject"]]["status"] != "superseded"})


def concept_for_taxon(reg, taxon_id):
    for c in reg["concepts"]:
        if c.get("key_taxon") == taxon_id:
            return c["id"]
    return None


def successors(reg, concept_id):
    """Where a superseded concept went: ('merged', [target]) or ('split', [parts]) or (None, [])."""
    m = _rels(reg, "merged_into", subject=concept_id)
    if m:
        return "merged", [m[-1]["object"]]
    s = _rels(reg, "split_into", subject=concept_id)
    if s:
        return "split", [r["object"] for r in s]
    return None, []


def resolve_voucher(reg, voucher_id):
    """The finest defensible identification of a voucher today, and why.

    Starts from its latest determination. A merge is followed (the target contains
    it). A split is NOT followed — the collection was never re-examined against the
    parts — so the answer stops at the complex the old concept belongs to, or at the
    old concept itself, and says why. A rename needs no handling: the concept id never
    changed, only its name.
    """
    concepts, _, _ = _index(reg)
    v = next(x for x in reg["vouchers"] if x["id"] == voucher_id)
    det = v["determinations"][-1]
    cid, trail = det["concept"], [det["concept"]]
    while concepts[cid]["status"] == "superseded":
        how, nxt = successors(reg, cid)
        if how == "merged":
            cid = nxt[0]
            trail.append(cid)
            continue
        if how == "split":
            parts = ", ".join(display_name(reg, p) for p in nxt)
            cx = complex_of(reg, cid)
            reason = (f"Determined as {display_name(reg, cid)} before it was split into {parts}; "
                      "the collection has not been re-examined against the parts.")
            if cx:
                return {"voucher": voucher_id, "concept": cx, "level": "complex",
                        "name": display_name(reg, cx), "reason": reason, "trail": trail,
                        "candidates": nxt}
            return {"voucher": voucher_id, "concept": cid, "level": "superseded",
                    "name": display_name(reg, cid), "reason": reason, "trail": trail,
                    "candidates": nxt}
        break
    c = concepts[cid]
    if c["kind"] == "complex":
        return {"voucher": voucher_id, "concept": cid, "level": "complex",
                "name": display_name(reg, cid),
                "reason": "Narrower identification unavailable. " + c.get("why_unresolved", ""),
                "to_go_further": c.get("to_go_further", []), "trail": trail,
                "candidates": members(reg, cid)}
    return {"voucher": voucher_id, "concept": cid, "level": "concept",
            "name": display_name(reg, cid), "reason": f"Determined by {det['by']} ({det['basis']}).",
            "trail": trail}


def key_result(reg, taxon_ids):
    """Group surviving key candidates by unresolved complex — the logic the app mirrors.

    Returns one entry per complex that holds at least one candidate (with the members
    the key cannot separate, and the members it does not code at all), plus the
    candidates that belong to no unresolved complex. Mirrors ``complexGroups()`` in
    web/app.template.html.
    """
    concepts, _, _ = _index(reg)
    by_cx, plain = {}, []
    for t in taxon_ids:
        cid = concept_for_taxon(reg, t)
        cx = complex_of(reg, cid) if cid else None
        if cx and concepts[cx].get("field_resolvable") is False:
            by_cx.setdefault(cx, []).append(t)
        else:
            plain.append(t)
    groups = []
    for cx, ts in by_cx.items():
        mem = members(reg, cx)
        coded = [m for m in mem if concepts[m].get("key_taxon")]
        groups.append({"complex": cx, "name": display_name(reg, cx), "candidates": ts,
                       "members": mem, "uncoded": [m for m in mem if m not in coded],
                       "why": concepts[cx]["why_unresolved"],
                       "to_go_further": concepts[cx].get("to_go_further", [])})
    return groups, plain


# =========================================================================== revisions
# Each returns a NEW registry; the old one is untouched. Nothing is edited in place
# except a concept's current `status`, and that change is logged as an event.
def _next(items, prefix):
    nums = [int(x["id"].split("-")[1]) for x in items if x["id"].startswith(prefix)]
    return f"{prefix}{(max(nums) if nums else 0) + 1:04d}"


def _event(reg, date, kind, source, summary, affects):
    e = {"id": _next(reg["events"], "TE-"), "date": date, "kind": kind, "source": source,
         "summary": summary, "affects": affects}
    reg["events"].append(e)
    return e["id"]


def rename(reg, concept_id, string, authorship, name_type, source, date, role="accepted"):
    """A concept gets a new name (e.g. a temporary code is formally published).

    The concept id is unchanged, so every voucher and key row pointing at it follows
    automatically. The old name stays on record with role 'former'.
    """
    reg = copy.deepcopy(reg)
    old = [(n, rl) for n, rl in names_of(reg, concept_id) if rl in ("accepted", "provisional", "temporary")]
    nid = _next(reg["names"], "TN-")
    reg["names"].append({"id": nid, "string": string, "authorship": authorship, "type": name_type,
                         "nomenclatural_status": "", "source": source})
    eid = _event(reg, date, "name change", source, f"{display_name(reg, concept_id)} -> {string}", [concept_id])
    for n, _ in old:
        reg["relationships"].append({"id": _next(reg["relationships"], "TR-"), "subject": concept_id,
            "predicate": "has_name", "object": n["id"], "role": "former", "assertion": "published",
            "source": source, "revised": date, "event": eid})
        reg["relationships"].append({"id": _next(reg["relationships"], "TR-"), "subject": n["id"],
            "predicate": "renamed_to", "object": nid, "assertion": "published",
            "source": source, "revised": date, "event": eid})
    reg["relationships"].append({"id": _next(reg["relationships"], "TR-"), "subject": concept_id,
        "predicate": "has_name", "object": nid, "role": role, "assertion": "published",
        "source": source, "revised": date, "event": eid})
    return reg


def split(reg, concept_id, parts, source, date):
    """Divide a concept. `parts` = [{"label", "name", "authorship", "name_type"}].

    The old concept is marked superseded (logged), new concepts are created, and the
    old one gets split_into links. Vouchers keep their old determination; resolve_voucher
    reports them at the coarser level until someone re-determines them.
    """
    reg = copy.deepcopy(reg)
    concepts, _, _ = _index(reg)
    old = concepts[concept_id]
    eid = _event(reg, date, "split", source, f"{old['label']} split into "
                 + ", ".join(p["label"] for p in parts), [concept_id])
    cx = complex_of(reg, concept_id)
    new_ids = []
    for p in parts:
        cid = _next(reg["concepts"], "TC-")
        reg["concepts"].append({"id": cid, "kind": "species", "status": "accepted", "label": p["label"],
                                "source": source, "section": old.get("section")})
        nid = _next(reg["names"], "TN-")
        reg["names"].append({"id": nid, "string": p["name"], "authorship": p.get("authorship", ""),
                             "type": p.get("name_type", "formal"), "nomenclatural_status": "", "source": source})
        rel = lambda **kw: reg["relationships"].append(
            {"id": _next(reg["relationships"], "TR-"), "assertion": "published", "source": source,
             "revised": date, "event": eid, **kw})
        rel(subject=cid, predicate="has_name", object=nid, role="accepted")
        rel(subject=concept_id, predicate="split_into", object=cid)
        if cx:
            rel(subject=cid, predicate="part_of", object=cx)
        new_ids.append(cid)
    old["status"] = "superseded"
    reg["events"][-1]["prior_status"] = {concept_id: "accepted"}
    return reg, new_ids


def determine(reg, voucher_id, concept_id, by, date, basis, source):
    """Append a determination; earlier ones are kept as the voucher's history."""
    reg = copy.deepcopy(reg)
    v = next(x for x in reg["vouchers"] if x["id"] == voucher_id)
    v["determinations"].append({"concept": concept_id, "by": by, "date": date, "basis": basis,
                                "source": source})
    return reg


def add_collection(reg, voucher_id, concept_id, by, date, basis, source, locality=""):
    reg = copy.deepcopy(reg)
    reg["vouchers"].append({"id": voucher_id, "locality": locality, "collected": date, "links": [],
                            "sequenced": [], "determinations": [{"concept": concept_id, "by": by,
                            "date": date, "basis": basis, "source": source}]})
    return reg


# =========================================================================== CLI
def context_ids():
    taxa = json.load(open(os.path.join(DATA, "taxa.json"), encoding="utf-8"))["taxa"]
    secs = json.load(open(os.path.join(DATA, "sections.json"), encoding="utf-8"))["sections"]
    return {t["id"] for t in taxa}, {s["id"] for s in secs}


def main():
    reg = load()
    taxa_ids, section_ids = context_ids()
    errs = validate(reg, taxa_ids, section_ids)
    concepts, _, _ = _index(reg)
    print(f"{len(reg['concepts'])} concepts · {len(reg['names'])} names · "
          f"{len(reg['relationships'])} relationships · {len(reg['vouchers'])} vouchers")
    for c in reg["concepts"]:
        if c["kind"] != "complex":
            continue
        mem = members(reg, c["id"])
        unv = sorted(set(members(reg, c["id"], usable_only=False)) - set(mem))
        print(f"\n{c['id']}  {display_name(reg, c['id'])}  [{c['status']}]")
        for m in mem:
            kt = concepts[m].get("key_taxon")
            print(f"   member  {m}  {display_name(reg, m):<34} {'key row: ' + kt if kt else 'not in the key'}")
        for m in unv:
            print(f"   ?       {m}  {display_name(reg, m):<34} unverified — expert review, not used")
    print("\nvouchers:")
    for v in reg["vouchers"]:
        r = resolve_voucher(reg, v["id"])
        print(f"   {v['id']:<10} -> {r['name']}  ({r['level']})")
    if errs:
        print("\nPROBLEMS:")
        for e in errs:
            print("  ", e)
        sys.exit(1)
    print("\nregistry is valid")


if __name__ == "__main__":
    main()
