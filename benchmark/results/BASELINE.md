# Benchmark baseline — `self_consistency_v0`

> **This is an engine self-consistency check, not an accuracy measure.** Every case is a key taxon described by its own coded source description, so the result is circular. It tests whether the engine and the editorial section profiles agree with the matrix, and how much the ranking depends on the base and the annulus. Accuracy needs blind-scored, DNA-supported vouchers (see `benchmark/REVIEW_PROTOCOL.md`).

Where a description codes several states for one character, the case selects all of them, as a user unsure between states would. That can earn support from more than one section.

**Performance claims are limited to the evaluated sample below.** Failure classes are heuristic first passes and are provisional until a person reviews them.

| | |
|---|---|
| Dataset version | `self_consistency_v0` |
| App build | `web/amanita_key.html` sha256 `719c827b83c4`, commit `f3e9dee` |
| Run date | 2026-12-16 |
| Cases | 60 (30 in-key, 30 simulated out-of-scope by leave-one-out) |
| Filtering | strict (no mismatch tolerance), all taxa (no completeness filter) |
| Base mask | volva_form, bulb_form |
| Annulus mask | annulus_type, annulus_position |
| Efficiency question order | annulus_type, volva_form, pileus_striation, uv_remnants_pileus, bulb_form, context_color_change, margin_appendiculate, pileus_color, pileus_diameter, pileus_surface, lamellae_attachment, lamellae_color, lamellae_spacing, stipe_length, stipe_width, stipe_surface, annulus_position, odor, host_family, region |

## Scoring rules

- **Top-1 / top-3 section**: among cases whose reference section is known and represented (has at least one key taxon), the reference section ranked first / within three by (fit status, net score). Ties on that key are counted separately, never as wins.
- **Retention / false elimination**: among in-key references identified to species, the reference species survives strict filtering / is excluded. *Zero support* = survives with no documented matching character (kept only because data are missing).
- **Efficiency**: answers needed, in the fixed order above and skipping characters the case did not observe, before the reference section first leads alone with a fit or partial status.
- **Robustness**: change in the same cases' metrics when base or annulus characters are withheld (simulated; genuinely missing observations are never counted as masked).
- **Out-of-scope**: for cases whose taxon is absent from the key, the share where exactly one candidate species remains, i.e. the interface implies a definitive identification.

## Results by input

| Input | n section | Top-1 | Top-1 tied | Top-3 | Top-3 tied | n species | Retained | False elim. | Zero-support survivors | n out-of-scope | Definitive ID |
|---|---|---|---|---|---|---|---|---|---|---|---|
| field | 27 | 19% | 30% | 56% | 33% | 30 | 100% | 0% | 7% | 30 | 0% |
| full | 27 | 26% | 22% | 70% | 26% | 30 | 100% | 0% | 3% | 30 | 10% |
| field_base_masked | 27 | 26% | 30% | 44% | 33% | 30 | 100% | 0% | 7% | 30 | 0% |
| field_annulus_masked | 27 | 22% | 30% | 67% | 30% | 30 | 100% | 0% | 7% | 30 | 0% |

## Missing-data robustness (vs. field input)

| Mask | cases with a masked trait | Δ top-1 | Δ top-3 | Δ retention | top-1 changed |
|---|---|---|---|---|---|
| field_base_masked | 20 | +7 pts | -11 pts | +0 pts | sc-amanita_phalloides, sc-amanita_muscaria, sc-amanita_pantherina, sc-amanita_grauiana, sc-amanita_jacksonii, sc-amanita_onusta |
| field_annulus_masked | 21 | +4 pts | +11 pts | +0 pts | sc-amanita_cokeri, sc-amanita_crocea, sc-amanita_ceciliae, sc-amanita_onusta, sc-amanita_rubescens, sc-amanita_flavoconia, sc-amanita_porphyria |

## Efficiency

Median answers to a sole correct section lead: **2.5**, over the 8 of 27 cases that reach one. Never reached (19): sc-amanita_phalloides, sc-amanita_caesarea, sc-amanita_vaginata, sc-amanita_gemmata, sc-amanita_umbrinella, sc-amanita_jacksonii, sc-amanita_hemibapha, sc-amanita_sagittaria, sc-amanita_arenaria, sc-amanita_bisporigera, sc-amanita_virosa, sc-amanita_abrupta, sc-amanita_strobiliformis, sc-amanita_ravenelii, sc-amanita_rubescens, sc-amanita_flavoconia, sc-amanita_thiersii, sc-amanita_vittadinii, sc-amanita_porphyria.

## By reference section

| Group | n | thin | Field top-1 | Field top-3 | Full top-1 | Field retained |
|---|---|---|---|---|---|---|
| (none) | 3 | **thin** | — | — | — | 100% |
| Amanita | 3 | **thin** | 0% | 67% | 33% | 100% |
| Amarrendiae | 2 | **thin** | 50% | 100% | 50% | 100% |
| Amidella | 2 | **thin** | 50% | 50% | 50% | 100% |
| Arenariae | 1 | **thin** | 0% | 0% | 0% | 100% |
| Caesareae | 3 | **thin** | 0% | 33% | 0% | 100% |
| Lepidella | 2 | **thin** | 0% | 50% | 50% | 100% |
| Phalloideae | 3 | **thin** | 0% | 33% | 0% | 100% |
| Roanokenses | 3 | **thin** | 33% | 67% | 33% | 100% |
| Strobiliformes | 2 | **thin** | 0% | 0% | 0% | 100% |
| Vaginatae | 3 | **thin** | 67% | 67% | 67% | 100% |
| Validae | 3 | **thin** | 0% | 100% | 0% | 100% |

## By specimen condition

| Group | n | thin | Field top-1 | Field top-3 | Full top-1 | Field retained |
|---|---|---|---|---|---|---|
| description-derived | 30 |  | 19% | 56% | 26% | 100% |

Thinly sampled (n < 5): (none), Amanita, Amarrendiae, Amidella, Arenariae, Caesareae, Lepidella, Phalloideae, Roanokenses, Strobiliformes, Vaginatae, Validae.

## Failures (provisional classification)

| Case | Input | Class | Detail |
|---|---|---|---|
| sc-amanita_phalloides | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: volva_form |
| sc-amanita_phalloides | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: volva_form |
| sc-amanita_phalloides | field_annulus_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: volva_form |
| sc-amanita_muscaria | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: bulb_form |
| sc-amanita_muscaria | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: bulb_form |
| sc-amanita_muscaria | field_annulus_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: bulb_form |
| sc-amanita_caesarea | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: volva_form, annulus_type |
| sc-amanita_caesarea | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: volva_form, annulus_type |
| sc-amanita_caesarea | field_base_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_caesarea | field_annulus_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: volva_form |
| sc-amanita_cokeri | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: pileus_striation, annulus_type |
| sc-amanita_cokeri | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: pileus_striation, annulus_type |
| sc-amanita_cokeri | field_base_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: pileus_striation, annulus_type |
| sc-amanita_vaginata | field | coverage | no observed character touches the reference section's profile (10 sections tied) |
| sc-amanita_vaginata | full | coverage | no observed character touches the reference section's profile (10 sections tied) |
| sc-amanita_vaginata | field_base_masked | coverage | no observed character touches the reference section's profile (10 sections tied) |
| sc-amanita_vaginata | field_annulus_masked | coverage | no observed character touches the reference section's profile (10 sections tied) |
| sc-amanita_pantherina | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: bulb_form, annulus_type |
| sc-amanita_pantherina | field_annulus_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: bulb_form |
| sc-amanita_gemmata | field | coverage | no observed character touches the reference section's profile (10 sections tied) |
| sc-amanita_gemmata | full | ranking logic | reference section not sole first (1 ranked above, 2 tied) while the reference species survives |
| sc-amanita_gemmata | field_base_masked | coverage | no observed character touches the reference section's profile (10 sections tied) |
| sc-amanita_gemmata | field_annulus_masked | coverage | no observed character touches the reference section's profile (10 sections tied) |
| sc-amanita_grauiana | field_base_masked | ranking logic | reference section not sole first (2 ranked above, 0 tied) while the reference species survives |
| sc-amanita_umbrinella | field | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_umbrinella | full | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_umbrinella | field_base_masked | ranking logic | reference section not sole first (2 ranked above, 0 tied) while the reference species survives |
| sc-amanita_umbrinella | field_annulus_masked | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_jacksonii | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: volva_form |
| sc-amanita_jacksonii | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: volva_form |
| sc-amanita_jacksonii | field_annulus_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: volva_form |
| sc-amanita_hemibapha | field | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_hemibapha | full | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_hemibapha | field_base_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_hemibapha | field_annulus_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_crocea | field_annulus_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: volva_form |
| sc-amanita_ceciliae | field_annulus_masked | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_sagittaria | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: volva_form |
| sc-amanita_sagittaria | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: volva_form |
| sc-amanita_sagittaria | field_base_masked | ranking logic | reference section not sole first (5 ranked above, 0 tied) while the reference species survives |
| sc-amanita_sagittaria | field_annulus_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: volva_form |
| loo-amanita_sagittaria | full | coverage | taxon absent from key, yet one candidate remains (amanita_vaginata) — interface implies a definitive species |
| sc-amanita_arenaria | field | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_arenaria | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: spore_amyloid |
| sc-amanita_arenaria | field_base_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_arenaria | field_annulus_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_bisporigera | field | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_bisporigera | full | ranking logic | reference section not sole first (1 ranked above, 1 tied) while the reference species survives |
| sc-amanita_bisporigera | field_base_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_bisporigera | field_annulus_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| loo-amanita_bisporigera | full | coverage | taxon absent from key, yet one candidate remains (amanita_vaginata) — interface implies a definitive species |
| sc-amanita_virosa | field | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_virosa | full | ranking logic | reference section not sole first (0 ranked above, 1 tied) while the reference species survives |
| sc-amanita_virosa | field_base_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_virosa | field_annulus_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_abrupta | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_abrupta | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_abrupta | field_base_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_abrupta | field_annulus_masked | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_onusta | field_base_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: pileus_striation |
| sc-amanita_onusta | field_annulus_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: pileus_striation |
| sc-amanita_strobiliformis | field | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_strobiliformis | full | ranking logic | reference section not sole first (2 ranked above, 2 tied) while the reference species survives |
| sc-amanita_strobiliformis | field_base_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_strobiliformis | field_annulus_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_ravenelii | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_ravenelii | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_ravenelii | field_base_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_ravenelii | field_annulus_masked | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_rubescens | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_rubescens | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_rubescens | field_base_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_flavoconia | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_flavoconia | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_flavoconia | field_base_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_thiersii | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: pileus_striation |
| sc-amanita_thiersii | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: pileus_striation |
| sc-amanita_thiersii | field_base_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: pileus_striation |
| sc-amanita_thiersii | field_annulus_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: pileus_striation |
| loo-amanita_thiersii | full | coverage | taxon absent from key, yet one candidate remains (amanita_vaginata) — interface implies a definitive species |
| sc-amanita_vittadinii | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: pileus_striation, annulus_type |
| sc-amanita_vittadinii | field_base_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: pileus_striation, annulus_type |
| sc-amanita_vittadinii | field_annulus_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: pileus_striation |
| sc-amanita_porphyria | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: volva_form, annulus_type |
| sc-amanita_porphyria | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: spore_shape, volva_form, annulus_type |
| sc-amanita_porphyria | field_base_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
