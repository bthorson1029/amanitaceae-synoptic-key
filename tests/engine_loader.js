// Loads the evaluator exactly as the app ships it: the <script id="engine"> block
// of web/app.template.html, evaluated on its own (no DOM). Tests then run it
// against a frozen dataset so a data rebuild cannot silently change expectations.
'use strict';
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');

function engineSource() {
  const html = fs.readFileSync(path.join(ROOT, 'web', 'app.template.html'), 'utf8');
  const m = html.match(/<script id="engine">([\s\S]*?)<\/script>/);
  if (!m) throw new Error('web/app.template.html has no <script id="engine"> block');
  return m[1];
}

function loadData(dir) {
  const d = path.isAbsolute(dir) ? dir : path.join(ROOT, dir);
  const j = (f) => JSON.parse(fs.readFileSync(path.join(d, f), 'utf8'));
  // Same assembly as pipeline/build_web.py assemble().
  return {
    characters: j('characters.json').characters,
    taxa: j('taxa.json').taxa,
    matrix: j('matrix.json'),
    conflicts: j('conflicts.json').conflicts,
    sections: j('sections.json'),
  };
}

// A frozen, fully assembled bundle: the exact DATA object a released build inlined
// (reviews already applied), e.g. tests/fixtures/dataset-0.2.1/data.json.
function loadBundle(file) {
  const f = path.isAbsolute(file) ? file : path.join(ROOT, file);
  return JSON.parse(fs.readFileSync(f, 'utf8'));
}

// Optionally drop taxa (leave-one-out cases simulate a species absent from the key).
function withoutTaxa(data, ids) {
  const drop = new Set(ids || []);
  if (!drop.size) return data;
  const matrix = {};
  for (const k of Object.keys(data.matrix)) if (!drop.has(k)) matrix[k] = data.matrix[k];
  return { ...data, taxa: data.taxa.filter((t) => !drop.has(t.id)), matrix };
}

function makeEngineFrom(data) {
  // Same realm as the tests (not vm.createContext) so arrays and objects the
  // engine returns compare with assert.deepStrictEqual.
  const makeEngine = new Function(engineSource() + '\n;return makeEngine;')();
  return makeEngine(data);
}

// The frozen pilot dataset (30 taxa, crawled 2026-12-16). Never regenerate it in
// place: add a new fixture directory and new expectations instead.
const PILOT = 'tests/fixtures/pilot-2026-12-16';
// Dataset 0.2.1 exactly as released at commit 90ebcb5 (saved before phase-2 matrix
// review). See tests/fixtures/dataset-0.2.1/README.md.
const BASELINE_021 = 'tests/fixtures/dataset-0.2.1/data.json';

// sel helper: plain object of arrays (or {min,max}) -> the app's selection shape.
function S(o) {
  const out = {};
  for (const k of Object.keys(o)) out[k] = Array.isArray(o[k]) ? new Set(o[k]) : o[k];
  return out;
}

module.exports = { ROOT, engineSource, loadData, loadBundle, withoutTaxa, makeEngineFrom, PILOT, BASELINE_021, S };
