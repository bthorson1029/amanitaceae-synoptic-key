#!/usr/bin/env python3
"""Run benchmark cases through the key's own engine and score the results.

The harness drives the BUILT app (web/amanita_key.html) in headless Chromium and
calls the same functions both routes use — evaluate(), bucketBySection() and
rankSections() — so it measures exactly what a user sees, not a re-implementation.
Filtering is forced strict (the "allow 1 mismatch" and "well-described only"
switches are turned off if the page still has them).

Each case is run under four input conditions:

    field                 field-tier characters the case reports
    full                  every non-derived character the case reports
    field_base_masked     field, with the stipe-base characters withheld
    field_annulus_masked  field, with the annulus characters withheld

Masking is SIMULATED and recorded as such; a character a case never reported is
GENUINELY missing and is simply absent from its observations. The two are never
mixed: masking only removes characters the case actually observed.

Scoring follows the plan's table (top-1/top-3 section accuracy, species retention
and false elimination, efficiency, missing-data robustness, out-of-scope
behaviour). See benchmark/README.md for the definitions.

    pip install playwright                      # the Python package; browser below
    PW_CHROMIUM=/path/to/chrome python3 benchmark/run_benchmark.py [cases/*.json] [--split heldout] [--baseline]

With no file arguments every file in benchmark/cases/ is run. Writes
benchmark/results/<dataset>_<date>[_<split>].json and .md; --baseline also
writes benchmark/results/BASELINE.md.
"""
import datetime
import glob
import hashlib
import json
import os
import statistics
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "web" / "amanita_key.html"
RESULTS = ROOT / "benchmark" / "results"

# Characters withheld by the masking conditions (ids from data/characters.json).
BASE_CHARS = ["volva_form", "bulb_form"]
ANNULUS_CHARS = ["annulus_type", "annulus_position"]
CONDITIONS = ["field", "full", "field_base_masked", "field_annulus_masked"]
THIN = 5  # groups with fewer cases than this are flagged as thinly sampled

# One in-page call per case/condition. Tolerant to extra fields on rows/sections.
RUN_JS = """(args)=>{
  for(const id of ['tol','welldesc']){ const el=document.getElementById(id); if(el) el.checked=false; }
  sel = {};
  for(const k in args.obs){ const v=args.obs[k]; sel[k] = Array.isArray(v) ? new Set(v.map(String)) : {...v}; }
  const {act, rows} = evaluate();
  const withheld = new Set(args.withhold||[]);
  const keep = rows.filter(r=>(r.status==='match'||r.status==='kept') && !withheld.has(r.t.id));
  const {bySec} = bucketBySection(keep);
  const scored = rankSections(act, bySec);
  return {
    n_act: act.length,
    rows: rows.map(r=>({id:r.t.id, section:r.t.section||null,
      status: withheld.has(r.t.id) ? 'withheld' : r.status,
      mism: r.mism||0, unk: r.unk||0,
      why: (r.why||[]).map(c=>(c&&c.id)||String(c))})),
    secs: scored.map(x=>({id:x.s.id, status:x.status, net:x.net, support:x.support,
      conflict:x.conflict, n:(bySec.get(x.s.id)||[]).length,
      conflicts:(x.ev||[]).filter(e=>e.kind==='conflict').map(e=>(e.char&&e.char.id)||String(e.char))})),
  };
}"""

META_JS = """()=>({
  chars: CH.map(c=>({id:c.id, tier:c.tier, display_only:!!c.display_only})),
  taxa: TAXA.map(t=>({id:t.id, section:t.section||null, genus:t.genus})),
  sections: SECS.map(s=>s.id),
  simple: SIMPLE.map(q=>q.char),
  sec_rank: (typeof SEC_RANK!=='undefined') ? SEC_RANK : {fits:0,partial:1,unrated:2,atypical:3},
})"""


def launch(pw):
    exe = os.environ.get("PW_CHROMIUM")
    if not exe:
        found = sorted(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome"))
        exe = found[-1] if found else None
    return pw.chromium.launch(**({"executable_path": exe} if exe else {}))


def condition_obs(case, cond, tier):
    """Observations a case contributes under one input condition."""
    obs = case["observations"]
    if cond == "full":
        keep = {k: v for k, v in obs.items() if tier.get(k) not in (None, "derived")}
    else:
        keep = {k: v for k, v in obs.items() if tier.get(k) == "field"}
    masked = []
    if cond == "field_base_masked":
        masked = [k for k in BASE_CHARS if k in keep]
    elif cond == "field_annulus_masked":
        masked = [k for k in ANNULUS_CHARS if k in keep]
    for k in masked:
        keep.pop(k)
    return keep, masked


def sec_key(s, rank):
    return (rank[s["status"]], -s["net"])


def section_position(secs, ref, rank):
    """(strictly_better, tied) for the reference section, or None if unranked."""
    me = next((s for s in secs if s["id"] == ref), None)
    if me is None:
        return None
    k = sec_key(me, rank)
    better = sum(1 for s in secs if sec_key(s, rank) < k)
    tied = sum(1 for s in secs if s["id"] != ref and sec_key(s, rank) == k)
    return better, tied


def sole_leader(secs, rank):
    if not secs:
        return None
    ordered = sorted(secs, key=lambda s: sec_key(s, rank))
    if len(ordered) > 1 and sec_key(ordered[0], rank) == sec_key(ordered[1], rank):
        return None
    if ordered[0]["status"] in ("unrated", "atypical"):
        return None   # nothing supports it — not a lead
    return ordered[0]["id"]


def question_order(meta):
    field = [c["id"] for c in meta["chars"] if c["tier"] == "field" and not c["display_only"]]
    return meta["simple"] + [c for c in field if c not in meta["simple"]]


def score_run(case, out, meta, represented):
    """Per (case, condition) outcome; None fields mean 'not applicable'."""
    ref = case["reference"]
    rank = meta["sec_rank"]
    r = {"section_scored": False, "species_scored": False, "oos": False,
         # shortlist length: species still standing under strict filtering
         "n_candidates": sum(1 for x in out["rows"] if x["status"] in ("match", "kept"))}
    sim_oos = bool(case.get("simulated_out_of_scope"))
    sec = ref.get("section")
    if not sim_oos and ref.get("in_key", True) is not False:
        if sec and sec in represented:
            better, tied = section_position(out["secs"], sec, rank)
            me = next(s for s in out["secs"] if s["id"] == sec)
            r.update(section_scored=True, better=better, tied=tied,
                     ref_section_status=me["status"], ref_section_conflicts=me.get("conflicts", []),
                     top1=better == 0 and tied == 0, top1_tie=better == 0 and tied > 0,
                     top3=better + tied < 3, top3_tie=better < 3 and better + tied >= 3)
        elif sec:
            r["coverage_gap"] = f"section {sec} not represented in the key"
        if ref.get("taxon_id") and ref.get("finest_rank") == "species":
            row = next((x for x in out["rows"] if x["id"] == ref["taxon_id"]), None)
            if row:
                support = out["n_act"] - row["mism"] - row["unk"]
                retained = row["status"] in ("match", "kept")
                r.update(species_scored=True, retained=retained,
                         eliminated=row["status"] == "excluded",
                         zero_support=retained and support == 0,
                         support=support, conflicts=row["why"])
    else:
        cands = [x for x in out["rows"] if x["status"] in ("match", "kept")]
        r.update(oos=True, n_candidates=len(cands),
                 definitive=len(cands) == 1,
                 sole_candidate=cands[0]["id"] if len(cands) == 1 else None)
    return r


def classify(r):
    """Heuristic first-pass failure class. All of these are PROVISIONAL."""
    f = []
    if r.get("coverage_gap"):
        f.append(("coverage", r["coverage_gap"]))
    if r.get("species_scored") and r["eliminated"]:
        f.append(("source data or observation ambiguity",
                  "reference species excluded by conflict on: " + ", ".join(r["conflicts"])))
    if r.get("section_scored") and not r["top1"]:
        if r.get("ref_section_conflicts"):
            f.append(("source data or section profile",
                      "the reference taxon's own coded value contradicts its section's profile on: "
                      + ", ".join(r["ref_section_conflicts"])))
        elif r["ref_section_status"] == "unrated":
            f.append(("coverage", "no observed character touches the reference section's profile "
                                  f"({r['tied']} sections tied)"))
        elif r.get("species_scored") and r["retained"]:
            f.append(("ranking logic",
                      f"reference section not sole first ({r['better']} ranked above, {r['tied']} tied) "
                      "while the reference species survives"))
        elif not r.get("species_scored"):
            f.append(("ranking logic", f"reference section not sole first ({r['better']} above, {r['tied']} tied)"))
    if r.get("oos") and r["definitive"]:
        f.append(("coverage", f"taxon absent from key, yet one candidate remains ({r['sole_candidate']}) — "
                              "interface implies a definitive species"))
    return f


def efficiency(page, case, meta, represented):
    """Answers needed (fixed order, field chars) for the ref section to first lead alone."""
    ref = case["reference"]
    if case.get("simulated_out_of_scope") or ref.get("section") not in represented:
        return None
    rank = meta["sec_rank"]
    obs, n = {}, 0
    for cid in question_order(meta):
        if cid not in case["observations"]:
            continue   # not observed: the user skips it, it costs no answer
        obs[cid] = case["observations"][cid]
        n += 1
        out = page.evaluate(RUN_JS, {"obs": obs, "withhold": case.get("withhold_taxa", [])})
        if sole_leader(out["secs"], rank) == ref["section"]:
            return n
    return "never"


def rate(xs):
    return (sum(xs) / len(xs)) if xs else None


def pct(x):
    return "—" if x is None else f"{100 * x:.0f}%"


def summarise(runs, key):
    """Aggregate metrics for a list of scored runs."""
    sec = [r for r in runs if r["section_scored"]]
    sp = [r for r in runs if r["species_scored"]]
    oos = [r for r in runs if r["oos"]]
    return {
        "n_section": len(sec),
        "top1": rate([r["top1"] for r in sec]), "top1_tie": rate([r["top1_tie"] for r in sec]),
        "top3": rate([r["top3"] for r in sec]), "top3_tie": rate([r["top3_tie"] for r in sec]),
        "n_species": len(sp),
        "retained": rate([r["retained"] for r in sp]),
        "eliminated": rate([r["eliminated"] for r in sp]),
        "zero_support": rate([r["zero_support"] for r in sp]),
        "n_oos": len(oos),
        "definitive": rate([r["definitive"] for r in oos]),
    }


def main():
    from playwright.sync_api import sync_playwright

    import argparse
    ap = argparse.ArgumentParser(description="Score benchmark cases against the built app.")
    ap.add_argument("files", nargs="*", help="case files (default: every benchmark/cases/*.json)")
    ap.add_argument("--split", choices=["dev", "heldout", "all"], default="all",
                    help="run only cases in this split (cases without one count as dev)")
    ap.add_argument("--baseline", action="store_true",
                    help="also write the report to benchmark/results/BASELINE.md")
    args = ap.parse_args()
    files = args.files or sorted(glob.glob(str(ROOT / "benchmark" / "cases" / "*.json")))
    build_hash = hashlib.sha256(APP.read_bytes()).hexdigest()[:12]
    try:
        commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                                capture_output=True, text=True).stdout.strip() or None
    except OSError:
        commit = None
    today = datetime.date.today().isoformat()
    RESULTS.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        browser = launch(pw)
        page = browser.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(APP.as_uri())
        meta = page.evaluate(META_JS)
        tier = {c["id"]: c["tier"] for c in meta["chars"] if not c["display_only"]}
        represented = {s for s in meta["sections"]
                       if any(t["section"] == s for t in meta["taxa"])}

        for path in files:
            doc = json.load(open(path, encoding="utf-8"))
            dataset = doc["dataset_version"]
            records = []
            cases = [c for c in doc["cases"]
                     if args.split == "all" or c.get("split", "dev") == args.split]
            for case in cases:
                rec = {"case_id": case["case_id"], "collection_group": case.get("collection_group"),
                       "reference": case["reference"], "condition": case.get("condition"),
                       "split": case.get("split"),
                       "simulated_out_of_scope": bool(case.get("simulated_out_of_scope")),
                       "runs": {}}
                for cond in CONDITIONS:
                    obs, masked = condition_obs(case, cond, tier)
                    out = page.evaluate(RUN_JS, {"obs": obs, "withhold": case.get("withhold_taxa", [])})
                    r = score_run(case, out, meta, represented)
                    r.update(n_inputs=len(obs), simulated_mask=masked,
                             top_sections=[s["id"] for s in out["secs"][:3]])
                    r["failures"] = classify(r)
                    rec["runs"][cond] = r
                rec["efficiency"] = efficiency(page, case, meta, represented)
                records.append(rec)
            report = build_report(doc, records, meta, build_hash, commit, today, errs)
            stem = f"{dataset}_{today}" + ("" if args.split == "all" else f"_{args.split}")
            with open(RESULTS / f"{stem}.json", "w", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(report["json"], ensure_ascii=False, indent=1) + "\n")
            for name in [f"{stem}.md"] + (["BASELINE.md"] if args.baseline else []):
                with open(RESULTS / name, "w", encoding="utf-8", newline="\n") as f:
                    f.write(report["md"])
            print(report["headline"])
            print(f"Wrote benchmark/results/{stem}.json and .md" + (" (+ BASELINE.md)" if args.baseline else ""))
        browser.close()
    if errs:
        print("PAGE ERRORS:", *errs, sep="\n  ")
        sys.exit(1)


def build_report(doc, records, meta, build_hash, commit, today, errs):
    dataset = doc["dataset_version"]
    by_cond = {c: [rec["runs"][c] for rec in records] for c in CONDITIONS}
    summary = {c: summarise(by_cond[c], c) for c in CONDITIONS}

    # Breakdown by reference section and by specimen condition (field + full inputs).
    breakdown = {}
    for dim, keyf in (("section", lambda rec: rec["reference"].get("section") or "(none)"),
                      ("specimen_condition", lambda rec: rec.get("condition") or "(unrecorded)")):
        groups = defaultdict(list)
        for rec in records:
            if not rec["simulated_out_of_scope"]:
                groups[keyf(rec)].append(rec)
        breakdown[dim] = {g: {"n": len(rs), "thin": len(rs) < THIN,
                              **{c: summarise([x["runs"][c] for x in rs], c) for c in ("field", "full")}}
                          for g, rs in sorted(groups.items())}

    # Missing-data robustness: same cases, masked vs unmasked field inputs.
    robust = {}
    for masked in ("field_base_masked", "field_annulus_masked"):
        changed = []
        for rec in records:
            a, b = rec["runs"]["field"], rec["runs"][masked]
            if a["section_scored"] and a["top1"] != b["top1"]:
                changed.append({"case_id": rec["case_id"], "field_top1": a["top1"],
                                "masked_top1": b["top1"], "masked_chars": b["simulated_mask"]})
        sa, sb = summary["field"], summary[masked]
        robust[masked] = {
            "delta_top1": None if sa["top1"] is None else sb["top1"] - sa["top1"],
            "delta_top3": None if sa["top3"] is None else sb["top3"] - sa["top3"],
            "delta_retained": None if sa["retained"] is None else sb["retained"] - sa["retained"],
            "cases_with_mask_applied": sum(1 for rec in records if rec["runs"][masked]["simulated_mask"]
                                           and not rec["simulated_out_of_scope"]),
            "changed_top1": changed,
        }

    effs = [rec["efficiency"] for rec in records if rec["efficiency"] is not None]
    reached = [e for e in effs if e != "never"]
    eff = {"n": len(effs), "median_answers": statistics.median(reached) if reached else None,
           "never_reached": [rec["case_id"] for rec in records if rec["efficiency"] == "never"]}

    failures = [{"case_id": rec["case_id"], "input": c, "class": cls, "detail": d, "provisional": True}
                for rec in records for c in CONDITIONS for cls, d in rec["runs"][c]["failures"]]

    js = {"dataset_version": dataset, "kind": doc.get("kind"), "run_date": today,
          "build_sha256_12": build_hash, "git_commit": commit,
          "n_cases": len(records), "conditions": CONDITIONS,
          "masks": {"field_base_masked": BASE_CHARS, "field_annulus_masked": ANNULUS_CHARS},
          "question_order": question_order(meta), "summary": summary, "breakdown": breakdown,
          "robustness": robust, "efficiency": eff, "failures": failures,
          "page_errors": errs, "cases": records}

    s = summary
    headline = (f"{dataset}: field top-1 {pct(s['field']['top1'])} (tied {pct(s['field']['top1_tie'])}), "
                f"top-3 {pct(s['field']['top3'])}; full top-1 {pct(s['full']['top1'])}; "
                f"retention {pct(s['field']['retained'])}; median answers {eff['median_answers']} "
                f"({len(eff['never_reached'])} of {eff['n']} never lead); "
                f"out-of-scope definitive {pct(s['field']['definitive'])} of {s['field']['n_oos']}")

    circular = doc.get("kind") == "engine-self-consistency"
    L = [f"# Benchmark baseline — `{dataset}`", ""]
    if circular:
        L += ["> **This is an engine self-consistency check, not an accuracy measure.** Every case is a "
              "key taxon described by its own coded source description, so the result is circular. It "
              "tests whether the engine and the editorial section profiles agree with the matrix, and how "
              "much the ranking depends on the base and the annulus. Accuracy needs blind-scored, "
              "DNA-supported vouchers (see `benchmark/REVIEW_PROTOCOL.md`).", "",
              "Where a description codes several states for one character, the case selects all of them, "
              "as a user unsure between states would. That can earn support from more than one section.", ""]
    L += ["**Performance claims are limited to the evaluated sample below.** "
          "Failure classes are heuristic first passes and are provisional until a person reviews them.", "",
          "| | |", "|---|---|",
          f"| Dataset version | `{dataset}` |",
          f"| App build | `web/amanita_key.html` sha256 `{build_hash}`" + (f", commit `{commit}`" if commit else "") + " |",
          f"| Run date | {today} |",
          f"| Cases | {len(records)} ({sum(1 for r in records if not r['simulated_out_of_scope'])} in-key, "
          f"{sum(1 for r in records if r['simulated_out_of_scope'])} simulated out-of-scope by leave-one-out) |",
          f"| Filtering | strict (no mismatch tolerance), all taxa (no completeness filter) |",
          f"| Base mask | {', '.join(BASE_CHARS)} |",
          f"| Annulus mask | {', '.join(ANNULUS_CHARS)} |",
          f"| Efficiency question order | {', '.join(question_order(meta))} |", "",
          "## Scoring rules", "",
          "- **Top-1 / top-3 section**: among cases whose reference section is known and represented "
          "(has at least one key taxon), the reference section ranked first / within three by "
          "(fit status, net score). Ties on that key are counted separately, never as wins.",
          "- **Retention / false elimination**: among in-key references identified to species, the reference "
          "species survives strict filtering / is excluded. *Zero support* = survives with no documented "
          "matching character (kept only because data are missing).",
          "- **Efficiency**: answers needed, in the fixed order above and skipping characters the case did "
          "not observe, before the reference section first leads alone with a fit or partial status.",
          "- **Robustness**: change in the same cases' metrics when base or annulus characters are withheld "
          "(simulated; genuinely missing observations are never counted as masked).",
          "- **Out-of-scope**: for cases whose taxon is absent from the key, the share where exactly one "
          "candidate species remains, i.e. the interface implies a definitive identification.", "",
          "## Results by input", "",
          "| Input | n section | Top-1 | Top-1 tied | Top-3 | Top-3 tied | n species | Retained | False elim. | Zero-support survivors | n out-of-scope | Definitive ID |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in CONDITIONS:
        x = s[c]
        L.append(f"| {c} | {x['n_section']} | {pct(x['top1'])} | {pct(x['top1_tie'])} | {pct(x['top3'])} | "
                 f"{pct(x['top3_tie'])} | {x['n_species']} | {pct(x['retained'])} | {pct(x['eliminated'])} | "
                 f"{pct(x['zero_support'])} | {x['n_oos']} | {pct(x['definitive'])} |")
    L += ["", "## Missing-data robustness (vs. field input)", "",
          "| Mask | cases with a masked trait | Δ top-1 | Δ top-3 | Δ retention | top-1 changed |", "|---|---|---|---|---|---|"]
    for m, x in robust.items():
        d = lambda v: "—" if v is None else f"{100 * v:+.0f} pts"
        L.append(f"| {m} | {x['cases_with_mask_applied']} | {d(x['delta_top1'])} | {d(x['delta_top3'])} | "
                 f"{d(x['delta_retained'])} | {', '.join(c['case_id'] for c in x['changed_top1']) or '—'} |")
    L += ["", "## Efficiency", "",
          f"Median answers to a sole correct section lead: **{eff['median_answers']}**, over the "
          f"{eff['n'] - len(eff['never_reached'])} of {eff['n']} cases that reach one. "
          f"Never reached ({len(eff['never_reached'])}): {', '.join(eff['never_reached']) or 'none'}.", ""]
    for dim, title in (("section", "By reference section"), ("specimen_condition", "By specimen condition")):
        L += [f"## {title}", "", "| Group | n | thin | Field top-1 | Field top-3 | Full top-1 | Field retained |",
              "|---|---|---|---|---|---|---|"]
        for g, x in breakdown[dim].items():
            L.append(f"| {g} | {x['n']} | {'**thin**' if x['thin'] else ''} | {pct(x['field']['top1'])} | "
                     f"{pct(x['field']['top3'])} | {pct(x['full']['top1'])} | {pct(x['field']['retained'])} |")
        L.append("")
    thin = [g for g, x in breakdown["section"].items() if x["thin"]]
    L += [f"Thinly sampled (n < {THIN}): {', '.join(thin) or 'none'}.", "",
          "## Failures (provisional classification)", ""]
    if failures:
        L += ["| Case | Input | Class | Detail |", "|---|---|---|---|"]
        L += [f"| {f['case_id']} | {f['input']} | {f['class']} | {f['detail']} |" for f in failures]
    else:
        L.append("None.")
    if errs:
        L += ["", "## Page errors", ""] + [f"- `{e}`" for e in errs]
    L.append("")
    return {"json": js, "md": "\n".join(L), "headline": headline}


if __name__ == "__main__":
    main()
