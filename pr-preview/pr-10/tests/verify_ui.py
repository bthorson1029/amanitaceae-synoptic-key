"""Headless UI checks for web/amanita_key.html (both routes).

Exercises the three non-negotiable rules end to end in a real browser:
order-independence (candidate set, section ranking, Simple answer panel),
unknown-never-eliminates (empty stubs stay on the page), and that Simple and
Advanced always agree because they share one engine. Also covers the mode
picker, URL round-tripping, legacy links, the amatoxin banner and the drawer.

    pip install playwright && playwright install chromium
    python3 tests/verify_ui.py            # prints a report; exits 1 on a page error or failed check

Set PW_CHROMIUM to a Chromium binary to use it instead of Playwright's own download.
"""
import os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

APP = (Path(__file__).resolve().parent.parent / "web" / "amanita_key.html").as_uri()

SET = """(o)=>{ sel={}; for(const k in o) sel[k]=new Set(o[k]); openSecs.clear(); render(); }"""
SNAP = """()=>({
  n:+document.getElementById('ncount').textContent,
  lead:document.getElementById('lead').innerText.replace(/\\s+/g,' ').trim().slice(0,180),
  demoted:(document.querySelector('#sections .demotedbox')||{innerText:''}).innerText.replace(/\\s+/g,' ').trim(),
  secs:[...document.querySelectorAll('#sections .sec:not(.demotedbox)')].map(d=>({
    label:d.querySelector('h3').innerText.split('—')[0].trim(),
    cls:d.className.replace('sec ',''),
    n:+d.querySelector('.right div').textContent,
    taxa:[...d.querySelectorAll('.card h4')].map(h=>h.textContent)})),
  excluded:[...document.querySelectorAll('#excluded .card h4')].map(h=>h.textContent),
  tiers:[...document.querySelectorAll('.tierband > .th')].map(t=>t.innerText.replace(/\\s+/g,' ').trim()),
  suggest:document.getElementById('suggest').innerText.replace(/\\s+/g,' ').trim()})"""

def show(title, s):
    print(f"\n=== {title} ===")
    print(f"  candidates: {s['n']}   lead: {s['lead']}")
    for x in s['secs']:
        print(f"  [{x['cls']:<9}] {x['label']:<24} {x['n']}  {', '.join(x['taxa'])}")
    if s.get('demoted'): print("  DEMOTED:", s['demoted'][:220])
    if s['excluded']: print("  excluded:", ", ".join(s['excluded']))
    print("  suggest:", s['suggest'])

with sync_playwright() as pw:
    _exe = os.environ.get("PW_CHROMIUM")
    b = pw.chromium.launch(executable_path=_exe) if _exe else pw.chromium.launch()
    fails = []
    def check(name, ok):
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
        if not ok: fails.append(name)
    p = b.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(APP)

    s = p.evaluate(SNAP); show("no selections", s)
    print("  panel tiers:"); [print("   ", t) for t in s['tiers']]

    p.evaluate(SET, {"pileus_striation":["long-striate/sulcate"],"annulus_type":["absent"]})
    show("ringless + deeply striate margin", p.evaluate(SNAP))

    p.evaluate(SET, {"pileus_striation":["nonstriate"],"volva_form":["saccate membranous"],"annulus_type":["membranous skirt"]})
    show("skirt + sac + smooth margin", p.evaluate(SNAP))
    print("  amatoxin warning shown:", p.evaluate("()=>!!document.querySelector('#sections .danger')"))

    p.evaluate(SET, {"uv_remnants_pileus":["conical/pyramidal warts"],"bulb_form":["fusiform-rooting"]})
    show("pyramidal warts + rooting base", p.evaluate(SNAP))

    print("\n=== unknown-never-eliminates ===")
    r = p.evaluate("""()=>{ sel={pileus_striation:new Set(['nonstriate']),volva_form:new Set(['saccate membranous'])}; render();
      const {rows}=evaluate();
      return {glioderma:rows.find(r=>r.t.name.includes('glioderma')).status,
              vaginata:rows.find(r=>r.t.name.includes('vaginata')).status,
              visible:[...document.querySelectorAll('#sections .card h4')].map(h=>h.textContent)};}""")
    print("  Limacella glioderma (0 coded chars):", r['glioderma'])
    print("  Amanita vaginata (2 coded chars):", r['vaginata'])
    print("  rendered on page:", ", ".join(r['visible']))

    print("\n=== order-independence ===")
    oi = p.evaluate("""()=>{const ids=o=>{sel={};for(const k in o)sel[k]=new Set(o[k]);render();
      return evaluate().rows.filter(r=>r.status!=='excluded'&&r.status!=='hidden').map(r=>r.t.id).sort().join(',');};
      const a=ids({volva_form:['saccate membranous'],pileus_striation:['nonstriate'],annulus_type:['membranous skirt']});
      const b=ids({annulus_type:['membranous skirt'],pileus_striation:['nonstriate'],volva_form:['saccate membranous']});
      const c=ids({pileus_striation:['nonstriate'],annulus_type:['membranous skirt'],volva_form:['saccate membranous']});
      return {same:a===b&&b===c,set:a};}""")
    print("  identical across 3 orderings:", oi['same'], "->", oi['set'])

    print("\n=== section ranking is also order-independent ===")
    so = p.evaluate("""()=>{const rank=o=>{sel={};for(const k in o)sel[k]=new Set(o[k]);render();
      return [...document.querySelectorAll('#sections .sec h3')].map(h=>h.innerText.split('—')[0].trim()).join(' > ');};
      const a=rank({volva_form:['saccate membranous'],pileus_striation:['nonstriate'],annulus_type:['membranous skirt']});
      const b=rank({annulus_type:['membranous skirt'],volva_form:['saccate membranous'],pileus_striation:['nonstriate']});
      return {a,b,same:a===b};}""")
    print("  same:", so['same']); print("  order:", so['a'])

    print("\n=== microscopy toggle ===")
    m = p.evaluate("""()=>{sel={};render();
      const off=document.getElementById('suggest').innerText.replace(/\\s+/g,' ').trim();
      const bandsOff=[...document.querySelectorAll('.tierband > .th')].map(t=>t.innerText.trim().slice(0,1));
      const mi=document.getElementById('micro'); mi.checked=true; mi.onchange();
      const on=document.getElementById('suggest').innerText.replace(/\\s+/g,' ').trim();
      const bandsOn=[...document.querySelectorAll('.tierband > .th')].map(t=>t.innerText.trim().slice(0,1));
      mi.checked=false; mi.onchange();
      return {off,on,bandsOff,bandsOn};}""")
    print("  band arrows  scope off:", " ".join(m['bandsOff']), " scope on:", " ".join(m['bandsOn']))
    print("  suggestion   scope off:", m['off'])
    print("  suggestion   scope on :", m['on'])

    print("\n=== per-taxon drawer still works ===")
    p.evaluate("()=>{sel={};render();}")
    p.evaluate("()=>{document.querySelector('#sections .card').click();}")
    print("  drawer open:", p.evaluate("()=>document.getElementById('drawer').classList.contains('open')"))
    print("  drawer head:", p.evaluate("()=>document.getElementById('drawerbody').innerText.split('\\n').slice(0,2).join(' | ')"))

    print("\n=== MODE PICKER ===")
    p.goto(APP)
    vis = lambda: p.evaluate("()=>['pick','simple','key','qa'].filter(v=>!document.getElementById('view-'+v).classList.contains('hidden')).join(',')")
    print("  on load, visible view:", vis(),
          "| tabs hidden:", p.evaluate("()=>document.getElementById('tabs').classList.contains('hidden')"))
    print("  advanced card character count:", p.evaluate("()=>document.getElementById('pick-nchar').textContent"))
    p.click("#pick-simple")
    print("  after clicking 'Just tell me the group':", vis(),
          "| tabs hidden:", p.evaluate("()=>document.getElementById('tabs').classList.contains('hidden')"))

    print("\n=== SIMPLE MODE — checklist ===")
    q = p.evaluate("""()=>[...document.querySelectorAll('#squestions .qrow')].map(r=>({
      q:r.querySelector('.q').textContent,
      unsureOn:r.querySelector('.state.unsure').classList.contains('on'),
      opts:[...r.querySelectorAll('.state:not(.unsure)')].map(s=>s.textContent)}))""")
    print(f"  {len(q)} questions on one screen, all visible at once")
    for x in q:
        print(f"   [{'not sure' if x['unsureOn'] else 'ANSWERED'}] {x['q']}")
        print(f"        {' | '.join(x['opts'])}")
    print("  progress:", p.evaluate("()=>document.getElementById('s-progress').textContent"))
    print("  answer panel with nothing chosen:",
          p.evaluate("()=>document.getElementById('sanswer').innerText.replace(/\\s+/g,' ').trim().slice(0,120)"))

    print("\n=== SIMPLE MODE — answering by clicking, as a user would ===")
    def pick(prompt_frag, opt_frag):
        p.evaluate("""([qf,of])=>{for(const r of document.querySelectorAll('#squestions .qrow')){
          if(!r.querySelector('.q').textContent.includes(qf)) continue;
          for(const s of r.querySelectorAll('.state:not(.unsure)'))
            if(s.textContent.includes(of)) { s.click(); return; } }}""", [prompt_frag, opt_frag])
    def sanswer():
        return p.evaluate("""()=>({
          kicker:(document.querySelector('#sanswer .bigsec .kicker')||{textContent:''}).textContent,
          head:(document.querySelector('#sanswer .bigsec h2')||{textContent:''}).textContent,
          sci:(document.querySelector('#sanswer .bigsec .sci')||{textContent:''}).textContent,
          danger:(document.querySelector('#sanswer .danger')||{innerText:''}).innerText.replace(/\\s+/g,' ').trim(),
          listhdr:(document.querySelectorAll('#sanswer > div')[1]||{innerText:''}).innerText.replace(/\\s+/g,' ').trim(),
          species:[...document.querySelectorAll('#sanswer .cardgrid .card h4')].map(h=>h.textContent),
          runners:[...document.querySelectorAll('#sanswer .runner')].map(r=>r.innerText.replace(/\\s+/g,' ').trim().slice(0,150)),
          progress:document.getElementById('s-progress').textContent,
          steps:[...document.querySelectorAll('#s-steps i')].map(i=>i.className==='on'?'#':'.').join('')})""")
    pick("ring on the stem", "distinct skirt")
    pick("very base of the stem", "loose bag")
    pick("edge of the cap", "Smooth")
    s = sanswer()
    print("  progress:", s['progress'], " steps:", s['steps'])
    print("  headline:", s['kicker'], "->", s['head'], "|", s['sci'])
    if s['danger']: print("  DANGER:", s['danger'][:150])
    print("  ", s['listhdr'][:180])
    print("  species listed:", ", ".join(s['species']) or "(none)")
    for r in s['runners']: print("   runner/other:", r)

    print("\n  --- plain-language 'why this group?' ---")
    p.evaluate("()=>document.querySelector('#sanswer .plainwhy a').click()")
    print("  ", p.evaluate("()=>document.querySelector('#sanswer .plainwhy').innerText.replace(/\\s+/g,' ').trim().slice(0,600)"))

    print("\n=== SIMPLE: 'Not sure' clears a row and nothing is lost ===")
    p.evaluate("""()=>{for(const r of document.querySelectorAll('#squestions .qrow')){
      if(r.querySelector('.q').textContent.includes('edge of the cap')) r.querySelector('.state.unsure').click();}}""")
    s2 = sanswer()
    print("  after 'Not sure' on cap edge — progress:", s2['progress'], " lead:", s2['head'])
    print("  species listed:", ", ".join(s2['species']) or "(none)")

    print("\n=== HANDOFF: Simple -> Advanced carries every answer ===")
    p.evaluate("()=>document.getElementById('s-to-key').click()")
    print("  visible view:", vis())
    print("  advanced candidate count:", p.evaluate("()=>document.getElementById('ncount').textContent"))
    print("  advanced lead:", p.evaluate("()=>document.getElementById('lead').innerText.replace(/\\s+/g,' ').trim().slice(0,140)"))
    print("  active selections in the advanced panel:",
          p.evaluate("()=>JSON.stringify(Object.fromEntries(Object.entries(sel).map(([k,v])=>[k,[...v]])))"))

    print("\n=== both routes agree (same sel -> same ranking) ===")
    agree = p.evaluate("""()=>{
      const simple=[...document.querySelectorAll('#sanswer .bigsec h2')].map(h=>h.textContent);
      switchTab('simple');
      const a=(document.querySelector('#sanswer .bigsec h2')||{textContent:''}).textContent.trim();
      switchTab('key');
      const b=(document.querySelector('#lead b')||{textContent:''}).textContent.trim();
      return {simple:a,advanced:b,same:a===b};}""")
    print("  simple headline section:", agree['simple'])
    print("  advanced headline section:", agree['advanced'], " -> agree:", agree['same'])

    print("\n=== shared URL reopens in the same mode with the same answers ===")
    h = p.evaluate("()=>location.hash")
    p.evaluate("()=>{switchTab('simple');}")
    h2 = p.evaluate("()=>location.hash")
    p2 = b.new_page()
    p2.goto(APP + h2)
    print("  reopened view:", p2.evaluate("()=>['pick','simple','key','qa'].filter(v=>!document.getElementById('view-'+v).classList.contains('hidden')).join(',')"))
    print("  reopened answers:", p2.evaluate("()=>JSON.stringify(Object.fromEntries(Object.entries(sel).map(([k,v])=>[k,[...v]])))"))
    print("  reopened lead:", p2.evaluate("()=>(document.querySelector('#sanswer .bigsec h2')||{textContent:''}).textContent"))
    p2.close()

    print("\n=== legacy (pre-modes) link still opens ===")
    p3 = b.new_page()
    legacy = p.evaluate("""()=>btoa(unescape(encodeURIComponent(JSON.stringify({pileus_striation:['nonstriate']}))))""")
    p3.goto(APP + "#" + legacy)
    print("  view:", p3.evaluate("()=>['pick','simple','key','qa'].filter(v=>!document.getElementById('view-'+v).classList.contains('hidden')).join(',')"),
          " sel:", p3.evaluate("()=>JSON.stringify(Object.fromEntries(Object.entries(sel).map(([k,v])=>[k,[...v]])))"))
    p3.close()

    print("\n=== SIMPLE: order-independence of the answer panel ===")
    oi2 = p.evaluate("""()=>{const go=o=>{sel={};for(const k in o)sel[k]=new Set(o[k]);render();
      const lead=(document.querySelector('#sanswer .bigsec h2')||{textContent:''}).textContent;
      const sp=[...document.querySelectorAll('#sanswer .cardgrid .card h4')].map(h=>h.textContent).sort().join(',');
      return lead+' :: '+sp;};
      const a=go({volva_form:['saccate membranous'],pileus_striation:['nonstriate'],annulus_type:['membranous skirt']});
      const b=go({annulus_type:['membranous skirt'],volva_form:['saccate membranous'],pileus_striation:['nonstriate']});
      const c=go({pileus_striation:['nonstriate'],annulus_type:['membranous skirt'],volva_form:['saccate membranous']});
      return {same:a===b&&b===c,val:a};}""")
    print("  identical across 3 orderings:", oi2['same'], "->", oi2['val'])

    print("\n=== SIMPLE: unknown never eliminates ===")
    u = p.evaluate("""()=>{sel={volva_form:new Set(['saccate membranous']),pileus_striation:new Set(['nonstriate'])};render();
      return {onpage:[...document.querySelectorAll('#sanswer a.dt, #sanswer .cardgrid .card h4')].map(e=>e.textContent)};}""")
    print("  taxa still on the Simple page:", ", ".join(u['onpage']))

    print("\n=== NEAR MATCHES (opt-in, strict filtering stays the baseline) ===")
    pn = b.new_page(); pn.on("pageerror", lambda e: errs.append(str(e)))
    pn.goto(APP); pn.evaluate("()=>switchTab('key')")
    NSEL = {"volva_form":["saccate membranous"],"annulus_type":["membranous skirt"],"pileus_striation":["nonstriate"]}
    NSNAP = """()=>{const {rows}=evaluate();
      return {n:+document.getElementById('ncount').textContent,
        panel:!!document.querySelector('#nearbox .nearbox'),
        listed:[...document.querySelectorAll('#nearbox .nearitem')].map(e=>e.dataset.id).sort(),
        one:rows.filter(r=>r.status==='excluded'&&r.mism===1).map(r=>r.t.id).sort(),
        inc:rows.filter(r=>r.status!=='excluded'&&r.status!=='hidden').map(r=>r.t.id).sort(),
        tol:rows.filter(r=>r.status==='tol').length};}"""
    pn.evaluate(SET, NSEL); off = pn.evaluate(NSNAP)
    check("toggle off: no near-match panel", not off['panel'])
    check("strict baseline: no conflicting taxon among candidates", off['tol'] == 0)
    pn.evaluate("()=>{const c=document.getElementById('near'); c.checked=true; c.onchange({target:c});}")
    on = pn.evaluate(NSNAP)
    print("  near matches listed:", ", ".join(on['listed']) or "(none)")
    check("toggle on: panel shown", on['panel'])
    check("toggle on: lists exactly the one-conflict taxa", on['listed'] == on['one'] and len(on['one']) > 0)
    check("toggle on: candidate count and set unchanged", on['n'] == off['n'] and on['inc'] == off['inc'])
    check("near matches are not in the section cards", pn.evaluate("""()=>{
      const near=new Set([...document.querySelectorAll('#nearbox .nearitem a.dt')].map(a=>a.textContent));
      return near.size>0 && ![...document.querySelectorAll('#sections .card h4')].some(h=>near.has(h.textContent));}"""))
    item = pn.evaluate("()=>document.querySelector('#nearbox .nearitem').innerText.replace(/\\s+/g,' ').trim()")
    print("  first item:", item[:220])
    check("item names the conflict and its source", "you said" in item and "source" in item)
    unk = pn.evaluate("""()=>{ // every taxon with NO cell for a selected char must not be a near match through it
      const act=activeSelections(); const ids=new Set(nearMatches(evaluate().rows).map(r=>r.t.id)); const bad=[];
      for(const t of TAXA){ const conf=act.filter(([c,ch])=>{const r=cellMatch(c,M[t.id][c.id],ch);return r==='mismatch';}).length;
        if(ids.has(t.id) && conf!==1) bad.push(t.id); }
      const stub=TAXA.find(t=>!Object.keys(M[t.id]).length);
      return {bad, stubNear: stub? ids.has(stub.id) : null, stub: stub&&stub.id};}""")
    check("a taxon with unknown cells is never a near match through them", not unk['bad'] and not unk['stubNear'])
    h = pn.evaluate("()=>location.hash")
    p4 = b.new_page(); p4.goto(APP + h)
    check("near-match toggle round-trips through the URL",
          p4.evaluate("()=>showNear && document.getElementById('near').checked && !!document.querySelector('#nearbox .nearbox')"))
    p4.close()
    pn.evaluate("()=>switchTab('simple')")
    check("Simple route shows the same near matches",
          pn.evaluate("()=>[...document.querySelectorAll('#s-nearbox .nearitem')].map(e=>e.dataset.id).sort()") == on['listed'])
    ch = pn.evaluate("()=>document.querySelector('#s-nearbox button.revise').dataset.char")
    pn.evaluate("()=>document.querySelector('#s-nearbox button.revise').click()")
    check(f"'Revise this answer' clears the {ch} selection", pn.evaluate(f"()=>!('{ch}' in sel)"))
    pn.evaluate("()=>{showNear=false; render();}")
    check("toggle off again: panel gone in both routes",
          pn.evaluate("()=>!document.querySelector('#nearbox .nearbox') && !document.querySelector('#s-nearbox .nearbox')"))
    pn.close()

    print("\npage errors:", errs if errs else "none")
    print("failed checks:", fails if fails else "none")
    b.close()
    if errs or fails: sys.exit(1)
