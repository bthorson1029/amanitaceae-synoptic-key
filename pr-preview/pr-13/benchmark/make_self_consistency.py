#!/usr/bin/env python3
"""Generate benchmark/cases/self_consistency_v0.json from data/matrix.json.

ENGINE SELF-CONSISTENCY CHECK — NOT AN ACCURACY MEASURE.

Each case is one key taxon "observed" exactly as its own source description is
coded in the matrix. Feeding a taxon's description back to the engine that was
built from it is circular: it cannot tell us how the key performs on real
collections. What it does tell us:

  * whether a taxon can survive strict filtering on its own data (it must);
  * whether the editorial section profiles rank a taxon's own section first
    when given that taxon's own characters (a ranking-logic / profile check);
  * how much the ranking leans on the base and the annulus (masking runs);
  * how the interface behaves when the true taxon is absent from the key
    (leave-one-out cases, flagged ``simulated_out_of_scope``).

Real accuracy needs blind-scored, DNA-supported vouchers; see REVIEW_PROTOCOL.md.

    python3 benchmark/make_self_consistency.py
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "benchmark", "cases", "self_consistency_v0.json")


def load(name, key=None):
    obj = json.load(open(os.path.join(ROOT, "data", name), encoding="utf-8"))
    return obj[key] if key else obj


def observation(char, cell):
    """Turn a coded matrix cell into the selection the user would make."""
    v = cell["value"]
    if char["type"] == "num":
        return {"min": v["min"], "max": v["max"]}
    if char["type"] == "bool":
        return [str(v).lower()]
    return list(v) if isinstance(v, list) else [v]


def main():
    chars = load("characters.json", "characters")
    taxa = load("taxa.json", "taxa")
    matrix = load("matrix.json")
    # Characters a user could observe. Derived ranks (subgenus, section) are the
    # answer, not the question; display-only characters never filter.
    usable = [c for c in chars if c["tier"] != "derived" and not c.get("display_only")]

    cases = []
    for t in taxa:
        cells = matrix.get(t["id"], {})
        obs = {c["id"]: observation(c, cells[c["id"]]) for c in usable if c["id"] in cells}
        base = {
            "collection_group": t["id"],
            "source": "data/matrix.json (circular: the taxon's own coded description)",
            "condition": "description-derived",
            "observations": obs,
            "observation_status": {k: "observed" for k in obs},
        }
        cases.append({"case_id": f"sc-{t['id']}", **base,
                      "reference": {"taxon_id": t["id"], "name": t["name"],
                                    "section": t.get("section"), "finest_rank": "species",
                                    "in_key": True}})
        # Leave-one-out: the same observations with the true taxon withheld from
        # the candidate pool, to see whether the UI then implies a definitive ID.
        cases.append({"case_id": f"loo-{t['id']}", **base,
                      "simulated_out_of_scope": True, "withhold_taxa": [t["id"]],
                      "reference": {"taxon_id": None, "name": t["name"],
                                    "section": t.get("section"), "finest_rank": "species",
                                    "in_key": False}})

    doc = {
        "dataset_version": "self_consistency_v0",
        "kind": "engine-self-consistency",
        "warning": "Circular: observations are the reference taxon's own coded description. "
                   "Not an accuracy measure.",
        "cases": cases,
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"Wrote {OUT}  ({len(cases)} cases from {len(taxa)} taxa)")


if __name__ == "__main__":
    main()
