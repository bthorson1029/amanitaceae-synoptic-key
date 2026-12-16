#!/usr/bin/env python3
"""The pilot audit's review queue: every field cell, in the order a reviewer should take them.

    python3 pipeline/build_review_queue.py [OUT_DIR]

Reads data/ (matrix, taxa, conflicts, characters, sections, reviews, source_passages) and writes

    data/review_queue.json   one item per taxon × field character (240 in the pilot), ordered
    web/review_queue.html    the reviewer's tool: web/review.template.html with the queue inlined
    REVIEW_QUEUE.md          before/after coverage by character and section, and the queue order

Each item puts together what a decision needs: taxon, character, the full source passages and
where they sit in the description, the machine value with its confidence and coder, any flag or
conflict, the decision already recorded (and superseded ones), and a draft decision.

Drafts are suggestions, never decisions. They come from two places:

* ``proposals`` in data/reviews.json: written by hand, with a rationale, the quoted source
  words and references (``by`` names the author, e.g. "Claude (draft, unreviewed)");
* rules here, for the cells nobody wrote a draft for: accept a clean machine reading, confirm
  a cell whose source text is empty. These say ``by: "rule"`` and only point at the passage.

The tool (web/review_queue.html) keeps the reviewer's choices in the browser and exports them in
the data/reviews.json format; pipeline/merge_reviews.py records them. Nothing in this file writes
reviews.json, so a draft cannot become a decision without a person choosing it.

Queue order (the plan's v0.3 item 2):

    1  conflicting cells                    the coder found contradictory or unmappable wording
    2  uncoded cells with source text       the source says something the coder did not code
    3  high-impact exclusions               a coded value that would exclude the taxon on the
                                            answer typical of its own section (sections.json),
                                            a flagged value, or one a hand-written draft questions
    4  remaining coded values
    5  gaps with no source text             nothing to read; confirm and move on

Within a tier, cells that exclude the taxon on more answers come first. Nothing reads the
clock, so two builds from the same inputs are byte-identical (tests/check_build.py).
"""
import html
import json
import os
import sys
from collections import Counter, OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_release  # noqa: E402
import review  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
WEB = os.path.join(ROOT, "web")
PLACEHOLDER = "const QUEUE = /*__QUEUE__*/null;"

TIERS = OrderedDict([
    (1, "Conflicting: the coder found contradictory or unmappable wording"),
    (2, "Uncoded: the source has text here but no value was coded"),
    (3, "High-impact exclusion: a coded value likely to rule the taxon out wrongly"),
    (4, "Remaining coded values"),
    (5, "Gap: the source page has no text for this part of the mushroom"),
])
STATUS_SHORT = {"unreviewed": "open", "accepted": "decided", "corrected": "decided", "rejected": "decided",
                "confirmed-missing": "decided", "deferred": "deferred", "needs-re-review": "re-review"}


def answers(spec):
    if spec["type"] == "bool":
        return [True, False]
    return list(spec["states"])


def excluded_on(spec, cell):
    """The single-state answers that would exclude the taxon, as the engine's cellMatch does."""
    if not cell:
        return []
    v = cell["value"]
    vals = v if isinstance(v, list) else [v]
    return [a for a in answers(spec) if a not in vals]


def _key(v):
    return str(v).lower()


def tier_of(row, spec, excl, profile_states, hand_draft):
    """(tier, reason). ``profile_states``: the states the taxon's section profile expects for this
    character (None when the profile is silent); ``hand_draft``: a draft someone wrote by hand."""
    ms = row["machine_status"]
    n = f"{len(excl)} of {len(answers(spec))}"
    if ms == "conflicting":
        return 1, "conflicting"
    if ms == "missing-not-coded":
        return 2, "source text, nothing coded"
    if ms == "missing-no-source-text":
        return 5, "no source text"
    if ms == "ambiguous":
        return 3, f"flagged: wording did not fit the vocabulary (excludes on {n} answers)"
    if profile_states and {_key(a) for a in excl} >= {_key(a) for a in profile_states}:
        return 3, f"excludes on its own section's typical answer ({', '.join(map(str, profile_states))})"
    if hand_draft:
        verb = "questions" if hand_draft["decision"] != "accept" else "comments on"
        return 3, f"a hand-written draft {verb} this value (excludes on {n} answers)"
    return 4, f"excludes on {n} answers"


def rule_draft(row, locs):
    ms = row["machine_status"]
    if ms in ("documented", "documented-absent"):
        return {"decision": "accept", "by": "rule",
                "note": "The coder read this value cleanly. Check that the passage says what the value "
                        "says and that a field observer would answer the same way.",
                "quote": {"loc": row.get("loc"), "text": (row.get("src") or "").strip("…")}}
    if ms == "missing-no-source-text":
        return {"decision": "confirm-missing", "by": "rule",
                "note": "The source page has no text where this character is read (" + ", ".join(locs) +
                        "). The gap needs a fuller source description, not a correction."}
    return None


def load_all():
    chars = review.load("characters.json", "characters")
    vocab = {c["id"]: c for c in chars}
    taxa = review.load("taxa.json", "taxa")
    matrix = review.load("matrix.json")
    conflicts = review.load("conflicts.json", "conflicts")
    sections = review.load("sections.json")
    reviews = review.load_reviews()
    passages = review.load_passages()
    review.validate(reviews, vocab, {t["id"] for t in taxa})
    validate_proposals(reviews, vocab)
    return chars, vocab, taxa, matrix, conflicts, sections, reviews, passages


def validate_proposals(reviews, vocab):
    """A draft must be one the reviewer could accept as is: same rules as a decision."""
    as_decisions = {"reviews": [dict(p, reviewer=p.get("by", "draft"), date="draft")
                                for p in reviews.get("proposals", [])]}
    try:
        review.validate(as_decisions, vocab, {p["taxon"] for p in reviews.get("proposals", [])})
    except SystemExit as e:
        raise SystemExit(str(e).replace("reviews[", "proposals["))


def queue(chars, vocab, taxa, matrix, conflicts, sections, reviews, passages):
    released, rstatus = review.apply(matrix, reviews, passages)
    fchars = review.field_characters(sections)
    rows = review.audit(matrix, released, rstatus, taxa, conflicts, fchars, reviews.get("proposals", []))
    by_id = {t["id"]: t for t in taxa}
    props = {(p["taxon"], p["character"]): p for p in reviews.get("proposals", [])}
    history = {}
    for h in reviews.get("history", []):
        history.setdefault((h["taxon"], h["character"]), []).append(h)
    sec_order = {s["id"]: i for i, s in enumerate(sections["sections"])}
    profiles = {s["id"]: {t["char"]: t["states"] for t in s.get("traits", [])} for s in sections["sections"]}

    items = []
    for row in rows:
        tid, cid = row["taxon"], row["character"]
        spec = vocab[cid]
        cell = matrix.get(tid, {}).get(cid)
        tp = passages.get(tid, {})
        excl = excluded_on(spec, cell)
        prop = props.get((tid, cid))
        tier, why = tier_of(row, spec, excl, profiles.get(row["section"], {}).get(cid), prop)
        sha = review.source_sha(tp, cid, cell)
        if prop:
            draft = {k: prop[k] for k in ("decision", "value", "note", "by", "quote", "refs",
                                          "depends_on", "alternatives") if k in prop}
            pb = prop.get("basis") or {}
            stale = []
            if review._norm(pb.get("value")) != review._norm(cell["value"] if cell else None):
                stale.append("machine value changed")
            if pb.get("source_sha") and pb["source_sha"] != sha:
                stale.append("source passage changed")
            if stale:
                draft["stale"] = stale
        else:
            draft = rule_draft(row, list(review.READ_FROM.get(cid, ())))
        t = by_id[tid]
        item = OrderedDict([
            ("taxon", tid), ("name", t["name"]), ("section", row["section"]),
            ("source_url", t.get("sourceUrl")), ("character", cid),
            ("tier", tier), ("tier_reason", why), ("excludes_on", excl),
            ("machine_status", row["machine_status"]), ("review_status", row["review_status"]),
            ("machine", {k: cell[k] for k in ("value", "conf", "by", "loc", "flag") if k in cell} if cell else None),
            ("conflicts", row.get("conflicts", [])),
            ("passages", [{"loc": loc, "text": text} for loc, text in review.cell_passages(tp, cid, cell)]),
            ("source_sha", sha),
            ("decision", row.get("review")),
            ("history", history.get((tid, cid), [])),
            ("draft", draft),
        ])
        items.append(item)
    items.sort(key=lambda i: (i["tier"], -len(i["excludes_on"]), sec_order.get(i["section"], 99),
                              i["name"], fchars.index(i["character"])))
    for n, i in enumerate(items, 1):
        i["n"] = n
    return items, rows, released


def coverage(rows, by_char_or_sec):
    """{key: Counter} of review outcomes and usable cells."""
    out = OrderedDict()
    for r in rows:
        k = by_char_or_sec(r)
        c = out.setdefault(k, Counter())
        c["cells"] += 1
        c["usable"] += review.usable(r)
        c["machine_usable"] += r["machine_status"] in ("documented", "documented-absent")
        c[r["review_status"]] += 1
    return out


def projected_rows(chars, vocab, taxa, matrix, conflicts, sections, reviews, passages, items):
    """Audit rows if every open cell took its draft: what review could reach, not what it has."""
    decided = {(r["taxon"], r["character"]) for r in reviews.get("reviews", [])}
    extra = []
    for i in items:
        if (i["taxon"], i["character"]) in decided or not i["draft"]:
            continue
        d = i["draft"]
        extra.append({"taxon": i["taxon"], "character": i["character"], "decision": d["decision"],
                      **({"value": d["value"]} if "value" in d else {}),
                      "basis": {"value": i["machine"]["value"] if i["machine"] else None, "source_sha": i["source_sha"]},
                      "reviewer": "projection", "date": "projection", "note": d.get("note", "")})
    proj = {"reviews": list(reviews.get("reviews", [])) + extra}
    released, rstatus = review.apply(matrix, proj, passages)
    fchars = review.field_characters(sections)
    return review.audit(matrix, released, rstatus, taxa, conflicts, fchars, [])


def report_md(items, rows, proj_rows, vocab, fchars, version):
    n = len(items)
    st = Counter(STATUS_SHORT[i["review_status"]] for i in items)
    tiers = Counter(i["tier"] for i in items)
    drafts = Counter((i["draft"] or {}).get("by", "none") == "rule" for i in items)
    L = [f"# Pilot audit — review queue (dataset {version})", "",
         "Generated by `pipeline/build_review_queue.py`; do not edit by hand. Review in "
         "[`web/review_queue.html`](web/review_queue.html) (the live site serves it next to the key), "
         "export, then record with `python3 pipeline/merge_reviews.py <export.json>`.", "",
         f"**{n} field cells.** Decided {st['decided']}, deferred {st['deferred']}, "
         f"needing re-review {st['re-review']}, open {st['open']}. "
         f"Drafts: {drafts[False]} written by hand with a rationale and source quote, "
         f"{drafts[True]} from rules (accept a clean reading, confirm an empty source).", "",
         "Drafts are suggestions. They change nothing until a reviewer records a decision.", "",
         "## Queue order", "", "| tier | what | cells |", "|---:|---|---:|"]
    for t, label in TIERS.items():
        L.append(f"| {t} | {label} | {tiers[t]} |")

    def table(title, key, keys, label):
        before = coverage(rows, key)
        after = before
        proj = coverage(proj_rows, key)
        L.extend(["", f"## Coverage by {title}", "",
                  "*Before* is the machine reading alone. *After* applies the decisions recorded in "
                  "`data/reviews.json`. *If drafts accepted* applies every open draft too; it is what "
                  "review could reach, not a result. Confirmed values (accepted or corrected), confirmed "
                  "gaps, rejections and deferrals are counted separately.", "",
                  f"| {label} | cells | usable before | usable after | confirmed values | confirmed missing | "
                  "rejected | deferred | re-review | open | usable if drafts accepted |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"])
        tot = Counter()
        totp = Counter()
        for k in keys:
            a, p = after.get(k, Counter()), proj.get(k, Counter())
            tot.update(a)
            totp.update(p)
            L.append(f"| {k} | {a['cells']} | {a['machine_usable']} | {a['usable']} | "
                     f"{a['accepted'] + a['corrected']} | {a['confirmed-missing']} | {a['rejected']} | "
                     f"{a['deferred']} | {a['needs-re-review']} | {a['unreviewed']} | {p['usable']} |")
        L.append(f"| **all** | {tot['cells']} | {tot['machine_usable']} | {tot['usable']} | "
                 f"{tot['accepted'] + tot['corrected']} | {tot['confirmed-missing']} | {tot['rejected']} | "
                 f"{tot['deferred']} | {tot['needs-re-review']} | {tot['unreviewed']} | {totp['usable']} |")

    table("character", lambda r: f"{vocab[r['character']]['label']} (`{r['character']}`)",
          [f"{vocab[c]['label']} (`{c}`)" for c in fchars], "character")
    secs = []
    for r in rows:
        if r["section"] not in secs:
            secs.append(r["section"])
    table("section", lambda r: r["section"], secs, "section")

    L += ["", "## Tiers 1–3 with their drafts", "",
          "| # | tier | taxon | character | machine | draft | depends on |", "|---:|---:|---|---|---|---|---|"]
    for i in items:
        if i["tier"] > 3:
            continue
        d = i["draft"] or {}
        mv = json.dumps(i["machine"]["value"], ensure_ascii=False) if i["machine"] else "—"
        dv = d.get("decision", "—") + (" " + json.dumps(d["value"], ensure_ascii=False) if "value" in d else "")
        if i["review_status"] != "unreviewed":
            dv = f"**{i['review_status']}** (draft was {dv})"
        L.append(f"| {i['n']} | {i['tier']} | *{i['name']}* | `{i['character']}` | {mv.replace('|', '/')} | "
                 f"{dv.replace('|', '/')} | {d.get('depends_on', '').split(' (')[0]} |")
    L.append("")
    return "\n".join(L)


def build(out_dir=None):
    loaded = load_all()
    chars, vocab, taxa, matrix, conflicts, sections, reviews, passages = loaded
    items, rows, _ = queue(*loaded)
    proj = projected_rows(*loaded, items)
    fchars = review.field_characters(sections)
    version = build_release.DATASET_VERSION
    q = OrderedDict([
        ("about", "Generated by pipeline/build_review_queue.py — do not edit. The pilot audit's review "
                  "queue; drafts are suggestions, decisions live in data/reviews.json."),
        ("dataset_version", version),
        ("tiers", [{"tier": t, "label": label} for t, label in TIERS.items()]),
        ("decisions", list(review.DECISIONS)),
        ("characters", {c: {k: vocab[c][k] for k in ("label", "type", "states", "help") if k in vocab[c]}
                        for c in fchars}),
        ("items", items),
    ])
    paths = {
        "queue": os.path.join(out_dir or DATA, "review_queue.json"),
        "html": os.path.join(out_dir or WEB, "review_queue.html"),
        "md": os.path.join(out_dir or ROOT, "REVIEW_QUEUE.md"),
    }
    build_release.dump_json(q, paths["queue"])
    tpl = open(os.path.join(WEB, "review.template.html"), encoding="utf-8").read()
    if tpl.count(PLACEHOLDER) != 1:
        raise SystemExit("web/review.template.html must contain the QUEUE placeholder exactly once")
    page = tpl.replace(PLACEHOLDER, "const QUEUE = " + json.dumps(q, ensure_ascii=False).replace("</", "<\\/") + ";")
    page = page.replace("{{VERSION}}", html.escape(version))
    open(paths["html"], "w", encoding="utf-8", newline="\n").write(page)
    open(paths["md"], "w", encoding="utf-8", newline="\n").write(report_md(items, rows, proj, vocab, fchars, version))
    st = Counter(STATUS_SHORT[i["review_status"]] for i in items)
    print(f"review queue: {len(items)} cells; tiers " +
          ", ".join(f"{t}:{sum(1 for i in items if i['tier'] == t)}" for t in TIERS) +
          f"; decided {st['decided']}, deferred {st['deferred']}, re-review {st['re-review']}, open {st['open']}")
    return q


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else None)
