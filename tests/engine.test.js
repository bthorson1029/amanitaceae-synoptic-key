// Engine regression and release checks (action plan item 2 + "Release checks").
// Runs the evaluator block from web/app.template.html against the frozen pilot.
//
//     node --test tests/engine.test.js
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { loadData, makeEngineFrom, PILOT, S } = require('./engine_loader.js');

const DATA = loadData(PILOT);
const E = makeEngineFrom(DATA);
const CHID = Object.fromEntries(DATA.characters.map((c) => [c.id, c]));
const has = (tid, cid) => !!(DATA.matrix[tid] || {})[cid];

// Everything about a result that a user can see, in a comparable form.
function fingerprint(view) {
  return {
    rows: view.rows.map((r) => [r.t.id, r.status, E.evidenceKey(r)]),
    sections: view.scored.map((x) => [x.s.id, x.status, x.support, x.conflict, x.neutral]),
    bySec: [...view.bySec.entries()].map(([k, v]) => [k, v.map((r) => r.t.id).sort()]).sort(),
  };
}
const fp = (sel, opts) => fingerprint(E.run(sel, opts));

// ---------------------------------------------------------------- Caesareae
// The reviewed build's example: distinct skirt + loose basal sac + deeply grooved
// margin put Caesareae first, with A. hemibapha its only remaining candidate.
const CAESAREAE = {
  annulus_type: ['membranous skirt'],
  volva_form: ['saccate membranous'],
  pileus_striation: ['long-striate/sulcate'],
};

test('Caesareae example: section ranking', () => {
  const v = E.run(S(CAESAREAE));
  const order = v.scored.map((x) => `${x.s.id}:${x.status}:${x.net}`);
  assert.deepEqual(order.slice(0, 4), [
    'Caesareae:fits:8', 'Phalloideae:partial:3', 'Vaginatae:partial:3', 'Amidella:partial:2',
  ]);
  assert.equal(v.scored[0].s.id, 'Caesareae');
  assert.deepEqual(v.scored[0].ev.map((e) => [e.char.id, e.kind]), [
    ['volva_form', 'support'], ['pileus_striation', 'support'], ['annulus_type', 'support'],
  ]);
});

test('Caesareae example: A. hemibapha is the only candidate, with zero documented evidence', () => {
  const v = E.run(S(CAESAREAE));
  assert.deepEqual((v.bySec.get('Caesareae') || []).map((r) => r.t.id), ['amanita_hemibapha']);
  const r = v.rows.find((x) => x.t.id === 'amanita_hemibapha');
  assert.equal(r.status, 'kept');
  assert.equal(r.label, 'insufficient');
  assert.equal(r.answered, 3);
  assert.deepEqual(r.matched.map((e) => e.char.id), []);
  assert.deepEqual(r.conflicting.map((e) => e.char.id), []);
  assert.deepEqual(r.undocumented.map((c) => c.id), ['volva_form', 'pileus_striation', 'annulus_type']);
  // Its 18% overall coverage is reported separately and is not evidence.
  assert.equal(r.t.completeness, 0.182);
});

test('Caesareae example: per-taxon character counts [matched, conflicting, undocumented]', () => {
  const v = E.run(S(CAESAREAE));
  const got = Object.fromEntries(v.rows.map((r) =>
    [r.t.id, [r.status, r.matched.length, r.conflicting.length, r.undocumented.length]]));
  assert.deepEqual(got, {
    amanita_phalloides: ['excluded', 1, 2, 0],
    amanita_muscaria: ['excluded', 0, 3, 0],
    amanita_caesarea: ['excluded', 0, 3, 0],
    amanita_cokeri: ['excluded', 1, 2, 0],
    amanita_vaginata: ['kept', 0, 0, 3],
    limacella_glioderma: ['kept', 0, 0, 3],
    amanita_pantherina: ['excluded', 0, 3, 0],
    amanita_gemmata: ['kept', 0, 0, 3],
    amanita_grauiana: ['excluded', 0, 3, 0],
    amanita_umbrinella: ['excluded', 0, 3, 0],
    amanita_jacksonii: ['excluded', 1, 2, 0],
    amanita_hemibapha: ['kept', 0, 0, 3],
    amanita_crocea: ['excluded', 1, 2, 0],
    amanita_ceciliae: ['excluded', 2, 1, 0],
    amanita_pseudovolvata: ['excluded', 0, 3, 0],
    amanita_sagittaria: ['excluded', 0, 2, 1],
    amanita_arenaria: ['kept', 0, 0, 3],
    amanita_bisporigera: ['kept', 0, 0, 3],
    amanita_virosa: ['kept', 0, 0, 3],
    amanita_abrupta: ['excluded', 1, 2, 0],
    amanita_onusta: ['excluded', 1, 1, 1],
    amanita_strobiliformis: ['kept', 0, 0, 3],
    amanita_ravenelii: ['excluded', 1, 2, 0],
    amanita_rubescens: ['excluded', 0, 3, 0],
    amanita_flavoconia: ['excluded', 0, 3, 0],
    amanita_thiersii: ['excluded', 1, 2, 0],
    amanita_vittadinii: ['excluded', 1, 1, 1],
    limacella_glischra: ['excluded', 0, 2, 1],
    zhuliangomyces_subillinitus: ['excluded', 0, 2, 1],
    amanita_porphyria: ['excluded', 0, 3, 0],
  });
});

test('evidence carries the source cell for every documented match and conflict', () => {
  const v = E.run(S(CAESAREAE));
  for (const r of v.rows) {
    if (!r.matched) continue;
    for (const e of [...r.matched, ...r.conflicting]) {
      assert.ok(e.cell, `${r.t.id}/${e.char.id} has no cell`);
      assert.equal(e.cell, DATA.matrix[r.t.id][e.char.id]);
      assert.ok(typeof e.cell.src === 'string', `${r.t.id}/${e.char.id} has no source snippet`);
      assert.ok(e.picked.length > 0);
    }
    for (const c of r.undocumented) assert.equal(has(r.t.id, c.id), false);
  }
});

// ---------------------------------------------------------------- labels
test('candidate labels follow the trial rules', () => {
  assert.equal(E.evidenceLabel(2, 0), 'supported');
  assert.equal(E.evidenceLabel(5, 0), 'supported');
  assert.equal(E.evidenceLabel(1, 0), 'compatible');
  assert.equal(E.evidenceLabel(0, 0), 'insufficient');
  assert.equal(E.evidenceLabel(0, 1), 'excluded');
  assert.equal(E.evidenceLabel(4, 1), 'excluded');
});

test('label is strict even when one mismatch is tolerated', () => {
  const v = E.run(S(CAESAREAE), { tolerance: 1 });
  const c = v.rows.find((r) => r.t.id === 'amanita_ceciliae');
  assert.equal(c.status, 'tol');
  assert.equal(c.label, 'excluded');
  assert.ok(v.inc.includes(c));
});

// ---------------------------------------------------------------- unranked start
test('no answers: unranked (alphabetical) start, every taxon a candidate with no evidence', () => {
  const v = E.run({});
  assert.equal(v.act.length, 0);
  assert.equal(v.inc.length, DATA.taxa.length);
  const labels = v.scored.map((x) => x.s.label);
  assert.deepEqual(labels, labels.slice().sort((a, b) => a.localeCompare(b)));
  assert.ok(v.scored.every((x) => x.status === 'unrated'));
  for (const r of v.rows) {
    assert.equal(r.answered, 0);
    assert.equal(r.label, 'insufficient');
  }
});

// ---------------------------------------------------------------- release checks
// A pool of field answers used for the property-style checks below.
const POOL = [
  ['annulus_type', ['membranous skirt']],
  ['volva_form', ['saccate membranous']],
  ['pileus_striation', ['long-striate/sulcate']],
  ['bulb_form', ['marginate']],
  ['uv_remnants_pileus', ['conical/pyramidal warts', 'patches']],
  ['pileus_color', ['white']],
  ['margin_appendiculate', ['true']],
  ['context_color_change', ['reddening']],
  ['spore_length', { min: '8', max: '10' }],
  ['region', ['North America']],
];

function* permutations(a) {
  if (a.length <= 1) { yield a.slice(); return; }
  for (let i = 0; i < a.length; i++) {
    const rest = a.slice(0, i).concat(a.slice(i + 1));
    for (const p of permutations(rest)) yield [a[i], ...p];
  }
}
function selFrom(entries, reverseValues) {
  const s = {};
  for (const [k, v] of entries) {
    s[k] = Array.isArray(v) ? new Set(reverseValues ? v.slice().reverse() : v) : { ...v };
  }
  return s;
}

test('release: reordering answers leaves rankings and candidate sets unchanged', () => {
  for (let n = 2; n <= 5; n++) {
    const base = POOL.slice(0, n);
    const expected = fp(selFrom(base));
    for (const order of permutations(base)) {
      assert.deepEqual(fp(selFrom(order)), expected);
      assert.deepEqual(fp(selFrom(order, true)), expected);
    }
  }
  // and a non-contiguous sample of the pool
  const pick = [POOL[9], POOL[3], POOL[0], POOL[8], POOL[5]];
  const expected = fp(selFrom(pick));
  for (const order of permutations(pick)) assert.deepEqual(fp(selFrom(order)), expected);
});

test('release: clearing an answer restores the previous result', () => {
  for (let i = 1; i < POOL.length; i++) {
    const before = selFrom(POOL.slice(0, i));
    const expected = fp(before);
    const after = selFrom(POOL.slice(0, i + 1));
    delete after[POOL[i][0]];
    assert.deepEqual(fp(after), expected, `clearing ${POOL[i][0]}`);
    // clearing the last value of a multi-state answer (empty Set) is the same as no answer
    const emptied = selFrom(POOL.slice(0, i + 1));
    if (emptied[POOL[i][0]] instanceof Set) {
      emptied[POOL[i][0]] = new Set();
      assert.deepEqual(fp(emptied), expected);
    }
  }
});

test('release: missing values never cause exclusion', () => {
  for (const t of DATA.taxa) {
    for (const c of DATA.characters) {
      if (c.display_only || has(t.id, c.id)) continue;
      const answer = c.type === 'num' ? { min: '1', max: '2' }
        : new Set([c.type === 'bool' ? 'true' : c.states[0]]);
      const v = E.run({ [c.id]: answer });
      const r = v.rows.find((x) => x.t.id === t.id);
      assert.notEqual(r.status, 'excluded', `${t.id} excluded by missing ${c.id}`);
      assert.deepEqual(r.undocumented.map((x) => x.id), [c.id]);
    }
  }
});

test('release: a taxon missing every selected character stays available with zero matches', () => {
  // A. hemibapha has none of the field characters coded.
  const tid = 'amanita_hemibapha';
  const field = DATA.characters.filter((c) => c.tier === 'field' && !c.display_only && !has(tid, c.id));
  assert.ok(field.length >= 8);
  const sel = {};
  for (const c of field) {
    sel[c.id] = c.type === 'num' ? { min: '1', max: '500' }
      : new Set([c.type === 'bool' ? 'true' : c.states[0]]);
  }
  const v = E.run(sel);
  const r = v.rows.find((x) => x.t.id === tid);
  assert.equal(r.status, 'kept');
  assert.equal(r.label, 'insufficient');
  assert.equal(r.matched.length, 0);
  assert.equal(r.conflicting.length, 0);
  assert.equal(r.undocumented.length, field.length);
  assert.ok(v.inc.includes(r));
});

test('release: conflicting sections stay ranked and inspectable, never removed', () => {
  const v = E.run(S(CAESAREAE));
  assert.equal(v.scored.length, E.SECS.length);
  const atypical = v.scored.filter((x) => x.status === 'atypical');
  assert.ok(atypical.length > 0);
  for (const x of atypical) {
    assert.ok(x.ev.some((e) => e.kind === 'conflict'), `${x.s.id} has no recorded conflict`);
  }
  // their surviving species are still candidates
  const gem = v.rows.find((r) => r.t.id === 'amanita_gemmata');
  assert.ok(v.inc.includes(gem));
});

test('release: every excluded taxon names a documented conflict', () => {
  for (let n = 1; n <= POOL.length; n++) {
    const v = E.run(selFrom(POOL.slice(0, n)));
    for (const r of v.excl) {
      assert.ok(r.conflicting.length > 0);
      for (const e of r.conflicting) assert.ok(has(r.t.id, e.char.id));
    }
  }
});

test('section evidence is independent of species description coverage', () => {
  // Blanking every taxon's matrix must not change section scores.
  const blank = { ...DATA, matrix: Object.fromEntries(DATA.taxa.map((t) => [t.id, {}])) };
  const E2 = makeEngineFrom(blank);
  const a = E.scoreSections(E.activeSelections(S(CAESAREAE)));
  const b = E2.scoreSections(E2.activeSelections(S(CAESAREAE)));
  assert.deepEqual(a.map((x) => [x.s.id, x.support, x.conflict, x.neutral]),
                   b.map((x) => [x.s.id, x.support, x.conflict, x.neutral]));
});

// ------------------------------------------- single-candidate regressions
// Phase 2, v0.3 item 1. Frozen on dataset 0.2.1 exactly as released (commit
// 90ebcb5): the full-input leave-one-out cases for A. sagittaria, A. bisporigera
// and A. thiersii each left A. vaginata — a stub with nothing coded but its
// placement — as the only candidate. Inputs and the recorded trace come from
// benchmark/trace_single_candidate.js; see docs/single-candidate-regressions.md.
const { loadBundle, withoutTaxa, BASELINE_021 } = require('./engine_loader.js');
const REG = require('./fixtures/regressions/single_candidate.json');
const B021 = loadBundle(BASELINE_021);

test('baseline 0.2.1 fixture is the released dataset', () => {
  assert.equal(B021.release.dataset_version, '0.2.1');
  assert.equal(B021.taxa.length, 30);
  assert.deepEqual(REG.cases.map((c) => c.case_id),
    ['loo-amanita_sagittaria', 'loo-amanita_bisporigera', 'loo-amanita_thiersii']);
});

for (const c of REG.cases) {
  test(`regression ${c.case_id}: the lone survivor has zero documented support`, () => {
    const E2 = makeEngineFrom(withoutTaxa(B021, c.withhold_taxa));
    const v = E2.run(S(c.observations));
    // candidate count and evidence are reported separately
    assert.equal(v.inc.length, 1);
    assert.equal(v.summary.kind, 'single_zero_support');
    assert.equal(v.summary.insufficient, true);
    assert.equal(v.summary.nSupported, 0);
    const r = v.summary.row;
    assert.equal(r.t.id, 'amanita_vaginata');
    assert.equal(r.label, 'insufficient');
    assert.equal(r.matched.length, 0);
    assert.equal(r.conflicting.length, 0);
    assert.equal(r.undocumented.length, v.act.length);
    assert.equal(v.act.length, c.recorded.answers);
    // the recorded trace still describes this engine on this data
    assert.deepEqual(v.inc.map((x) => x.t.id), c.recorded.survivors.map((s) => s.taxon));
    assert.deepEqual(v.rows.filter((x) => x.status === 'excluded' && x.conflicting.length === 1)
      .map((x) => ({ taxon: x.t.id, answer: x.conflicting[0].char.id })), c.recorded.one_conflict_competitors);
    // the survivor's own section is flagged as holding only undocumented candidates
    assert.equal(v.coverage.Vaginatae.state, 'undocumented_only');
  });
}

test('result summary: a lone survivor with documented matches is "single", never "insufficient"', () => {
  const v = E.run(S({ section: ['Vaginatae'], region: ['Asia'] }));
  assert.equal(v.inc.length, 1);
  assert.equal(v.summary.kind, 'single');
  assert.equal(v.summary.insufficient, false);
  assert.equal(v.summary.row.matched.length, 1);
});

test('result summary: kinds for no answers, no candidates and several candidates', () => {
  const E21 = makeEngineFrom(B021);
  assert.equal(E21.run({}).summary.kind, 'unanswered');
  // 0.2.1: A. jacksonii matches the Caesareae answers, so support exists
  assert.equal(E21.run(S(CAESAREAE)).summary.kind, 'several');
  // the frozen pilot predates that coding: nine candidates, none with a match
  const pv = E.run(S(CAESAREAE));
  assert.equal(pv.summary.kind, 'several_zero_support');
  assert.equal(pv.summary.nSupported, 0);
  assert.equal(pv.summary.row, null);
  // derived placement contradicts every Amanita; the three segregate genera have
  // no subgenus or section coded, so they remain with zero support
  const g = E21.run(S({ section: ['Vaginatae'], subgenus: ['Lepidella'] }));
  assert.equal(g.summary.kind, 'several_zero_support');
  assert.equal(g.inc.length, 3);
  // every remaining taxon contradicted -> 'none'
  const one = makeEngineFrom(withoutTaxa(B021, B021.taxa.map((t) => t.id).filter((id) => id !== 'amanita_caesarea')));
  assert.equal(one.run(S({ section: ['Vaginatae'] })).summary.kind, 'none');
});

test('section coverage separates unrepresented, all-conflict and undocumented-only sections', () => {
  const c = REG.cases[0];                       // A. sagittaria withheld
  const E2 = makeEngineFrom(withoutTaxa(B021, [...c.withhold_taxa, 'amanita_arenaria']));
  const v = E2.run(S(c.observations));
  // Arenariae's only pilot taxon removed: nothing represents it
  assert.equal(v.coverage.Arenariae.state, 'unrepresented');
  assert.equal(v.coverage.Arenariae.represented, 0);
  // Amidella leads on section evidence, but its remaining pilot taxon conflicts
  assert.equal(v.scored[0].s.id, 'Amidella');
  assert.equal(v.coverage.Amidella.state, 'all_conflict');
  assert.ok(v.coverage.Amidella.represented > 0);
  assert.equal(v.coverage.Amidella.excluded, v.coverage.Amidella.represented);
  // Vaginatae keeps a candidate, with no documented match
  assert.equal(v.coverage.Vaginatae.state, 'undocumented_only');
  // with a documented match the state is "documented"
  const w = makeEngineFrom(B021).run(S(CAESAREAE));
  assert.equal(w.coverage.Caesareae.state, 'documented');
  // no answers: represented sections are "unanswered", never "all_conflict"
  const z = makeEngineFrom(B021).run({});
  assert.ok(Object.values(z.coverage).every((x) => x.state === 'unanswered'));
});
