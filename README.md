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

**This repository is the pilot milestone: a working end-to-end slice on 6 taxa,** with the
full crawl → code → build toolchain in place for the next step, a 30-taxon test crawl
covering all eleven sections of Cui et al. 2018 (`data/taxa_seed.json`).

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
   and a confidence. → produced by `pipeline/extract.py`;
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
  taxa_seed.json    # the taxa the next crawl fetches (slugs on the source site)
  source_index.json # every name on the source, with its completeness tag (scrape.py index)
  characters.json   # LOCKED controlled vocabulary: 34 characters, 20 primary ★, each with a tier
  vocab.json        # flat lookup, character id -> type + allowed states (generated)
  taxa.json         # per-taxon records: name, placement, source URL, completeness
  matrix.json       # taxonId -> characterId -> {value, conf, src, by, flag?}  (source-derived)
  conflicts.json    # extraction conflicts/flags awaiting human QA
  sections.json     # EDITORIAL section profiles + Simple-mode questions — priors, never filters
  taxon_concepts.json # EDITORIAL concepts, names, sourced relationships, vouchers (see below)
scraper/
  scrape.py            # dikarya.us mirror -> cache/records.json  (index / sections / crawl)
pipeline/
  extract.py           # cache/records.json -> matrix.json, taxa.json, conflicts.json
  test_coders.py       # regression tests for the parser and every coder (no network)
  build_characters.py  # emits characters.json + vocab.json   (edit the vocabulary + tiers here)
  build_sections.py    # emits sections.json                   (section priors + Simple questions)
  build_web.py         # inlines data/*.json into the template -> one self-contained HTML file
  concepts.py          # validates taxon_concepts.json; rename / split / resolve_voucher / key_result
web/
  app.template.html    # the app (vanilla JS, no build step); data goes in at one placeholder
  amanita_key.html     # BUILT prototype — open this in a browser
tests/
  fixtures/            # trimmed real source pages used by test_coders.py
  check_build.py       # fails if sections.json or amanita_key.html is stale vs its sources
  verify_ui.py         # headless browser checks of both routes and all three rules
QA_FINDINGS.md         # what the pilot proved, and the decisions waiting on review
```

`characters.json`, `taxa.json` and `conflicts.json` each wrap their array in a single key of
the same name (`{"characters": [...]}`); `matrix.json` and `sections.json` are bare objects.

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
python3 pipeline/build_web.py          # -> web/amanita_key.html
python3 tests/check_build.py           # confirm the committed build matches its sources
python3 tests/verify_ui.py             # headless checks (pip install playwright; playwright install chromium)
```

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
python3 pipeline/build_sections.py && python3 pipeline/build_web.py && python3 tests/check_build.py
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

**Confidence from source colour** (confirmed on the mirror, where it is `<font color=…>`;
`scrape.py` reads it per text node, `extract.py` gives a cell the colour of the text it was
read from):

| markup on the mirror | meaning (per the pages' own intro notes) | `conf` |
|---|---|---|
| `magenta` (lavender on the live site) | data from a type study / the protolog | `type` |
| default (black) | Tulloss revision | `high` |
| `olive` | specimen not thoroughly examined; data missing or uncertain | `low` |

Text containing an unknown marker (`??`, `t.b.d.`) is always `low`.

Pilot fixtures captured in-session carry no per-field colour, so their cells default to
`med` — that is why the QA grid currently shows most pilot cells as "low-confidence": they
are awaiting the colour signal that the full `scrape.py` run supplies.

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
