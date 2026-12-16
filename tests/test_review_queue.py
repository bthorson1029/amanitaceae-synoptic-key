#!/usr/bin/env python3
"""Acceptance checks for the pilot audit (plan v0.3 item 2), on the real pilot data.

    python3 tests/test_review_queue.py

Works on a throwaway copy of data/, pipeline/ and web/, so the repository is never touched:

1. record decisions the way the reviewer does (an export from the queue, merged with
   pipeline/merge_reviews.py), then rebuild twice from the same inputs: the released values,
   the audit and the queue must be byte-identical;
2. change one source passage (as a re-crawl would) and rebuild: exactly the decisions read
   from that passage go back to needs-re-review, and nothing else changes status;
3. merging the same export again changes nothing; a changed decision supersedes the old one,
   which is kept in ``history``.
"""
import filecmp
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAILED = []


def check(cond, msg):
    print(f"  {'ok  ' if cond else 'FAIL'}  {msg}")
    if not cond:
        FAILED.append(msg)


def run(work, script, *args):
    return subprocess.run([sys.executable, os.path.join(work, "pipeline", script), *args],
                          check=True, capture_output=True, text=True).stdout


def build(work, out):
    os.makedirs(out)
    run(work, "build_release.py", out)
    run(work, "build_review_queue.py", out)
    run(work, "build_web.py", os.path.join(out, "amanita_key.html"))


def items(path):
    return {(i["taxon"], i["character"]): i for i in json.load(open(path, encoding="utf-8"))["items"]}


def export_from_queue(queue_path, pick):
    """What web/review_queue.html exports when the reviewer takes the draft on cells ``pick``."""
    out = []
    for i in json.load(open(queue_path, encoding="utf-8"))["items"]:
        if not pick(i) or not i["draft"]:
            continue
        d = i["draft"]
        r = {"taxon": i["taxon"], "character": i["character"], "decision": d["decision"]}
        if "value" in d:
            r["value"] = d["value"]
        r.update({"basis": {"value": i["machine"]["value"] if i["machine"] else None, "source_sha": i["source_sha"]},
                  "reviewer": "test-reviewer", "date": "2026-12-16", "note": d.get("note") or "ok",
                  "from_draft": d.get("by", "draft")})
        out.append(r)
    return {"reviews": out}


def main():
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "repo")
        for d in ("data", "pipeline", "web"):
            shutil.copytree(os.path.join(ROOT, d), os.path.join(work, d),
                            ignore=shutil.ignore_patterns("__pycache__"))
        for f in ("index.html",):
            shutil.copy(os.path.join(ROOT, f), work)

        # --- record decisions: every tier 1-3 draft, as the reviewer would ------------------
        exp = export_from_queue(os.path.join(work, "data", "review_queue.json"), lambda i: i["tier"] <= 3)
        exp_path = os.path.join(tmp, "export.json")
        json.dump(exp, open(exp_path, "w"), indent=1)
        out = run(work, "merge_reviews.py", exp_path)
        check(f"added {len(exp['reviews'])}" in out, f"merge records {len(exp['reviews'])} decisions ({out.strip().splitlines()[0]})")
        rv = json.load(open(os.path.join(work, "data", "reviews.json"), encoding="utf-8"))
        check(not [p for p in rv["proposals"] if (p["taxon"], p["character"]) in
                   {(r["taxon"], r["character"]) for r in exp["reviews"]}], "answered drafts leave the proposals list")

        # --- 1. rebuild twice, compare ------------------------------------------------------
        a, b = os.path.join(tmp, "a"), os.path.join(tmp, "b")
        build(work, a)
        build(work, b)
        names = sorted(os.listdir(a))
        same = [n for n in names if filecmp.cmp(os.path.join(a, n), os.path.join(b, n), shallow=False)]
        check(same == names, f"two rebuilds from the same inputs are byte-identical ({len(same)}/{len(names)} files)")
        qa = items(os.path.join(a, "review_queue.json"))
        decided = [k for k, i in qa.items() if i["review_status"] not in ("unreviewed",)]
        check(len(decided) == len(exp["reviews"]), f"{len(decided)} cells carry a recorded decision")
        check(all(qa[k]["review_status"] != "needs-re-review" for k in decided), "no decision is stale right after recording")
        aud = json.load(open(os.path.join(a, "field_audit.json"), encoding="utf-8"))["rows"]
        corrected = [r for r in aud if r["review_status"] == "corrected"]
        check(corrected and all(r["value"] == r["review"]["value"] for r in corrected),
              f"released values equal the reviewer's corrections ({len(corrected)} corrected cells)")

        # --- 2. change one source passage ---------------------------------------------------
        target = next(k for k in decided if qa[k]["passages"])
        loc = qa[target]["passages"][0]["loc"]
        sp_path = os.path.join(work, "data", "source_passages.json")
        sp = json.load(open(sp_path, encoding="utf-8"))
        sp["passages"][target[0]][loc] += " [edited upstream]"
        json.dump(sp, open(sp_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        c = os.path.join(tmp, "c")
        build(work, c)
        qc = items(os.path.join(c, "review_queue.json"))
        flagged = {k for k, i in qc.items() if i["review_status"] == "needs-re-review"}
        expect = {k for k in decided if k[0] == target[0] and any(p["loc"] == loc for p in qa[k]["passages"])}
        check(target in flagged, f"editing {target[0]} › {loc} flags {target[1]} for renewed review")
        check(flagged == expect, f"only decisions read from that passage are flagged ({len(flagged)} cell(s))")
        check(all("source passage changed" in (qc[k]["decision"] or {}).get("stale", []) for k in flagged),
              "the flag says why")

        # --- 3. merge again / supersede -------------------------------------------------------
        out = run(work, "merge_reviews.py", exp_path)
        check("added 0, replaced 0" in out, f"merging the same export again changes nothing ({out.strip().splitlines()[0]})")
        changed = json.loads(json.dumps(exp))
        changed["reviews"] = [dict(changed["reviews"][0], decision="defer", note="second thoughts", date="2026-12-17")]
        changed["reviews"][0].pop("value", None)
        json.dump(changed, open(exp_path, "w"), indent=1)
        run(work, "merge_reviews.py", exp_path)
        rv = json.load(open(os.path.join(work, "data", "reviews.json"), encoding="utf-8"))
        check(len(rv.get("history", [])) == 1 and rv["history"][0]["decision"] == exp["reviews"][0]["decision"],
              "a changed decision supersedes the old one, which moves to history")

    print("all review-queue checks pass" if not FAILED else f"{len(FAILED)} check(s) failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
