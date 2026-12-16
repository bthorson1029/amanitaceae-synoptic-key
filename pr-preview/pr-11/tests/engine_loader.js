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

function makeEngineFrom(data) {
  // Same realm as the tests (not vm.createContext) so arrays and objects the
  // engine returns compare with assert.deepStrictEqual.
  const makeEngine = new Function(engineSource() + '\n;return makeEngine;')();
  return makeEngine(data);
}

// The frozen pilot dataset (30 taxa, crawled 2026-12-16). Never regenerate it in
// place: add a new fixture directory and new expectations instead.
const PILOT = 'tests/fixtures/pilot-2026-12-16';

// sel helper: plain object of arrays (or {min,max}) -> the app's selection shape.
function S(o) {
  const out = {};
  for (const k of Object.keys(o)) out[k] = Array.isArray(o[k]) ? new Set(o[k]) : o[k];
  return out;
}

module.exports = { ROOT, engineSource, loadData, makeEngineFrom, PILOT, S };
