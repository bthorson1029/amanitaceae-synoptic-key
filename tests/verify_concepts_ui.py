"""Headless checks for provisional names and complex-level results in the app.

    python3 tests/verify_concepts_ui.py      # exits 1 on any failure or page error

* the app's complexGroups() agrees with pipeline/concepts.py key_result() on every taxon;
* with Caesareae leading, both routes show the same complex-level result for
  A. jacksonii and name the members this dataset does not code;
* the jacksonii card carries the complex badge and the drawer lists its names and sources.
"""
import os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import concepts as C  # noqa: E402

APP = (ROOT / "web" / "amanita_key.html").as_uri()
SET = """(o)=>{ sel={}; for(const k in o) sel[k]=new Set(o[k]); render(); }"""
# Ring + short-striate red/orange cap keeps A. jacksonii in play. (The classic
# sac + deeply grooved margin currently EXCLUDES it: its matrix row codes the volva
# as "limbate collar" — read from "limbus internus" — and the striation as short.
# That is a field-data audit issue, not a concepts issue.)
CAES = {"annulus_type": ["membranous skirt"], "pileus_striation": ["short-striate"],
        "pileus_color": ["red", "orange"]}
fails = []


def check(ok, what):
    print(f"  {'ok  ' if ok else 'FAIL'}  {what}")
    if not ok:
        fails.append(what)


with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(APP)

    ids = p.evaluate("()=>TAXA.map(t=>t.id)")
    js = p.evaluate("(ids)=>complexGroups(ids)", ids)
    reg = C.load()
    groups, plain = C.key_result(reg, ids)
    check(sorted(js["plain"]) == sorted(plain)
          and {g["cx"]: sorted(g["taxa"]) for g in js["groups"]}
          == {g["complex"]: sorted(g["candidates"]) for g in groups},
          "app and pipeline agree on complex grouping for all taxa")

    p.evaluate("()=>switchTab('key')")
    p.evaluate(SET, CAES)
    key = p.evaluate("""()=>[...document.querySelectorAll('#sections .cxnote')].map(n=>n.innerText)""")
    check(len(key) == 1 and "Amanita jacksonii s.l." in key[0] and "sp-T31" in key[0]
          and "sp-S10" in key[0], "full key: complex-level result names the uncoded members")
    badge = p.evaluate("""()=>[...document.querySelectorAll('#sections .card')]
        .filter(c=>c.querySelector('h4').textContent==='Amanita jacksonii')
        .map(c=>c.querySelector('.badge.tcx')?.textContent)""")
    check(badge == ["in Amanita jacksonii s.l."], f"jacksonii card badge: {badge}")

    p.evaluate("()=>switchTab('simple')")
    simple = p.evaluate("""()=>[...document.querySelectorAll('#sanswer .cxnote h4')].map(n=>n.innerText)""")
    check(simple == ["Result stops at the complex: Amanita jacksonii s.l."],
          f"simple route shows the same complex result: {simple}")

    p.evaluate("()=>openDrawer(TAXA.find(t=>t.id==='amanita_jacksonii'),[])")
    dr = p.evaluate("()=>document.querySelector('#drawerbody .concepts')?.innerText||''")
    check("TC-0002" in dr and "Amanita tullossii" in dr and "narrower concept" in dr,
          "drawer lists the concept, its synonyms and the narrower 2026 concept")

    p.evaluate("()=>openDrawer(TAXA.find(t=>t.id==='amanita_caesarea'),[])")
    check(p.evaluate("()=>!document.querySelector('#drawerbody .concepts')"),
          "taxa without a registered concept show no concept panel")
    check(not errs, f"no page errors {errs}")
    b.close()

print(f"\n{'all checks passed' if not fails else str(len(fails)) + ' failed'}")
sys.exit(1 if fails else 0)
