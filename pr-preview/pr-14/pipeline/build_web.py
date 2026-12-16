#!/usr/bin/env python3
"""Inline data/*.json into web/app.template.html -> web/amanita_key.html.

The result is one self-contained HTML file with no network dependencies: open it
in any browser. The template carries a single placeholder line,

    const DATA = /*__DATA__*/null;

which is replaced with the assembled data object. Key order and serialisation
(json.dumps, ensure_ascii=False, default separators) are fixed so the build is
reproducible byte-for-byte — tests/check_build.py relies on that.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import review  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
WEB = os.path.join(ROOT, "web")
PLACEHOLDER = "const DATA = /*__DATA__*/null;"


def load(name, key=None):
    path = os.path.join(DATA, name)
    if not os.path.exists(path):
        raise SystemExit(f"missing {path} — run the pipeline step that generates it first")
    obj = json.load(open(path, encoding="utf-8"))
    return obj[key] if key else obj


def assemble():
    # Order matters for reproducibility; it is also the order the app documents.
    chars = load("characters.json", "characters")
    taxa = load("taxa.json", "taxa")
    reviews = review.load_reviews()
    review.validate(reviews, {c["id"]: c for c in chars}, {t["id"] for t in taxa})
    # The released matrix: machine coding (extract.py) with reviewer decisions (reviews.json)
    # applied on top, so a rebuild of matrix.json can never drop a correction.
    released, _ = review.apply(load("matrix.json"), reviews, review.load_passages())
    return {
        "characters": chars,
        "taxa": [{k: v for k, v in t.items() if k != "source_fields"} for t in taxa],
        "matrix": released,
        "conflicts": load("conflicts.json", "conflicts"),
        "sections": load("sections.json"),   # editorial priors — see build_sections.py
        "release": load("release.json"),     # version + counts — see build_release.py
        "illustrations": load("illustrations.json"),   # drawn choices — see build_illustrations.py
        "concepts": load("taxon_concepts.json"),  # editorial — see pipeline/concepts.py
    }


def build(out_path=None):
    tpl = open(os.path.join(WEB, "app.template.html"), encoding="utf-8").read()
    if tpl.count(PLACEHOLDER) != 1:
        raise SystemExit("template must contain the DATA placeholder exactly once")
    if not os.path.exists(os.path.join(DATA, "release.json")):
        raise SystemExit("missing data/release.json — run pipeline/build_release.py first")
    data = assemble()
    html = tpl.replace(PLACEHOLDER, "const DATA = " + json.dumps(data, ensure_ascii=False) + ";")
    # Counts quoted in the template's static text come from the same release file as the
    # landing page, so the two cannot disagree.
    for k, v in data["release"]["counts"].items():
        html = html.replace("{{" + k + "}}", str(v))
    out_path = out_path or os.path.join(WEB, "amanita_key.html")
    open(out_path, "w", encoding="utf-8", newline="\n").write(html)
    n_prior = sum(1 for s in data["sections"].get("sections", []) if s.get("status") == "prior")
    print(f"Wrote {out_path}  ({len(html.encode('utf-8'))//1024} KB, "
          f"{len(data['taxa'])} taxa, {n_prior} section profiles)")
    return out_path


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else None)
