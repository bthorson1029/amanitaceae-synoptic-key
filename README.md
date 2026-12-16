# Amanitaceae — Interactive Synoptic Key

A free, public, browser-only **multi-access (synoptic) key** for the fungal family
Amanitaceae. Select whatever characters you can observe, in any order, and the list of
matching taxa narrows in real time. Identify by elimination from multiple angles — the
opposite of a fixed dichotomous key.

**The answer is a *section* first, species second.** Most people identifying an Amanita in
the field have no microscope, and field characters alone place a collection in its section
with high accuracy. So the app ranks **sections** by how well they fit your selections and
lists the candidate species *inside* each section — rather than dumping a flat species list
and asking you about amyloidity.

**Two routes, one engine.** The app opens on a mode picker. *Just tell me the group* is a
fixed eight-question checklist in plain English — every question answerable holding the
mushroom, every row skippable — and answers with the section plus every candidate species
inside it. *Full character key* is the specialist route: all 33 characters across every
tier, numeric ranges, per-cell provenance and the QA grid. Both write into the same
selection object and run the same `evaluate()` / `rankSections()`, so they cannot disagree
and you can switch mid-identification without losing an answer.

**This repository is the pilot milestone: a working end-to-end slice on 6 taxa.** The app,
its data and the build chain are complete and reproducible. Part of the extraction toolchain
is not in the repo yet — see [What is not in this repo yet](#what-is-not-in-this-repo-yet).

> ⚠️ **Not an edibility guide.** Several Amanitaceae are deadly. This is a research
> identification aid; never use it to decide whether a mushroom is safe to eat.

---

## The three non-negotiable rules (and where they live in the code)

1. **Order-independent filtering.** The candidate set is recomputed from the *full set of
   active selections* on every change — no decision tree. → `web/app.template.html`,
   `evaluate()`.
2. **Missing data never eliminates.** If a taxon has no value for a character you filtered
   on, it stays a candidate (flagged *unknown-kept*), never dropped. → `cellMatch()` returns
   `'unknown'`, which never increments the mismatch count.
3. **The data is the product.** Every coded cell carries a source snippet, a coding method,
   and a confidence. → produced by `pipeline/extract.py` (not yet restored — see below);
   every cell's provenance is visible in the QA tab and the per-taxon drawer.

Rule 2 is applied at the **section** level too: a section profile that says nothing about a
character you selected scores `0` for it — never a penalty — and a section that conflicts is
*demoted*, never removed. Its candidate species stay on the page and stay clickable.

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

---

## Repository layout

```
data/
  characters.json   # LOCKED controlled vocabulary: 34 characters, 20 primary ★, each with a tier
  vocab.json        # flat lookup, character id -> type + allowed states (generated)
  taxa.json         # per-taxon records: name, placement, source URL, completeness
  matrix.json       # taxonId -> characterId -> {value, conf, src, by, flag?}  (source-derived)
  conflicts.json    # extraction conflicts/flags awaiting human QA
  sections.json     # EDITORIAL section profiles + Simple-mode questions — priors, never filters
pipeline/
  build_characters.py  # emits characters.json + vocab.json   (edit the vocabulary + tiers here)
  build_sections.py    # emits sections.json                   (section priors + Simple questions)
  build_web.py         # inlines data/*.json into the template -> one self-contained HTML file
web/
  app.template.html    # the app (vanilla JS, no build step); data goes in at one placeholder
  amanita_key.html     # BUILT prototype — open this in a browser
tests/
  check_build.py       # fails if sections.json or amanita_key.html is stale vs its sources
  verify_ui.py         # headless browser checks of both routes and all three rules
QA_FINDINGS.md         # what the pilot proved, and the decisions waiting on review
```

`characters.json`, `taxa.json` and `conflicts.json` each wrap their array in a single key of
the same name (`{"characters": [...]}`); `matrix.json` and `sections.json` are bare objects.

## What is not in this repo yet

The project was built in a cloud workspace that was later reset. The app, all five data
files, the README and QA_FINDINGS were recovered exactly. The three `build_*` scripts were
rewritten and are verified: run in order, they reproduce the recovered `characters.json`,
`sections.json` and published `amanita_key.html` **byte for byte** (`tests/check_build.py`
holds them to that).

These existed in the pilot and are **not** restored yet:

| missing | what it did | effect of the gap |
|---|---|---|
| `scraper/scrape.py` + `requirements.txt` | headless Playwright crawl of the source's `technical` tab, colour → confidence, 5 s crawl-delay, fetch-once cache | cannot crawl new taxa |
| `pipeline/extract.py` | regex + keyword coders: source field text → `matrix.json` with provenance | cannot code new taxa; the 6 coded taxa are intact |
| `pipeline/test_coders.py` | 19 synthetic full-text cases for the widened keyword coders | no regression check on the coders |
| `data/taxa_seed.json` | the approved 30-taxon pilot seed list with source slugs | next crawl's target list |
| `raw/` | compact source captures used to seed the 6 pilot taxa | provenance snippets survive in `matrix.json` |

Nothing in the current app depends on them. They are needed for the next phase (the 30-taxon
crawl), and will be restored from the original pilot archive or rewritten against the spec
in this README.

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
python3 pipeline/build_web.py          # -> web/amanita_key.html
python3 tests/check_build.py           # confirm the committed build matches its sources
python3 tests/verify_ui.py             # headless checks (pip install playwright; playwright install chromium)
```

`build_sections.py` fails the build if a section trait or a Simple-mode question names a
character that does not exist, if a Simple question is not a field-tier character, or if no
section profile uses it.

**Crawl and code new taxa** — needs the pieces listed under *What is not in this repo yet*:

```bash
pip install -r scraper/requirements.txt && playwright install chromium
python3 scraper/scrape.py      # writes cache/records.json (+ raw HTML), fetch-once, 5 s delay
python3 pipeline/extract.py    # cache -> matrix.json / taxa.json / conflicts.json
python3 pipeline/test_coders.py
python3 pipeline/build_sections.py && python3 pipeline/build_web.py
```

### Why the crawl runs "on your computer", not in the build sandbox

The source (`amanitaceae.mushroomobserver.org`) is JavaScript-rendered: the plain URL returns
only a shell, and the description is injected after the page calls
`tabChoice('technical')` / `xajax_setSessionVariable('tabChoice','technical')`. `scrape.py`
reproduces exactly that and then reads the rendered DOM.

During the pilot build the crawl could **not** run in the cloud sandbox — its network egress
is allow-listed to package registries only, so the source returns HTTP 403 at the proxy.
`WebFetch` reaches the site but sees only the JS shell. The working path was to drive a real
browser. `scrape.py` is the headless, scalable version of that; run it on a machine with open
internet (your laptop, or a Cowork task started **On your computer**). It honours a 5 s
crawl-delay, identifies the crawler, and caches every page so each taxon is fetched once.

---

## Data model

`matrix.json` — `taxonId → { characterId → cell }`, where a cell is:

```jsonc
{
  "value": "amyloid",              // string, list (catN), {min,max} (num), or bool
  "conf":  "type|high|low|med",    // from source text colour (see below)
  "src":   "…source snippet…",     // provenance for QA
  "by":    "regex|keyword|breadcrumb|regex-fulltext",
  "flag":  "review|uncertain-number|vocab-review"   // optional, surfaces in QA
}
```

**Absent cell = unknown.** We never write `value:false`. Numeric cells may include
`ext_min`/`ext_max` (the parenthetical extremes in the source’s `(min-) low – high (-max)`
notation); the range-overlap filter uses the widest available bounds.

**Confidence from source colour** (confirmed on the live pages; `scrape.py` reads it per node):

| rendered colour | rgb | meaning | `conf` |
|---|---|---|---|
| lavender / magenta | ~rgb(170,153,255) | protolog / type data | `type` |
| black | rgb(0,0,0) | Tulloss revision | `high` |
| olive / green | ~rgb(17,153,0) | uncertain / to-be-done | `low` |

Pilot fixtures captured in-session carry no per-field colour, so their cells default to
`med` — that is why the QA grid currently shows most pilot cells as "low-confidence": they
are awaiting the colour signal that the full `scrape.py` run supplies.

---

## Attribution & licence

Character data is derived from **amanitaceae.org** — the *Studies in the Amanitaceae* website
of **R. E. Tulloss, Zhu L. Yang, et al.** Data reuse for this project was cleared with
attribution. The source content is Creative Commons; every taxon page is linked back to its
source in the app (per-taxon drawer → "source description ↗") and every coded value keeps a
source snippet. Please preserve this attribution in any deployment.

Taxon names are cross-checked against Index Fungorum / MycoBank / GBIF. Do **not** hit
MushroomObserver’s `/api2/` (robots-disallowed); the seed list uses the sanctioned nightly
`names` dump filtered to Amanitaceae.

## Production web stack (next phase)

The pilot prototype is intentionally a single dependency-free HTML file so it runs instantly.
The intended production build is **Vite + Svelte + Tailwind**, deployable to GitHub Pages /
Netlify / Cloudflare Pages, loading `data/*.json` at runtime. The filtering engine in
`app.template.html` (`evaluate` / `cellMatch` / `scoreSections` / `bucketBySection` /
`rankSections` / `suggestNext`) is the reference implementation to port. `render()` computes
one view model and hands it to both `renderKey()` and `renderSimple()` — keep that shape when
porting, it is what guarantees the two routes agree.
