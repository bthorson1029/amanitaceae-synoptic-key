# Dataset 0.2.1 baseline (frozen)

`data.json` is the exact `DATA` object inlined in `web/amanita_key.html` at commit
`90ebcb5` (dataset 0.2.1, 30 taxa; build sha256 prefix `b74274c6cb0a`, the build the
0.2.1 benchmark baseline was run on). Reviewer decisions from `data/reviews.json` are
already applied, as in the released page.

It was saved before phase-2 review changes the matrix, so that:

- engine and wording regressions can be pinned to the data users actually saw
  (`tests/engine.test.js`, `tests/single_candidate_ui.test.js`), and
- later benchmark runs can be compared case by case with
  `benchmark/results/frozen/dataset-0.2.1/`.

Never regenerate it in place. A later release gets its own directory.

    sha256 4d6ab0174a7e7158132285daa3e21e37686faa45d5153c0742925ce982359de4  data.json
