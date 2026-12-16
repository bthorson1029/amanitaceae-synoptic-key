#!/usr/bin/env python3
"""Record decisions exported from the review queue into data/reviews.json.

    python3 pipeline/merge_reviews.py EXPORT.json [--dry-run]

EXPORT.json is the file web/review_queue.html downloads ("Export decisions"). For each cell:

* a new decision is added to ``reviews``;
* a decision that differs from the one already recorded replaces it, and the old one moves to
  ``history`` (so the queue can show what was superseded, and git keeps the full trail);
* the cell's draft, if any, is dropped from ``proposals``: it has been answered.

Everything is validated (pipeline/review.py) before anything is written, so a bad export leaves
reviews.json untouched. Then rebuild: build_release.py, build_review_queue.py, build_web.py.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_release  # noqa: E402
import review  # noqa: E402

KEEP = ("taxon", "character", "decision", "value", "basis", "reviewer", "date", "note", "refs",
        "from_draft", "second_review")


def merge(current, export):
    reviews = list(current.get("reviews", []))
    history = list(current.get("history", []))
    at = {(r["taxon"], r["character"]): n for n, r in enumerate(reviews)}
    added = replaced = same = 0
    answered = set()
    for r in export.get("reviews", []):
        r = {k: r[k] for k in KEEP if k in r}
        k = (r["taxon"], r["character"])
        answered.add(k)
        if k in at:
            old = reviews[at[k]]
            if {x: old.get(x) for x in KEEP if x != "date"} == {x: r.get(x) for x in KEEP if x != "date"}:
                same += 1
                continue
            history.append(old)
            reviews[at[k]] = r
            replaced += 1
        else:
            at[k] = len(reviews)
            reviews.append(r)
            added += 1
    out = dict(current)
    out["reviews"] = reviews
    out["proposals"] = [p for p in current.get("proposals", []) if (p["taxon"], p["character"]) not in answered]
    if history:
        out["history"] = history
    return out, {"added": added, "replaced": replaced, "unchanged": same,
                 "drafts answered": len(current.get("proposals", [])) - len(out["proposals"])}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("export")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    export = json.load(open(a.export, encoding="utf-8"))
    if export.get("dataset_version") not in (None, build_release.DATASET_VERSION):
        print(f"note: exported against dataset {export['dataset_version']}, current is "
              f"{build_release.DATASET_VERSION}; decisions whose basis changed will show as needs-re-review")
    current = review.load_reviews()
    merged, counts = merge(current, export)
    vocab = {c["id"]: c for c in review.load("characters.json", "characters")}
    review.validate(merged, vocab, {t["id"] for t in review.load("taxa.json", "taxa")})
    print(", ".join(f"{k} {v}" for k, v in counts.items()))
    if not a.dry_run:
        build_release.dump_json(merged, os.path.join(review.DATA, "reviews.json"))
        print("wrote data/reviews.json — now run build_release.py, build_review_queue.py and build_web.py")


if __name__ == "__main__":
    main()
