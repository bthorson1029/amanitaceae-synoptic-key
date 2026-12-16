#!/usr/bin/env python3
"""Validation report for blind-scored vouchers, with 95% uncertainty intervals.

    python3 benchmark/report_vouchers.py benchmark/results/vouchers_v1_<date>_dev.json \
        --cases benchmark/cases/vouchers_v1.json \
        [--failure-reviews benchmark/results/vouchers_v1_failure_reviews.csv] \
        [--include-heldout] [--out benchmark/results/VALIDATION_vouchers_v1.md]

Reads the JSON that ``run_benchmark.py`` writes for a blind-reviewed voucher case file
and the case file itself (both versioned), so a second contributor can rebuild the same
report from the same inputs. Nothing here invents or imputes a score: a metric with no
eligible case is shown as "—".

Rules
* The unit is one collection (one case); duplicate observations were merged at ingest.
* **Confirmed** references (a person checked the sequence, ``reference.confirmed``) are
  reported first. Provisional references are reported separately and never mixed in.
* Species-level metrics use only references whose finest defensible rank is species.
  Complex-only references count for section placement but not species scoring.
* Held-out cases are excluded unless ``--include-heldout`` is given, and then reported
  in their own column. Every held-out run must also be logged in the comparison report.
* Proportions carry Wilson 95% intervals. Groups with n < 5 are labelled **sparse**.
* Each failure needs a person's review note (data gap, observation ambiguity, ranking
  issue or unresolved cause). The report lists failures still lacking one and writes a
  template next to the report for them.
"""
import argparse
import csv
import hashlib
import json
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stats import distribution, proportion  # noqa: E402

INPUTS = ["field", "full", "field_base_masked", "field_annulus_masked"]
SPARSE = 5
REVIEW_CLASSES = ["data gap", "observation ambiguity", "ranking issue", "unresolved cause"]
FAILURE_COLS = ["case_id", "input", "auto_class", "auto_detail", "review_class", "review_note", "reviewer", "date"]


def sha12(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:12]


def metrics(recs, inp):
    """All headline metrics for one set of records under one input mode."""
    runs = [(rec, rec["runs"][inp]) for rec in recs]
    sec = [r for _, r in runs if r["section_scored"]]
    sp = [r for _, r in runs if r["species_scored"]]
    oos = [r for _, r in runs if r["oos"]]
    inkey = [r for _, r in runs if not r["oos"]]
    m = {
        "n_cases": len(runs),
        "top1": proportion([r["top1"] for r in sec]),
        "top1_tied": proportion([r["top1_tie"] for r in sec]),
        "top3": proportion([r["top3"] for r in sec]),
        "top3_tied": proportion([r["top3_tie"] for r in sec]),
        "retained": proportion([r["retained"] for r in sp]),
        "false_exclusion": proportion([r["eliminated"] for r in sp]),
        "zero_support_retention": proportion([r["zero_support"] for r in sp]),
        "shortlist_in_key": distribution([r.get("n_candidates") for r in inkey]),
        "oos_no_candidate": proportion([r["n_candidates"] == 0 for r in oos]),
        "oos_single_candidate": proportion([r["n_candidates"] == 1 for r in oos]),
        "shortlist_oos": distribution([r["n_candidates"] for r in oos]),
    }
    if inp == "field":
        effs = [rec.get("efficiency") for rec, _ in runs if rec.get("efficiency") is not None]
        m["answers_needed"] = distribution([e for e in effs if e != "never"])
        m["never_leads"] = proportion([e == "never" for e in effs])
    return m


def fmt_p(x):
    if not x or x["p"] is None:
        return "—"
    return f"{100 * x['p']:.0f}% ({x['k']}/{x['n']}; {100 * x['lo']:.0f}–{100 * x['hi']:.0f})"


def fmt_d(x):
    if not x or not x["n"]:
        return "—"
    return f"{x['median']:g} (IQR {x['q1']:g}–{x['q3']:g}; n {x['n']})"


def sparse(n):
    return " **sparse**" if n < SPARSE else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results", help="JSON written by run_benchmark.py")
    ap.add_argument("--cases", required=True, help="the case file that run used")
    ap.add_argument("--failure-reviews", help="CSV of reviewed failures (see FAILURE_COLS)")
    ap.add_argument("--include-heldout", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()

    res = json.load(open(a.results, encoding="utf-8"))
    cases = json.load(open(a.cases, encoding="utf-8"))
    if res["dataset_version"] != cases["dataset_version"]:
        sys.exit("results and case file are from different datasets")
    if cases.get("kind") != "blind-reviewed-vouchers":
        sys.exit("this report is for blind-reviewed voucher cases only (kind=blind-reviewed-vouchers)")
    byid = {c["case_id"]: c for c in cases["cases"]}
    recs = []
    for rec in res["cases"]:
        c = byid.get(rec["case_id"])
        if c is None:
            sys.exit(f"case {rec['case_id']} is in the results but not in the case file")
        rec = dict(rec, split=c.get("split", "dev"), reference=c["reference"])
        recs.append(rec)
    held = [r for r in recs if r["split"] == "heldout"]
    if held and not a.include_heldout:
        recs = [r for r in recs if r["split"] != "heldout"]

    reviews = {}
    if a.failure_reviews and os.path.exists(a.failure_reviews):
        for row in csv.DictReader(open(a.failure_reviews, encoding="utf-8")):
            cls = (row.get("review_class") or "").strip()
            if cls and cls not in REVIEW_CLASSES:
                sys.exit(f"{a.failure_reviews}: {row['case_id']}: review_class must be one of {REVIEW_CLASSES}")
            reviews[(row["case_id"], row["input"], row["auto_class"])] = row

    splits = ["dev"] + (["heldout"] if a.include_heldout and held else [])
    tiers = {"confirmed": lambda r: r["reference"].get("confirmed"),
             "provisional": lambda r: not r["reference"].get("confirmed")}
    out = {"results_file": os.path.basename(a.results), "results_sha256_12": sha12(a.results),
           "cases_file": os.path.basename(a.cases), "cases_sha256_12": sha12(a.cases),
           "dataset_version": res["dataset_version"], "app_build_sha256_12": res.get("build_sha256_12"),
           "git_commit": res.get("git_commit"), "run_date": res.get("run_date"),
           "heldout_included": bool(a.include_heldout and held), "heldout_withheld": 0 if a.include_heldout else len(held),
           "tables": {}}
    for tier, f in tiers.items():
        for sp in splits:
            rs = [r for r in recs if f(r) and r["split"] == sp]
            out["tables"][f"{tier}/{sp}"] = {inp: metrics(rs, inp) for inp in INPUTS}
            for dim, keyf in (("section", lambda r: r["reference"].get("section") or "(none)"),
                              ("condition", lambda r: r.get("condition") or "(unrecorded)")):
                groups = defaultdict(list)
                for r in rs:
                    groups[keyf(r)].append(r)
                out["tables"][f"{tier}/{sp}/by_{dim}"] = {
                    g: {"n": len(v), "sparse": len(v) < SPARSE,
                        **{inp: metrics(v, inp) for inp in ("field", "full")}} for g, v in sorted(groups.items())}

    failures = []
    for r in recs:
        for inp in INPUTS:
            for cls, detail in r["runs"][inp].get("failures", []):
                rv = reviews.get((r["case_id"], inp, cls), {})
                failures.append({"case_id": r["case_id"], "input": inp, "auto_class": cls, "auto_detail": detail,
                                 "review_class": rv.get("review_class", ""), "review_note": rv.get("review_note", ""),
                                 "reviewer": rv.get("reviewer", ""), "date": rv.get("date", "")})
    out["failures"] = failures
    out["failures_unreviewed"] = sum(1 for x in failures if not x["review_class"])

    stem = os.path.splitext(a.out or os.path.join(os.path.dirname(a.results),
                                                   f"VALIDATION_{res['dataset_version']}.md"))[0]
    with open(stem + ".json", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    with open(stem + ".md", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render(out, splits))
    tpl = stem + "_failure_reviews.csv"
    with open(tpl, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, FAILURE_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(failures)
    print(f"Wrote {stem}.md / .json and {os.path.basename(tpl)}; "
          f"{len(failures)} failures, {out['failures_unreviewed']} without a review note")


def render(o, splits):
    L = [f"# Voucher validation — `{o['dataset_version']}`", "",
         "> Results apply only to the evaluated collections below. Intervals are Wilson 95% intervals for a "
         "proportion over collections; they do not cover reviewer, regional or taxonomic sampling bias. "
         f"Groups with n < {SPARSE} are marked **sparse** and should not be quoted on their own.", "",
         "| | |", "|---|---|",
         f"| Results | `{o['results_file']}` sha256 `{o['results_sha256_12']}` |",
         f"| Cases | `{o['cases_file']}` sha256 `{o['cases_sha256_12']}` |",
         f"| App build | sha256 `{o['app_build_sha256_12']}`" + (f", commit `{o['git_commit']}`" if o["git_commit"] else "") + " |",
         f"| Run date | {o['run_date']} |",
         f"| Held-out | " + ("included, reported separately" if o["heldout_included"]
                            else f"not reported ({o['heldout_withheld']} held-out cases withheld)") + " |", "",
         "Reading the cells: `share (k/n; 95% interval)`. *Top-1* and *top-3* count only sole placements; "
         "ties are shown in their own columns and never as wins. *False exclusion* is the reference species "
         "removed by strict filtering. *Zero-support retention* is the reference species kept only because "
         "data are missing. *Shortlist* is the number of species still standing (median, IQR). For taxa "
         "absent from the key, *no candidate* is the desired outcome and *single candidate* looks like a "
         "definitive identification of the wrong species. The harness does not yet score section placement "
         "for taxa absent from the key, so *By section* rows for those collections show only their count.", ""]
    for tier in ("confirmed", "provisional"):
        for sp in splits:
            t = o["tables"][f"{tier}/{sp}"]
            n = t["field"]["n_cases"]
            title = ("Confirmed references" if tier == "confirmed" else
                     "Provisional references (not yet checked against the sequence — do not quote)")
            L += [f"## {title} — {sp} (n = {n}{sparse(n).replace(' **', ', **') if n else ''})", ""]
            if not n:
                L += ["No cases.", ""]
                continue
            L += ["### Section placement (in-key references)", "",
                  "| Input | Top-1 | Top-1 tied | Top-3 | Top-3 tied |", "|---|---|---|---|---|"]
            L += [f"| {i} | {fmt_p(t[i]['top1'])} | {fmt_p(t[i]['top1_tied'])} | {fmt_p(t[i]['top3'])} | "
                  f"{fmt_p(t[i]['top3_tied'])} |" for i in INPUTS]
            L += ["", "### Species (species-rank in-key references)", "",
                  "| Input | Retained | False exclusion | Zero-support retention | Shortlist (in-key) |",
                  "|---|---|---|---|---|"]
            L += [f"| {i} | {fmt_p(t[i]['retained'])} | {fmt_p(t[i]['false_exclusion'])} | "
                  f"{fmt_p(t[i]['zero_support_retention'])} | {fmt_d(t[i]['shortlist_in_key'])} |" for i in INPUTS]
            L += ["", "### Taxa absent from the key", "",
                  "| Input | No candidate | Single candidate | Shortlist |", "|---|---|---|---|"]
            L += [f"| {i} | {fmt_p(t[i]['oos_no_candidate'])} | {fmt_p(t[i]['oos_single_candidate'])} | "
                  f"{fmt_d(t[i]['shortlist_oos'])} |" for i in INPUTS]
            f = t["field"]
            L += ["", f"Answers needed (field input) before the reference section leads alone: "
                      f"{fmt_d(f.get('answers_needed'))}; never leads: {fmt_p(f.get('never_leads'))}.", ""]
            for dim in ("section", "condition"):
                b = o["tables"][f"{tier}/{sp}/by_{dim}"]
                L += [f"### By {dim}", "", "| Group | n | Field top-1 | Field top-3 | Full top-1 | Field false exclusion |",
                      "|---|---|---|---|---|---|"]
                L += [f"| {g} | {x['n']}{sparse(x['n'])} | {fmt_p(x['field']['top1'])} | {fmt_p(x['field']['top3'])} | "
                      f"{fmt_p(x['full']['top1'])} | {fmt_p(x['field']['false_exclusion'])} |" for g, x in b.items()]
                L.append("")
    L += ["## Failures and review notes", "",
          f"{len(o['failures'])} failures; **{o['failures_unreviewed']} still need a person's review note** "
          f"({' / '.join(REVIEW_CLASSES)}). Fill the `_failure_reviews.csv` written beside this report and "
          "pass it back with `--failure-reviews`.", ""]
    if o["failures"]:
        L += ["| Case | Input | Automatic class | Detail | Reviewed class | Note |", "|---|---|---|---|---|---|"]
        L += [f"| {x['case_id']} | {x['input']} | {x['auto_class']} | {x['auto_detail']} | "
              f"{x['review_class'] or '**unreviewed**'} | {x['review_note']} |" for x in o["failures"]]
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    main()
