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
    return {
        "characters": load("characters.json", "characters"),
        "taxa": load("taxa.json", "taxa"),
        "matrix": load("matrix.json"),
        "conflicts": load("conflicts.json", "conflicts"),
        "sections": load("sections.json"),   # editorial priors — see build_sections.py
        "illustrations": load("illustrations.json"),   # drawn choices — see build_illustrations.py
    }


def build(out_path=None):
    tpl = open(os.path.join(WEB, "app.template.html"), encoding="utf-8").read()
    if tpl.count(PLACEHOLDER) != 1:
        raise SystemExit("template must contain the DATA placeholder exactly once")
    data = assemble()
    html = tpl.replace(PLACEHOLDER, "const DATA = " + json.dumps(data, ensure_ascii=False) + ";")
    out_path = out_path or os.path.join(WEB, "amanita_key.html")
    open(out_path, "w", encoding="utf-8", newline="\n").write(html)
    n_prior = sum(1 for s in data["sections"].get("sections", []) if s.get("status") == "prior")
    print(f"Wrote {out_path}  ({len(html.encode('utf-8'))//1024} KB, "
          f"{len(data['taxa'])} taxa, {n_prior} section profiles)")
    return out_path


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else None)
