// Release checks in a real browser, against the BUILT page (web/amanita_key.html).
// Complements tests/engine.test.js, which checks the evaluator on frozen data;
// this file checks that both routes render that one evaluator's evidence.
//
//     npm install            # once: installs playwright (or use a global one)
//     npx playwright install chromium   # once, if no Chromium is available
//     node --test tests/release_ui.test.js
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const { pathToFileURL } = require('url');
const { chromium } = require('playwright');

const APP = pathToFileURL(path.resolve(__dirname, '..', 'web', 'amanita_key.html')).href;

const CAESAREAE = {
  annulus_type: ['membranous skirt'],
  volva_form: ['saccate membranous'],
  pileus_striation: ['long-striate/sulcate'],
};
const SCENARIOS = {
  caesareae: CAESAREAE,
  ringless_grooved: { annulus_type: ['absent'], pileus_striation: ['long-striate/sulcate'] },
  pyramidal_rooting: { uv_remnants_pileus: ['conical/pyramidal warts'], bulb_form: ['fusiform-rooting'] },
  reddening_patches: { context_color_change: ['reddening'], uv_remnants_pileus: ['patches'], annulus_type: ['membranous skirt'] },
};

let browser, page, errors;
test.before(async () => {
  browser = await chromium.launch();
  page = await browser.newPage();
  errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.goto(APP);
});
test.after(async () => { if (browser) await browser.close(); });

const setSel = (o) => page.evaluate((o) => {
  sel = {};
  for (const k in o) sel[k] = Array.isArray(o[k]) ? new Set(o[k]) : o[k];
  openSecs.clear(); render();
}, o);
const go = (mode) => page.evaluate((m) => { closeDrawer(); switchTab(m); }, mode);

// name -> data-ev, for every candidate shown anywhere in a route's results.
async function evidenceIn(rootSel) {
  return page.$$eval(`${rootSel} [data-ev]`, (els) => {
    const out = {};
    for (const el of els) {
      if (el.closest('.excluded') || el.closest('#excluded') || el.closest('.ruledout')) continue;
      const id = el.dataset.id; const ev = el.dataset.ev;
      if (out[id] && out[id] !== ev) out[id] = 'INCONSISTENT';
      else out[id] = ev;
    }
    return out;
  });
}
// The same, computed directly from the engine on the page.
const engineEvidence = () => page.evaluate(() => {
  const v = ENGINE.run(sel, engineOpts());
  return Object.fromEntries(v.inc.map((r) => [r.t.id, ENGINE.evidenceKey(r)]));
});

test('both routes show identical evidence for identical inputs', async () => {
  for (const [name, s] of Object.entries(SCENARIOS)) {
    await setSel(s);
    const truth = await engineEvidence();
    await go('simple');
    const simple = await evidenceIn('#sanswer');
    await go('key');
    const key = await evidenceIn('#sections');
    // Advanced lists every candidate; each must carry the engine's evidence.
    assert.deepEqual(key, truth, `${name}: Advanced differs from the engine`);
    // Simple lists every candidate it names with the same evidence.
    assert.ok(Object.keys(simple).length > 0, `${name}: Simple shows no candidates`);
    for (const [id, ev] of Object.entries(simple)) {
      assert.equal(ev, truth[id], `${name}: Simple evidence for ${id}`);
    }
  }
});

test('Caesareae example renders hemibapha with 0 match / 0 conflict / 3 not described', async () => {
  await setSel(CAESAREAE);
  await go('simple');
  const big = await page.innerText('#sanswer .bigsec h2');
  assert.match(big, /Caesareae/);
  const card = page.locator('#sanswer .card[data-id="amanita_hemibapha"]');
  await assert.doesNotReject(card.waitFor());
  const txt = (await card.innerText()).replace(/\s+/g, ' ');
  assert.match(txt, /Insufficient data/);
  assert.match(txt, /Incomplete description/);
  assert.match(txt, /0 match 0 conflict 3 not described of 3 answers/);
  assert.match(txt, /Description coverage: 18%/);
  assert.doesNotMatch(await page.innerText('body'), /unknown-kept/);

  // the evidence for each count is inspectable in the drawer
  await card.click();
  const drawer = (await page.innerText('#drawer')).replace(/\s+/g, ' ');
  assert.match(drawer, /Not in the description \(3\)/i);
  assert.match(drawer, /you chose saccate membranous/);
  await page.evaluate(() => closeDrawer());
});

test('drawer lists documented matches and conflicts with their source snippets', async () => {
  await setSel(CAESAREAE);
  await go('key');
  await page.evaluate(() => openDrawer(TAXA.find((t) => t.id === 'amanita_ceciliae'), lastVM.act));
  const drawer = (await page.innerText('#evidence')).replace(/\s+/g, ' ');
  assert.match(drawer, /Matches \(2\)/i);
  assert.match(drawer, /Conflicts \(1\)/i);
  assert.match(drawer, /“[^”]+” — via/);
  await page.evaluate(() => closeDrawer());
});

test('excluded alternatives are listed with the conflicting character, in both routes', async () => {
  await setSel(CAESAREAE);
  await go('key');
  const ro = (await page.innerText('#sections .sec.fits .ruledout')).replace(/\s+/g, ' ');
  // Live data changes as cells are reviewed, so check the shape here; exact
  // counts are pinned on the frozen fixture in engine.test.js.
  assert.match(ro, /Amanita caesarea — [^:]+: you chose [^;]+; described as \S/);
  await go('simple');
  const sro = await page.textContent('#s-ruledout .ruledout');
  assert.match(sro, /Amanita caesarea/);
});

test('release: no answers gives an unranked starting state', async () => {
  await setSel({});
  await go('key');
  assert.match(await page.innerText('#lead'), /Not ranked yet/);
  const labels = await page.$$eval('#sections .sec:not(.demotedbox) h3', (hs) =>
    hs.map((h) => h.innerText.split('—')[0].trim()));
  const secLabels = labels.filter((l) => /^sect\./.test(l));
  assert.deepEqual(secLabels, secLabels.slice().sort((a, b) => a.localeCompare(b)));
  assert.equal(await page.$$eval('#sections .card .badge.lab-insufficient', (x) => x.length), 0);
});

test('release: one remaining candidate is labelled as such, with its gaps', async () => {
  await setSel({ section: ['Vaginatae'], region: ['Asia'] });
  for (const m of ['key', 'simple']) {
    await go(m);
    const box = (await page.innerText(`#view-${m} #resultnote`)).replace(/\s+/g, ' ');
    assert.match(box, /One candidate remains in this dataset: Amanita vaginata/);
    assert.match(box, /not an identification/);
    assert.match(box, /1 match 0 conflict 1 not described/);
    assert.match(box, /says nothing about Continent \/ region/);
  }
});

test('release: conflicting sections stay on the page in both routes', async () => {
  await setSel(CAESAREAE);
  await go('key');
  assert.ok(await page.locator('#sections .demotedbox').count() === 1);
  await go('simple');
  assert.match(await page.innerText('#sanswer'), /Unlikely, but not ruled out/);
});

test('release: research-use and edibility warning is visible in both routes', async () => {
  for (const m of ['simple', 'key']) {
    await go(m);
    const d = page.locator('.disclaimer');
    assert.ok(await d.isVisible(), `warning hidden in ${m}`);
    assert.match(await d.innerText(), /Not an edibility guide/);
  }
});

test('release: switching routes keeps every answer', async () => {
  await setSel(SCENARIOS.reddening_patches);
  await go('simple'); await go('key');
  const kept = await page.evaluate(() => Object.keys(sel).sort());
  assert.deepEqual(kept, Object.keys(SCENARIOS.reddening_patches).sort());
});

test('no page errors', () => { assert.deepEqual(errors, []); });
