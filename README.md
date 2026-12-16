# Amanitaceae — Interactive Synoptic Key

A free, public, browser-only **multi-access (synoptic) key** for the fungal family
Amanitaceae. Select whatever characters you can observe, in any order, and the list of
matching taxa narrows in real time. Identify by elimination from multiple angles — the
opposite of a fixed dichotomous key.

**The answer is a *section* first, species second.** Most people identifying an Amanita in
the field have no microscope, and the sections of *Amanita* are largely defined by field
characters (ring, volva, cap margin, bulb). So the app ranks **sections** by how well they fit
your selections and lists the candidate species *inside* each section — rather than dumping a
flat species list and asking you about amyloidity. How often it reaches the right section has
**not yet been measured**; see *Scope and limitations* below.

**Two routes, one engine.** The app opens on a mode picker. *Just tell me the group* is a
fixed eight-question checklist in plain English — every question answerable holding the
mushroom, every row skippable — and answers with the section plus every candidate species
inside it. *Full character key* is the specialist route: all 33 characters across every
tier, numeric ranges, per-cell provenance and the QA grid. Both write into the same
selection object and run the same `evaluate()` / `rankSections()`, so they cannot disagree
and you can switch mid-identification without losing an answer.

**This repository is a pilot release.** The current dataset version, its counts and its
field-data coverage are generated from one file, `data/release.json`, which the landing page
(`index.html`), the app header and `FIELD_COVERAGE.md` all read, so they cannot disagree.
At the time of writing that is dataset 0.2.1: 30 taxa crawled from the source, chosen to span
all eleven sections of Cui et al. 2018 (`data/taxa_seed.json`), coded against 33 characters.
(An earlier six-taxon pilot is described, as history, in `QA_FINDINGS.md`.)

## Scope and limitations

- **A sample, not the family.** 30 taxa out of roughly 1,280 names on the source. A collection
  of a species that is not in the dataset will still be placed somewhere; the key cannot tell
  you that your species is missing.
- **Thin data for many taxa.** Some source pages are near-empty (for example *A. vaginata*,
  *A. gemmata*, *A. arenaria*, *A. bisporigera*, *A. virosa* have no macroscopic description to
  code). `FIELD_COVERAGE.md` lists, for each section and each of the eight field characters,
  how many cells are usable, and every unresolved gap. A taxon with no data stays a candidate
  (rule 2 below), so a poorly described species is easily mistaken for a well-supported one.
- **Machine-coded, mostly unreviewed.** Values are read from the source text by keyword and
  regex coders. The December 2026 audit fixed the coder errors it found, but no field cell has
  yet been confirmed by a person; the review status of every cell is in
  `data/field_audit.json`.
- **Section weights are editorial.** The section profiles that rank sections are judgments,
  not published or tested values (see *Section profiles are priors, not data*).
- **Accuracy is unmeasured.** No benchmark against independently identified specimens exists
  yet. Do not quote a success rate for this key.

> ⚠️ **Not an edibility guide.** Several Amanitaceae are deadly. This is a research
> identification aid; never use it to decide whether a mushroom is safe to eat.

---

## The three non-negotiable rules (and where they live in the code)

1. **Order-independent filtering.** The candidate set is recomputed from the *full set of
   active selections* on every change — no decision tree. → `makeEngine()` in the
   `<script id="engine">` block of `web/app.template.html`, shared by both routes.
2. **Missing data never eliminates.** If a taxon has no value for a character you filtered
   on, it stays a candidate (flagged *Incomplete description*), never dropped. → `cellMatch()`
   returns `'unknown'`, which lists the character as undocumented and never counts against it.
3. **The data is the product.** Every coded cell carries a source snippet, a coding method,
   and a confidence. → produced by `pipeline/extract.py`;
   every cell's provenance is visible in the QA tab and the per-taxon drawer.

Rule 2 is applied at the **section** level too: a section profile that says nothing about a
character you selected scores `0` for it — never a penalty — and a section that conflicts is
*demoted*, never removed. Its candidate species stay on the page and stay clickable.

### Evidence behind each candidate

For every candidate the engine returns three lists against the characters you answered:
**matched**, **conflicting** and **not described** (the source description is silent). Each
card shows those counts separately from the taxon's overall description coverage, and the
drawer lists the evidence behind each count with its source snippet. Excluded taxa are listed
under the section they belong to with the conflicting character.

The labels below are editorial conventions on trial, not validated confidence levels — the
counts are always shown with them:

| Label | Rule |
| --- | --- |
| Supported | at least two documented matches, no conflicts |
| Compatible | one documented match, no conflicts |
| Insufficient data | no documented matches or conflicts |
| Excluded | at least one documented conflict (strict filtering) |

With no answers the sections are listed alphabetically (unranked).

**How many candidates remain and how much evidence supports them are reported
separately** (`resultSummary()` in the engine). When a single taxon remains, both routes
say "One candidate remains in this dataset", which is a statement about the pilot's
coverage, never an identification, and show its evidence label and counts beside it. When
no remaining candidate has a documented match, the result note leads with **"Insufficient
evidence for a species identification."** In dataset 0.2.1 three leave-one-out cases left
only *A. vaginata*, a stub with nothing coded, as the sole candidate; they are frozen as
regression tests (`docs/single-candidate-regressions.md`).

A section with no candidates says why (`sectionCoverage()`): no taxon from it is in the
dataset, every taxon from it conflicts with your answers, or (with candidates) none has a
documented match.

---

## Observation tiers

Every character carries a `tier` that decides where it appears in the UI:

| tier | means | UI |
|---|---|---|
| `field` | naked eye, nose, hands in the woods | open by default, asked first |
| `chem` | needs a reagent bottle (KOH, spot tests) | open, de-emphasised |
| `micro` | needs a microscope and/or Melzer's | collapsed behind the "I have a microscope / reagents" toggle |
| `derived` | not observed at all — a taxonomic conclusion (subgenus, section) | collapsed; normally the answer, not the question |

The "try next" hint is tier-weighted: with the scope toggle off, microscopic characters are
scaled down ~8× so the app keeps asking field questions. The hint also blends *taxon* info
gain with *section-discrimination* power, so it prefers characters that separate the sections
still in play.

## The Simple route's question set is generated, not hardcoded

`SIMPLE_QUESTIONS` in `pipeline/build_sections.py` holds the eight questions, each with a
plain-English prompt, a hint, and a plain-English label per controlled-vocabulary state
(the technical term stays available on hover). The build **asserts** two invariants and
fails loudly otherwise:

1. the character is `tier:"field"` — no question may require a scope or a reagent;
2. at least one section profile actually uses it — a question that cannot move the section
   ranking is dead weight and is rejected.

The build also prints a *discrimination power* per question — the share of section pairs
whose profiles expect disjoint state sets — so it is visible which rows carry the ranking:

```
volva_form 0.56 · pileus_striation 0.47 · bulb_form 0.43 · context_color_change 0.33
annulus_type 0.25 · uv_remnants_pileus 0.22 · pileus_color 0.19 · margin_appendiculate 0.00
```

`margin_appendiculate` scores 0 because both sections that use it expect the same state —
it still separates those two from every other section, so it stays, with a note in the
build output rather than a silent pass.

## Section profiles are priors, not data

`data/sections.json` is **editorial**, not source-derived. It encodes, per section, a small
set of weighted traits (Bas 1969; Tulloss; Cui et al. 2018) used only to **rank** sections:

```
a selection that intersects a trait's states           -> +w   support
a selection that misses it entirely                    -> −w   conflict (demotes, never deletes)
a selection on a character the profile is silent about ->  0   (rule 2 at section level)
```

It is deliberately kept out of `matrix.json` so the source-derived data stays clean, it is
labelled `status:"prior"` with a disclaimer surfaced in the UI, and every section carries a
`review` note for Bryce. `sect. Arenariae` is marked PROVISIONAL and low-weighted.

Citations are kept apart from the species descriptions and from each other.
`sections.json › sources` lists the works the *section concepts* rest on (Cui et al. 2018,
Bas 1969, Tulloss's section pages), and each section's `concept_basis` names which of them
apply. `sections.json › weight_basis` states plainly that the *weights* are editorial and
unvalidated, and that no trait has a page-level citation yet; each trait's `note` gives the
reasoning behind its weight.

---

## Repository layout

```
data/
  taxa_seed.json    # the taxa the next crawl fetches (slugs on the source site)
  source_index.json # every name on the source, with its completeness tag (scrape.py index)
  characters.json   # LOCKED controlled vocabulary: 34 characters, 20 primary ★, each with a tier
  vocab.json        # flat lookup, character id -> type + allowed states (generated)
  taxa.json         # per-taxon records: name, placement, source URL, completeness
  matrix.json       # taxonId -> characterId -> {value, conf, src, by, flag?}  (source-derived)
  conflicts.json    # extraction conflicts/flags awaiting human QA
  reviews.json      # HUMAN reviewer decisions (never written by the pipeline) + open proposals
  field_audit.json  # generated: every taxon × field character, machine status + review status
  release.json      # generated: dataset version, release date, data hash and every public count
  sections.json     # EDITORIAL section profiles + Simple-mode questions — priors, never filters
  illustrations.json # drawn choices for volva, cap-margin striation and bulb form (generated, draft)
  taxon_concepts.json # EDITORIAL concepts, names, sourced relationships, vouchers (see below)
scraper/
  scrape.py            # dikarya.us mirror -> cache/records.json  (index / sections / crawl)
pipeline/
  extract.py           # cache/records.json -> matrix.json, taxa.json, conflicts.json, source_passages.json
  review.py            # applies data/reviews.json on top of the machine coding; audit rules
  build_release.py     # release.json, field_audit.json, FIELD_COVERAGE.md, index.html
  build_review_queue.py # review_queue.json, web/review_queue.html, REVIEW_QUEUE.md (pilot audit)
  merge_reviews.py     # records an export from the review queue into data/reviews.json
  test_coders.py       # regression tests for the parser and every coder (no network)
  build_characters.py  # emits characters.json + vocab.json   (edit the vocabulary + tiers here)
  build_sections.py    # emits sections.json                   (section priors + Simple questions)
  build_illustrations.py # emits illustrations.json            (SVG drawings, terms, descriptions)
  build_web.py         # inlines data/*.json into the template -> one self-contained HTML file
  concepts.py          # validates taxon_concepts.json; rename / split / resolve_voucher / key_result
web/
  app.template.html    # the app (vanilla JS, no build step); data goes in at one placeholder
  index.template.html  # the landing page; counts filled in from release.json
  amanita_key.html     # BUILT prototype — open this in a browser
  review.template.html # the reviewer's queue page; the queue goes in at one placeholder
  review_queue.html    # BUILT review queue — open this to review the field cells
tests/
  fixtures/            # trimmed real source pages used by test_coders.py
  check_build.py       # fails if sections.json, illustrations.json or amanita_key.html is stale
  verify_ui.py         # headless browser checks of both routes and all three rules (report)
  engine.test.js       # evaluator regression + release checks on a frozen dataset (Node)
  release_ui.test.js   # release checks on the built page in a browser (Node + Playwright)
  engine_loader.js     # loads the <script id="engine"> block on its own for the tests
  fixtures/pilot-2026-12-16/  # frozen 30-taxon pilot data; never regenerate in place
QA_FINDINGS.md         # audit findings for the current release, then the six-taxon pilot (history)
FIELD_COVERAGE.md      # generated: field-data coverage by character and section, unresolved gaps
index.html             # generated: the GitHub Pages landing page
docs/
  field-test-plan.md   # protocol for testing illustrated vs text-only choices with people
```

`characters.json`, `taxa.json` and `conflicts.json` each wrap their array in a single key of
the same name (`{"characters": [...]}`); `matrix.json` and `sections.json` are bare objects.

## Illustrated choices and "What should I examine next?"

Volva form, cap-margin striation and bulb form are drawn (`pipeline/build_illustrations.py`).
The drawings are generated from geometry so every drawing of a character shares one view, one
1 cm scale bar and one stroke weight. Each choice shows the drawing, the plain-language label
(from the Simple question) and the technical term; a screen reader also gets a written
description of the drawing. The base has its own drawing for *Can't tell*: a stem snapped off
above the soil, so a base left in the ground is not confused with an observed bare base. Every
drawing is marked `review: "draft"` until someone checks it.

All choices are real buttons with `aria-pressed`, usable by keyboard and touch, and keyboard
focus stays on the choice after the page updates. *Show pictures* switches to text-only
choices; the setting is kept in the shared link, which is how the field test compares the two.

*What should I examine next?* (both routes) picks the unanswered trait whose answer would
leave the smallest expected share of the sections and species still in play, explains which
sections each answer would point to, offers **Skip — I can't check this** (skips are kept in the
link and never filter anything), and never suggests a microscope or reagent trait unless *I
have a microscope / reagents* is ticked.

## Taxonomy

Placement follows **Cui et al. 2018** (*Fungal Diversity* 91: 5–230), still the framework
used by recent work: *Amanita* in three subgenera and eleven sections —

| subgenus | sections |
|---|---|
| *Amanita* (inamyloid) | Amanita, Amarrendiae, Caesareae, Vaginatae |
| *Amanitina* (amyloid) | Amidella, Arenariae, Phalloideae, Roanokenses, Strobiliformes, Validae |
| *Lepidella* (amyloid) | Lepidella (narrow sense: *A. vittadinii*, *A. thiersii* and allies) |

— and subfamily **Limacelloideae** with *Limacella*, *Limacellopsis*, *Catatrama* and
*Zhuliangomyces*. The source site uses the same scheme; each taxon's placement is read from
its page breadcrumb, never inferred.

## Provenance of this repository

The project was built in a cloud workspace that was later reset. The app, all five data
files, the README and QA_FINDINGS were recovered exactly, and the three `build_*` scripts
were rewritten to reproduce them byte for byte. The pilot's scraper, extractor and coder
tests were lost and have been **rewritten** for the dikarya.us mirror (which needs no
headless browser); the pilot's raw captures (`raw/`) were not recovered, but their provenance
snippets survive in `matrix.json` until the first crawl replaces those six taxa.

## Quick start

**Just look at the prototype:** open `web/amanita_key.html` in any browser. No server,
no install. It opens on the mode picker; after that there are three tabs — *Simple*,
*Advanced* (the full key) and *QA / coding* (the review grid). The URL hash carries both the
mode and the selections, so a shared link reopens in the route the sender was using; links
made before the two-mode split still open into the full key.

**Rebuild the app after changing the vocabulary, the section priors or the template:**

```bash
python3 pipeline/build_characters.py   # vocabulary + tiers  -> characters.json, vocab.json
python3 pipeline/build_sections.py     # section priors + Simple questions -> sections.json
python3 pipeline/build_illustrations.py # drawn choices -> illustrations.json
python3 pipeline/build_release.py      # release.json, field_audit.json, FIELD_COVERAGE.md, index.html
python3 pipeline/build_review_queue.py # review_queue.json, web/review_queue.html, REVIEW_QUEUE.md
python3 pipeline/build_web.py          # -> web/amanita_key.html
python3 tests/check_build.py           # confirm the committed build matches its sources
python3 tests/verify_ui.py             # headless checks (pip install playwright; playwright install chromium)
npm install && npm test                # engine + release checks (Node 18+, Playwright)
```

`npm test` runs the release checks from the action plan: reordering answers leaves the
rankings and candidate sets unchanged, clearing an answer restores the previous result,
missing values never exclude, conflicting sections stay inspectable, both routes show the
same evidence for the same answers, and the edibility warning is visible in both routes. It
also reproduces the Caesareae example (skirt + loose sac + deeply grooved margin) against the
frozen pilot and checks every taxon's match / conflict / not-described counts.

`build_sections.py` fails the build if a section trait or a Simple-mode question names a
character that does not exist, if a Simple question is not a field-tier character, or if no
section profile uses it.

**Crawl and code new taxa:**

```bash
pip install -r scraper/requirements.txt   # just beautifulsoup4
python3 scraper/scrape.py index        # all ~1,280 names + completeness -> data/source_index.json
python3 scraper/scrape.py sections     # adds each name's section from the 11 section pages
python3 scraper/scrape.py crawl        # data/taxa_seed.json -> cache/records.json (5 s/page)
python3 pipeline/extract.py            # cache -> matrix.json / taxa.json / conflicts.json
python3 pipeline/test_coders.py        # run after any change to extract.py or scrape.py
python3 pipeline/build_sections.py && python3 pipeline/build_illustrations.py && python3 pipeline/build_release.py && python3 pipeline/build_review_queue.py && python3 pipeline/build_web.py
python3 tests/check_build.py
```

The 30-taxon crawl takes about three minutes. Pages are cached in `cache/html/` (git-ignored),
so re-running `extract.py` after a coder change needs no network: `scrape.py crawl --offline`.

### The source: the dikarya.us mirror

Descriptions are read from **https://dikarya.us/amanitaceae/**, a static mirror of
amanitaceae.org. Each taxon has a plain URL (`/amanitaceae/pages/amanita-phalloides/`) and
the full `technical` tab is already in the page HTML, one `td#description___<field>___<id>___technical`
cell per field — so `scrape.py` is plain HTTP + HTML parsing. The home page lists every name
with a *detailed / partially detailed / incomplete* tag, and each section page lists its
members, which is how the seed list and the full-scale crawl are chosen.

Run the crawl on a machine with open internet (your computer): the cloud build sandbox's
network is allow-listed and cannot reach the site. `scrape.py` honours robots.txt and a 5 s
crawl-delay, identifies itself, and caches every page so each taxon is fetched once.

---

## Live site and PR previews

GitHub Pages serves the `gh-pages` branch, which two workflows write to:

- `.github/workflows/deploy-pages.yml` publishes `main` to the site root on every merge:
  https://bthorson1029.github.io/amanitaceae-synoptic-key/
- `.github/workflows/pr-preview.yml` publishes each open pull request to
  `.../amanitaceae-synoptic-key/pr-preview/pr-<number>/`, posts that link on the PR, and
  removes it when the PR closes. Try a change in the browser there before merging.

Pages settings: *Source = Deploy from a branch*, *Branch = gh-pages / (root)*.

## Data model

`matrix.json` — `taxonId → { characterId → cell }`, where a cell is:

```jsonc
{
  "value": "amyloid",              // string, list (catN), {min,max} (num), or bool
  "conf":  "type|high|low|med",    // from source text colour (see below)
  "src":   "…source snippet…",     // provenance for QA
  "by":    "regex|keyword|breadcrumb|regex-fulltext",   // coding method
  "loc":   "stipe › universal veil",   // where in the description the snippet was read
  "flag":  "review|uncertain-number|vocab-review"   // optional, surfaces in QA
}
```

In the released data (the app, after `review.py` applies `reviews.json`) a reviewed cell also
carries `"review": {"status", "reviewer", "date", "note"}`, and a corrected one keeps the
machine reading under `"machine"`. `taxa.json` records each taxon's `source_fields`, the parts
of the description that exist on the source page, so a missing cell can be told apart as
"the source is silent" or "the source says something the coder did not read".

**Absent cell = unknown.** We never write `value:false`. Numeric cells may include
`ext_min`/`ext_max` (the parenthetical extremes in the source’s `(min-) low – high (-max)`
notation); the range-overlap filter uses the widest available bounds.

**Confidence from source colour** (confirmed on the mirror, where it is `<font color=…>`;
`scrape.py` reads it per text node, `extract.py` gives a cell the colour of the text it was
read from):

| markup on the mirror | meaning (per the pages' own intro notes) | `conf` |
|---|---|---|
| `magenta` (lavender on the live site) | data from a type study / the protolog | `type` |
| default (black) | Tulloss revision | `high` |
| `olive` | specimen not thoroughly examined; data missing or uncertain | `low` |

Text containing an unknown marker (`??`, `t.b.d.`) is always `low`.

(In the six-taxon pilot, cells captured in-session had no colour and defaulted to `med`; since
the 30-taxon crawl every cell carries its source colour.)

## Reviewing the data

Reviewer decisions live in `data/reviews.json`, separate from the machine coding in
`data/matrix.json`. `extract.py` rewrites the matrix on every crawl; it never touches the
reviews, and the build applies them on top, so **a clean rebuild reproduces every
correction**. `pipeline/test_coders.py` checks that (`corrections_survive_a_clean_rebuild`).

**The review queue (pilot audit).** Open `web/review_queue.html` (on the live site:
`/web/review_queue.html`). It lists all 240 field cells in the order to take them:

1. conflicting cells, 2. cells whose source has text but nothing was coded,
3. high-impact exclusions (a coded value that would exclude the taxon on its own section's
   typical answer, a flagged value, or one a hand-written draft questions),
4. the remaining coded values, 5. gaps where the source page has no text at all.

Each cell shows the taxon, the character, the full source passage and where it sits in the
description, the machine value with its confidence and coder, any flag or conflict, earlier
decisions, and a **draft**. Drafts are suggestions and change nothing: some are written by
hand with a rationale, the quoted source words and references (in `proposals` in
`reviews.json`); the rest come from rules (accept a clean reading, confirm an empty source).
Pick *accept*, *correct* (with a value from the vocabulary), *reject*, *confirm missing* or
*defer* (with the reason), add a rationale and references, and save. Choices stay in the
browser until you **Export decisions**, then record them:

```bash
python3 pipeline/merge_reviews.py ~/Downloads/reviews-0.2.1-2026-12-20.json
python3 pipeline/build_release.py && python3 pipeline/build_review_queue.py && python3 pipeline/build_web.py
```

`merge_reviews.py` validates everything before writing, replaces a changed decision (the old
one moves to `history`) and drops the answered drafts. `REVIEW_QUEUE.md` then shows coverage
by character and section before and after review, with confirmed values, confirmed gaps,
rejections and deferrals counted separately.

A decision can also be written by hand, as one entry of `reviews`:

```jsonc
{ "taxon": "amanita_jacksonii", "character": "volva_form",
  "decision": "accept",              // accept | correct | reject | confirm-missing | defer
  "basis": {"value": ["saccate membranous"],   // the machine value you looked at
            "source_sha": "…"},                // the passage hash (the queue fills this in)
  "reviewer": "Bryce", "date": "2026-12-20", "note": "matches the source",
  "refs": ["https://dikarya.us/amanitaceae/pages/amanita-jacksonii/"] }
```

`correct` also needs a `value` from the vocabulary; `reject` removes the value (the taxon
becomes *unknown* for that character, never a false negative); `correct`, `reject` and
`defer` need a note. **Source changes reopen decisions:** if a later crawl reads a different
value from the one in `basis`, or the source passage no longer hashes to `basis.source_sha`,
the decision shows as **needs-re-review** (a correction or rejection keeps its effect while it
waits). A correction that can newly exclude a taxon (it removes a state, flips a yes/no or
codes an empty cell) is listed as needing a second reviewer until `second_review` names one;
the first reviewer cannot be their own second. The build fails with a clear message on an
unknown taxon, character or state. `python3 tests/test_review_queue.py` checks the whole loop
on a copy of the data: two rebuilds are byte-identical, an edited source passage flags exactly
the decisions read from it, and re-merging an export changes nothing.

---

## Names, concepts and unresolved groups

`data/taxon_concepts.json` (editorial, hand-curated) separates four things the matrix runs
together:

- **Concepts** (`TC-####`): a name as circumscribed by one source. Each id is opaque and permanent.
- **Names** (`TN-####`): formal, provisional, temporary codes such as sp-T31, lineage
  codes such as sp. jack5, informal group labels, synonyms and misapplications.
- **Sourced relationships** (`TR-####`): each one is dated.
- **Vouchers**: each one keeps its full determination history.

A key row points at a concept through `key_taxon`. When that concept sits in a complex that
field characters cannot resolve, both routes report **the complex** as the result. They say
why and list the members the dataset does not code.

`pipeline/concepts.py` validates the registry and holds the revision operations: `rename`,
`split`, `determine` and `add_collection`. They are append-only. A rename keeps the concept
id, so voucher links follow it automatically. A split keeps old vouchers at the coarser level
until someone re-determines them. There is deliberately **no equivalence predicate**.
Similarity is recorded as `compared_with` and never moves a result. `unverified` links are
shown to experts and never used.

```bash
python3 pipeline/concepts.py          # validate + report
python3 tests/test_concepts.py        # name change, split, merge, unresolved collection
python3 tests/verify_concepts_ui.py   # app and pipeline agree; complex-level result in both routes
```

The pilot is the *A. jacksonii* complex. `docs/jacksonii-complex-review.md` gives the cases
for expert review: sp-T31, sp-S10 and the questions only a human reviewer can answer.

## Attribution & licence

Character data is derived from **amanitaceae.org** — the *Studies in the Amanitaceae* website
of **R. E. Tulloss, Zhu L. Yang, et al.** Data reuse for this project was cleared with
attribution. The source content is Creative Commons; every taxon page is linked back to its
source in the app (per-taxon drawer → "source description ↗") and every coded value keeps a
source snippet. Please preserve this attribution in any deployment.

Descriptions are crawled from the dikarya.us mirror of that site. Taxon names are
cross-checked against Index Fungorum / MycoBank / GBIF. Do **not** hit MushroomObserver’s
`/api2/` (robots-disallowed); the species list comes from the source's own index page.

## Production web stack (next phase)

The pilot prototype is intentionally a single dependency-free HTML file so it runs instantly.
The intended production build is **Vite + Svelte + Tailwind**, deployable to GitHub Pages /
Netlify / Cloudflare Pages, loading `data/*.json` at runtime. The filtering engine in
`app.template.html` (`evaluate` / `cellMatch` / `scoreSections` / `bucketBySection` /
`rankSections` / `suggestNext`) is the reference implementation to port. `render()` computes
one view model and hands it to both `renderKey()` and `renderSimple()` — keep that shape when
porting, it is what guarantees the two routes agree.
