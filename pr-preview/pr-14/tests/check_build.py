#!/usr/bin/env python3
"""Fail if the committed build is out of sync with its sources.

Regenerates data/sections.json, data/illustrations.json, web/amanita_key.html, the release files and
the review queue into a temp directory
and byte-compares them with the committed copies. Run before every commit that
touches data/, pipeline/ or web/app.template.html:

    python3 tests/check_build.py
"""
import filecmp
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def run(script, out):
    subprocess.run([sys.executable, os.path.join(ROOT, "pipeline", script), out],
                   check=True, stdout=subprocess.DEVNULL)

with tempfile.TemporaryDirectory() as tmp:
    checks = [
        ("build_sections.py", "data/sections.json"),
        ("build_illustrations.py", "data/illustrations.json"),
        ("build_web.py", "web/amanita_key.html"),
    ]
    bad = []
    for script, rel in checks:
        out = os.path.join(tmp, os.path.basename(rel))
        run(script, out)
        same = filecmp.cmp(out, os.path.join(ROOT, rel), shallow=False)
        print(f"  {'ok  ' if same else 'STALE'} {rel}  <- pipeline/{script}")
        if not same:
            bad.append(rel)
    # build_release.py writes four files into a directory
    rel_dir = os.path.join(tmp, "release")
    os.mkdir(rel_dir)
    run("build_release.py", rel_dir)
    for name, rel in (("release.json", "data/release.json"), ("field_audit.json", "data/field_audit.json"),
                      ("FIELD_COVERAGE.md", "FIELD_COVERAGE.md"), ("index.html", "index.html")):
        same = filecmp.cmp(os.path.join(rel_dir, name), os.path.join(ROOT, rel), shallow=False)
        print(f"  {'ok  ' if same else 'STALE'} {rel}  <- pipeline/build_release.py")
        if not same:
            bad.append(rel)
    # build_review_queue.py writes three files into a directory
    q_dir = os.path.join(tmp, "queue")
    os.mkdir(q_dir)
    run("build_review_queue.py", q_dir)
    for name, rel in (("review_queue.json", "data/review_queue.json"), ("review_queue.html", "web/review_queue.html"),
                      ("REVIEW_QUEUE.md", "REVIEW_QUEUE.md")):
        same = filecmp.cmp(os.path.join(q_dir, name), os.path.join(ROOT, rel), shallow=False)
        print(f"  {'ok  ' if same else 'STALE'} {rel}  <- pipeline/build_review_queue.py")
        if not same:
            bad.append(rel)
    if bad:
        print("\nRe-run: python3 pipeline/build_sections.py && python3 pipeline/build_illustrations.py"
              " && python3 pipeline/build_release.py && python3 pipeline/build_review_queue.py"
              " && python3 pipeline/build_web.py")
        sys.exit(1)
    print("build is in sync with its sources")
