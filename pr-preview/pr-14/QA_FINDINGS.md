# QA findings — for Bryce

Two parts: the audit of the current release (dataset 0.2.0, 30 taxa, December 2026), then the
findings of the earlier six-taxon pilot, kept unchanged below as history. Counts here are a
snapshot; the live numbers are in `FIELD_COVERAGE.md` and `data/release.json`.

## Release 0.2.0 field-data audit (2026-12-16)

**Scope.** The eight field characters of the Simple route (ring, volva, cap-margin
striation, cap veil remnants, bulb, flesh colour change, appendiculate margin, cap colour)
across all 30 taxa: 240 cells. Every cell now has a machine status and a review
status in `data/field_audit.json`, and `FIELD_COVERAGE.md` tabulates them by character and
section, with each unresolved gap listed.

**Coder errors found and fixed.** Reading every coded field cell beside its source snippet
turned up systematic mis-codings, each now a named regression case in
`pipeline/test_coders.py`:

| error | taxa affected | fix |
|---|---|---|
| "nonsulcate" matched *sulcate* → coded long-striate/sulcate | cokeri, onusta, thiersii, vittadinii | negation guard; now nonstriate, flagged for review |
| striation "(0.4R - 0.45R)" not parsed → coded short-striate | jacksonii (+3 flagged needlessly) | R-fractions parsed in every written form; extremes ignored |
| "limb" of a saccate volva and "limbus internus" read as a limbate collar | caesarea, jacksonii, crocea, sagittaria, pseudovolvata, rubescens | a sac description stays saccate; "limbus" is not "limb" |
| bulb shape taken by fixed priority, not by the source's first shape | muscaria, pantherina, onusta | first-stated shape wins (marginate still overrides) |
| bulb "lacking" left uncoded and flagged | pseudovolvata, vittadinii, *L. glischra* | coded `none` |
| a membranous skirt that "collapses" coded fragile | caesarea, muscaria, flavoconia, rubescens, porphyria, umbrinella | skirt/pendent/membranous checked before fragile words |
| "exannulate" in the stipe-context clause missed | sagittaria | the whole stipe text is searched |
| reddening by oxidation and slow browning missed | sagittaria, ravenelii | patterns added |
| a membranous "limbate volva" coded limbate collar only, so answering "loose sac" excluded the death cap (found by the benchmark, fixed in 0.2.1) | phalloides | coded both saccate membranous and limbate collar, flagged for your vocabulary decision |

**Effect on the Caesareae example.** With a distinct skirt, a loose basal sac and a deeply
grooved margin, the reviewed build left only empty-description taxa (*A. hemibapha* among them):
*A. caesarea* and *A. jacksonii* were excluded by coder errors. *A. jacksonii* now matches all
three. *A. caesarea* is still excluded because its source page says "short-striate", which is
what the source states, not a coding error.

**Still unresolved** (listed in `FIELD_COVERAGE.md`):

- **Generic warts on the cap** (pantherina, umbrinella, ceciliae, rubescens, flavoconia): the
  locked vocabulary has no state for warts that are not conical/pyramidal. This is the §3
  vocabulary decision below and needs you, not a coder change.
- **Nonsulcate margins** (4 taxa) are coded nonstriate but flagged. Six draft proposals in
  `data/reviews.json › proposals` suggest accepting these and two short-striate readings; they
  change nothing until you accept them.
- **No source text**: 73 field cells
  belong to taxa whose source page has no macroscopic description. They need a better source,
  not a reviewer.
- **Not one cell has been reviewed by a person yet.** The format for recording decisions is in
  README › Reviewing the data.

**What has not been checked.** Characters outside the eight field characters, and whether
the eight are the right ones, were out of scope. Nothing here measures identification
accuracy.

---

# Historical: six-taxon pilot findings (July 2026)

*Kept as written at the time. The pilot's six taxa were re-crawled in the 30-taxon dataset;
statements below about coverage, truncated snippets and `med` confidence describe the pilot,
not the current release.*

What the pilot proved, what needs your eyes, and what resisted extraction. Everything below
is source-derived; open `web/amanita_key.html` → **QA / coding** tab to see each cell beside
its source snippet.

## Pilot dataset

6 taxa captured from the source this session, chosen to span the space:

| taxon | subgenus / section | amyloid | completeness | role |
|---|---|---|---|---|
| Amanita cokeri | Amanitina / Roanokenses | amyloid | 70% | rich Lepidelloid |
| Amanita caesarea | Amanita / Caesareae | inamyloid | 46% | rich, clamps present |
| Amanita muscaria | Amanita / Amanita | inamyloid | 42% | rich, red cap |
| Amanita phalloides | Amanitina / Phalloideae | amyloid | 42% | rich, near-monographic |
| Amanita vaginata | Amanita / Vaginatae | — | 6% | **stub** (source is near-empty) |
| Limacella glioderma | Limacella | — | 0% | **stub** (different genus) |

The remaining 24 seed taxa are crawled by `scraper/scrape.py` on a machine with open internet.

## 1. Confirmed facts (de-risked)

- **Colour → confidence** is real and machine-readable: lavender `rgb(170,153,255)` = type data,
  olive `#190` = uncertain/t.b.d., black = revision. Wired into `scrape.py`’s `dominantConf()`.
- **The `technical` tab loads** via `tabChoice('technical')` and is a clean `label → value`
  table — parsed directly, no fragile HTML scraping needed.
- **Unknown markers appear exactly as the brief predicted** and are all handled:
  `t.b.d.` (phalloides universal veil), `not recorded` (caesarea odor, muscaria taste),
  `not described` (cokeri partial veil), and — notably — `??` *inside a measurement*
  (caesarea stipe width `24?? - 28 mm`, which we keep but tag `flag:"uncertain-number"`).

## 2. Conflicts / gotchas you should know about

- **Amyloidity substring trap.** `"amyloid"` is a substring of `"inamyloid"`/`"nonamyloid"`.
  A naive `contains("amyloid")` mis-codes inamyloid taxa as amyloid, and cokeri’s full text
  contains *both* words. `extract.py` uses word-boundary logic and raises a `spore_amyloid`
  conflict when both appear near the spore description. **Please spot-check amyloidity after the
  full crawl** — it is the single most important primary character.
- **Multi-value cells are real and kept.** phalloides odor is coded `["none","sweet/nauseous"]`
  because the source says “none or sickeningly sweet”. caesarea cap colour spans white→red
  (it has an albino form). This is correct `catN` behaviour, not a bug — but worth confirming
  you want both values retained rather than a “primary” value chosen.
- **Source colour codes** (`8A8`, `5R 4.4/16.0`, Munsell) are captured into
  `pileus_color.source_color_codes` for the expert/detail view only, per your spec.

## 3. Ambiguous vocabulary — decisions for you

- **`annulus_type` vs the `partial veil` row.** On the source, the `partial veil` row often
  describes *tissue microstructure* (“filamentous, undifferentiated hyphae…”), not the ring’s
  gross morphology (skirt / fragile / double). The macroscopic ring is described elsewhere
  (frequently within `stipe`). Result: `annulus_type` coded 0/4 in the pilot. **Decide the
  authoritative source field for annulus morphology** so I can map it correctly.
- **`volva_form` keyword overlap.** “conical/pyramidal warts” vs the generic
  “friable-floccose patches/warts” both match on *wart*. Current logic prefers the specific one,
  but the wording is inconsistent across authors. Worth a controlled re-read of the veil vocab.
- **`context_color_change`.** Words like “unchanging” live in `pileus`/`stipe context`, but
  “reddening/yellowing” are sometimes only implied by the epithet or discussion. Low recall (1/4).

## 4. Fields that resisted extraction in the pilot

Coverage across the 4 rich taxa (from the coverage script):

- **Capture-cap artifacts** (the in-session capture truncated fields to ~150 chars and skipped a
  couple of rows; the full `scrape.py` run will largely fix these): `basidia_spore_number` 0/4,
  `koh_pileus` 0/4, `spore_shape` 1/4, `spore_q` 1/4, `pileus_surface` 1/4, `stipe_surface` 1/4.
  These are present in the full text; they just fell outside the pilot snippet window.
- **Vocabulary/mapping gaps** (need the decisions in §3, not just more text): `annulus_type` 0/4,
  `annulus_position` 0/4, `bulb_form` 0/4, `uv_remnants_pileus` 0/4, `pileus_striation` 0/4.
  `bulb_form` and `pileus_striation` in particular need a keyword pass against the full `stipe`
  and `pileus` fields — the terms exist but my pilot keyword lists are conservative.

## 5. Data-honesty confirmation

- Two of six pilot taxa are effectively empty on the source. This matches your expectation that
  the *usable* pool is a fraction of the total. The **completeness meter** and **“well-described
  only” toggle** in the app both work off the real `completeness` score, and empty stubs stay
  candidates (correctly) until a character they *do* have rules them out — see the *Identify* demo:
  filtering to section Phalloideae leaves phalloides (a match) **and** Limacella glioderma
  (unknown-kept), never silently dropping the stub.

## 6. Keyword vocabulary widened (update)

The coders for the under-extracted primaries were substantially widened:
`pileus_striation`, `bulb_form`, `volva_form`, `uv_remnants_pileus`, `annulus_type`,
plus `pileus_surface`, `stipe_surface`, `context_color_change`, and `spore_shape`.
Highlights:

- **annulus** now reads the ring’s own sentence out of *both* the `partial veil` and `stipe`
  fields (skipping the tissue-microstructure noise), and recognises skirt / pendulous /
  fragile / evanescent / exannulate wording.
- **bulb** only codes when a shape word is present; a bare “bulb” raises a QA flag instead of
  guessing (this is why cokeri now emits a `bulb_form` flag — its stipe snippet ends at
  “bulb larg…”).
- **volva/warts**: generic “warts” with no conical/pyramidal qualifier raises a flag rather
  than being force-fit, since the LOCKED vocab has no generic-warts state (your §3 decision).

Because the pilot fixtures are truncated at ~150 chars/field, most of this new recall only
shows up against full text — so I added **`pipeline/test_coders.py`**, a synthetic test that
feeds full-text-style wording through the coders and asserts the expected codings
(**19/19 passing**). That is the evidence the widening works; run it after any coder change.
*(The pilot's `test_coders.py` and `extract.py` were lost in a workspace reset and have been
rewritten for the dikarya.us mirror; the new `test_coders.py` keeps every trap above as a named
case — see README › Provenance of this repository.)*
Pilot completeness is unchanged (the words simply aren’t in the truncated snippets), but the
two new QA flags (cokeri bulb, and a generic-warts case) now surface correctly.

## 7. Section-first restructure — and the one thing that needs your review

The app now answers with a **section** first and lists species inside it. Three pieces:

- **Tiers on every character** (`build_characters.py` → `characters.json`): `field` 21,
  `chem` 2, `micro` 9, `derived` 2. The panel opens on field characters; microscopy and the
  taxonomic characters (`subgenus`, `section`) collapse behind an *"I have a microscope /
  reagents"* toggle. The "try next" hint multiplies each character's information gain by a
  tier factor (`micro` ×0.12 with the scope off), so it keeps asking questions you can
  actually answer in the woods.
- **Section scoring** (`build_sections.py` → `sections.json`): nine section profiles, each a
  short list of weighted traits. A selection that intersects a trait scores `+w`; one that
  misses it scores `−w`; a selection on a character the profile says nothing about scores
  `0`. Sections sort `fits → partial → unrated → atypical`, then by net score.
- **Demotion, not elimination.** A conflicting section drops into a compact block —
  *"Unlikely given your selections — ranked down, not ruled out"* — with its candidate species
  still listed and still clickable. Rule 2 holds at the section level exactly as it does at
  the taxon level.

> ⚠️ **These profiles are editorial priors written by me, not data pulled from the source.**
> They live in their own file, are labelled `status:"prior"`, never touch `matrix.json`, and
> never remove a taxon. Each carries a `review:` note. **Please read them.** The most likely
> place I have it wrong is the weighting — a `w:3` trait is asserting "this is nearly
> diagnostic for the section", and that is a claim you are far better placed to judge.

One profile bug already surfaced and is fixed: `sect. Roanokenses` originally rejected
*conical/pyramidal warts*, which demoted it on a selection that *A. cokeri* — our only
Roanokenses taxon — genuinely shows. Roanokenses now accepts warty veils at `w:2`, with a
note that the trait alone cannot separate it from `sect. Lepidella`. The two now correctly
tie on "pyramidal warts + rooting base" and the app says so ("close with sect. Roanokenses —
add another character to separate them"). **`sect. Arenariae` is marked PROVISIONAL** — five
traits, deliberately low-weighted, and the profile I am least confident in.

Verified headlessly (Playwright, no page errors): order-independence holds for both the
candidate set *and* the section ranking across three orderings; `Limacella glioderma`
(0 coded characters) and `A. vaginata` (2) both stay `kept` under section filtering; the
amatoxin banner fires on Phalloideae; the scope toggle opens the micro band.

## 8. Two routes — and the wording that now needs your ear

The app opens on a picker: *Just tell me the group* or *Full character key*. The simple route
is eight questions on one screen, each skippable, each written the way you would ask someone
holding the mushroom rather than the way the vocabulary is written:

| controlled term | what the simple route says |
|---|---|
| `annulus_type: membranous skirt` | "Yes — a distinct skirt" |
| `volva_form: saccate membranous` | "A loose bag or cup you can put a finger into" |
| `volva_form: limbate/collared` | "A collar with a free rim on top of the bulb" |
| `pileus_striation: long-striate/sulcate` | "Deeply grooved, well in from the rim" |
| `bulb_form: fusiform-rooting` | "Tapering into a deep root" |
| `uv_remnants_pileus: conical/pyramidal warts` | "Hard pointed warts" |

**These glosses are mine, and they are the part of this most likely to be subtly wrong.**
The technical term is on hover for every chip, so nothing is hidden — but a beginner will
key on my sentence, not on your vocabulary. Please read the eight prompts and the ~40 state
labels in `SIMPLE_QUESTIONS` (`pipeline/build_sections.py`) and correct anything that would
mislead in the field. The two I am least sure of: *"A collar with a free rim on top of the
bulb"* for `limbate/collared`, and *"Swelling abruptly, like a spinning top"* for
`abruptly-bulbous` — both are trying to convey a shape distinction that really wants a
drawing rather than a sentence.

The answer panel keeps rule 2 visible in plain language: the leading group is stated with
its common name first, **every** candidate species in it is listed (not a sample), sections
that fit less well appear as runners-up with their species, and conflicting sections sit in
*"Unlikely, but not ruled out"* with their species still clickable. A species kept only
because it has no recorded value says so in words — *"it has no recorded value for something
you answered, so it stays on the list"* — rather than showing a bare `unknown-kept` badge.

Verified headlessly for both routes: the picker opens first with the tab bar hidden; the
checklist renders all 8 rows with an explicit *"Not sure / can't tell"* chip that is selected
by default and clears the row when clicked; the Simple answer panel is order-independent
across three orderings; unknown-kept taxa (`A. vaginata`, `Limacella glioderma`) stay on the
Simple page; Simple → Advanced carries every selection and both routes name the same leading
section; a shared URL reopens in the same mode with the same answers; and pre-modes links
still open into the full key. No page errors.

## Suggested QA order

Work the ★ primaries first, section by section, low-confidence filter on:
`spore_amyloid` → `section`/`subgenus` → `volva_form` → `annulus_type` → `pileus_color`/`striation`
→ `host_family`. Everything else is secondary.
