// Rendered wording for single-candidate results (phase 2, v0.3 item 1).
// Builds the app from web/app.template.html with the FROZEN dataset 0.2.1 bundle
// (minus the withheld taxon of each leave-one-out case), then checks what a user
// reads in both routes — not just candidate counts.
//
//     node --test tests/single_candidate_ui.test.js
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { pathToFileURL } = require('url');
const { chromium } = require('playwright');
const { ROOT, loadBundle, withoutTaxa, BASELINE_021 } = require('./engine_loader.js');

const REG = require('./fixtures/regressions/single_candidate.json');
const B021 = loadBundle(BASELINE_021);
const PLACEHOLDER = 'const DATA = /*__DATA__*/null;';
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'amanita-ui-'));

// Same assembly as pipeline/build_web.py build(), from an already assembled bundle.
function buildPage(data, name) {
  let html = fs.readFileSync(path.join(ROOT, 'web', 'app.template.html'), 'utf8');
  html = html.replace(PLACEHOLDER, 'const DATA = ' + JSON.stringify(data) + ';');
  for (const [k, v] of Object.entries(data.release.counts)) html = html.split('{{' + k + '}}').join(String(v));
  const f = path.join(TMP, name + '.html');
  fs.writeFileSync(f, html);
  return pathToFileURL(f).href;
}

let browser, page, errors;
test.before(async () => {
  browser = await chromium.launch();
  page = await browser.newPage();
  errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
});
test.after(async () => {
  if (browser) await browser.close();
  fs.rmSync(TMP, { recursive: true, force: true });
});

const open = (url) => page.goto(url);
const setSel = (o) => page.evaluate((o) => {
  sel = {};
  for (const k in o) sel[k] = Array.isArray(o[k]) ? new Set(o[k]) : o[k];
  render();
}, o);
const go = (mode) => page.evaluate((m) => { closeDrawer(); switchTab(m); }, mode);
const text = async (s) => (await page.innerText(s)).replace(/\s+/g, ' ').trim();

const LEAD = 'Insufficient evidence for a species identification.';

for (const c of REG.cases) {
  test(`${c.case_id}: both routes lead with insufficient evidence, then the dataset limitation`, async () => {
    await open(buildPage(withoutTaxa(B021, c.withhold_taxa), c.case_id));
    await setSel(c.observations);
    const n = c.recorded.answers;
    for (const m of ['simple', 'key']) {
      await go(m);
      const note = page.locator(`#view-${m} #resultnote`);
      assert.equal(await note.getAttribute('data-kind'), 'single_zero_support', m);
      const t = await text(`#view-${m} #resultnote`);
      // evidence first, count second, and they are separate statements
      assert.ok(t.startsWith(LEAD), `${m}: note must open with the evidence statement, got: ${t.slice(0, 80)}`);
      const iCount = t.indexOf('One candidate remains in this dataset: Amanita vaginata');
      assert.ok(iCount > LEAD.length, `${m}: count line missing or before the lead`);
      assert.match(t, /not an identification/);
      // evidence counts preserved, with the trial label
      assert.match(t, new RegExp(`0 match 0 conflict ${n} not described of ${n} answers`));
      assert.match(t, /Insufficient data/);
      assert.doesNotMatch(t, /\bSupported\b|\bCompatible\b/);
      // no definitive-looking wording anywhere in the route
      const body = await text(`#view-${m}`);
      assert.doesNotMatch(body, /One candidate in this dataset:/);
      assert.doesNotMatch(body, /\b(identified as|this is Amanita|confirmed identification:)/i);
      // the evidence label on the survivor's card is not "Supported"
      const card = page.locator(`#view-${m} .card[data-id="amanita_vaginata"]`);
      if (await card.count()) assert.match(await card.first().innerText(), /Insufficient data/);
    }
  });
}

test('sagittaria case: the leading section says its pilot taxa conflict, not that none exist', async () => {
  const c = REG.cases.find((x) => x.case_id === 'loo-amanita_sagittaria');
  await open(buildPage(withoutTaxa(B021, c.withhold_taxa), c.case_id));
  await setSel(c.observations);
  await go('simple');
  assert.match(await text('#sanswer .bigsec h2'), /Amidella/);
  const h = await text('#sanswer [data-coverage="all_conflict"]');
  assert.match(h, /The only taxon from this group in the pilot dataset conflicts with something you answered/);
  assert.doesNotMatch(await text('#sanswer'), /No species from this group is in the pilot dataset yet/);
  await go('key');
  const e = await text('#sections .sec.fits [data-coverage="all_conflict"]');
  assert.match(e, /conflicts with something you answered/);
  // Vaginatae keeps one taxon with no documented match, and says so
  assert.ok(await page.locator('#sections [data-coverage="undocumented_only"]').count() >= 1);
});

test('a section with no represented taxa is described as unrepresented', async () => {
  const c = REG.cases.find((x) => x.case_id === 'loo-amanita_sagittaria');
  await open(buildPage(withoutTaxa(B021, [...c.withhold_taxa, 'amanita_arenaria']), 'no-arenariae'));
  await setSel({ annulus_type: ['absent'], volva_form: ['friable-floccose patches/warts'] });
  const cov = await page.evaluate(() => ENGINE.run(sel, engineOpts()).coverage.Arenariae.state);
  assert.equal(cov, 'unrepresented');
  await go('key');
  const all = await text('#view-key');
  assert.match(all, /(No taxon from this section is in the pilot dataset|no taxon in the pilot dataset|no taxon in this pilot dataset)/);
});

test('a lone survivor WITH documented matches is a count, not an identification', async () => {
  await open(buildPage(B021, 'b021'));
  await setSel({ section: ['Vaginatae'], region: ['Asia'] });
  for (const m of ['simple', 'key']) {
    await go(m);
    assert.equal(await page.locator(`#view-${m} #resultnote`).getAttribute('data-kind'), 'single');
    const t = await text(`#view-${m} #resultnote`);
    assert.ok(t.startsWith('One candidate remains in this dataset: Amanita vaginata'), t.slice(0, 80));
    assert.doesNotMatch(t, /Insufficient evidence/);
    assert.match(t, /not an identification/);
    assert.match(t, /Compatible/);
    assert.match(t, /1 match 0 conflict 1 not described/);
  }
});

test('no page errors', () => { assert.deepEqual(errors, []); });
