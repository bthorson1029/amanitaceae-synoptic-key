# Benchmark baseline — `self_consistency_v0`

> **This is an engine self-consistency check, not an accuracy measure.** Every case is a key taxon described by its own coded source description, so the result is circular. It tests whether the engine and the editorial section profiles agree with the matrix, and how much the ranking depends on the base and the annulus. Accuracy needs blind-scored, DNA-supported vouchers (see `benchmark/REVIEW_PROTOCOL.md`).

Where a description codes several states for one character, the case selects all of them, as a user unsure between states would. That can earn support from more than one section.

**Performance claims are limited to the evaluated sample below.** Failure classes are heuristic first passes and are provisional until a person reviews them.

| | |
|---|---|
| Dataset version | `self_consistency_v0` |
| App build | `web/amanita_key.html` sha256 `bed5f27c9008`, commit `90ebcb5` |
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
- **Single-candidate results**: reported three ways, never as one figure. *Single* = exactly one candidate species remains. *Zero-support single* = that candidate has no documented match (it remains only because data are missing); the interface leads with "Insufficient evidence for a species identification". *Looks definitive* = one candidate with documented matches, shown without that lead. A single survivor is not by itself a definitive identification; up to dataset 0.2.1 the benchmark counted it as one. Out-of-scope cases (taxon absent from the key) should never look definitive.

## Results by input

| Input | n section | Top-1 | Top-1 tied | Top-3 | Top-3 tied | n species | Retained | False elim. | Zero-support survivors |
|---|---|---|---|---|---|---|---|---|---|
| field | 27 | 52% | 30% | 70% | 30% | 30 | 100% | 0% | 7% |
| full | 27 | 52% | 15% | 78% | 19% | 30 | 100% | 0% | 3% |
| field_base_masked | 27 | 37% | 37% | 67% | 26% | 30 | 100% | 0% | 7% |
| field_annulus_masked | 27 | 44% | 26% | 70% | 26% | 30 | 100% | 0% | 7% |

## Single-candidate results

| Input | n out-of-scope | Single | Zero-support single | Looks definitive | n in-key | Single | Single, correct | Zero-support single | Looks definitive |
|---|---|---|---|---|---|---|---|---|---|
| field | 30 | 0% | 0% | 0% | 30 | 0% | 0% | 0% | 0% |
| full | 30 | 10% | 10% | 0% | 30 | 0% | 0% | 0% | 0% |
| field_base_masked | 30 | 0% | 0% | 0% | 30 | 0% | 0% | 0% | 0% |
| field_annulus_masked | 30 | 0% | 0% | 0% | 30 | 0% | 0% | 0% | 0% |

## Missing-data robustness (vs. field input)

| Mask | cases with a masked trait | Δ top-1 | Δ top-3 | Δ retention | top-1 changed |
|---|---|---|---|---|---|
| field_base_masked | 21 | -15 pts | -4 pts | +0 pts | sc-amanita_grauiana, sc-amanita_sagittaria, sc-amanita_onusta, sc-amanita_flavoconia |
| field_annulus_masked | 22 | -7 pts | +0 pts | +0 pts | sc-amanita_cokeri, sc-amanita_crocea, sc-amanita_ceciliae, sc-amanita_onusta |

## Efficiency

Median answers to a sole correct section lead: **3.0**, over the 16 of 27 cases that reach one. Never reached (11): sc-amanita_vaginata, sc-amanita_gemmata, sc-amanita_umbrinella, sc-amanita_hemibapha, sc-amanita_arenaria, sc-amanita_bisporigera, sc-amanita_virosa, sc-amanita_abrupta, sc-amanita_strobiliformis, sc-amanita_ravenelii, sc-amanita_thiersii.

## By reference section

| Group | n | thin | Field top-1 | Field top-3 | Full top-1 | Field retained |
|---|---|---|---|---|---|---|
| (none) | 3 | **thin** | — | — | — | 100% |
| Amanita | 3 | **thin** | 67% | 67% | 67% | 100% |
| Amarrendiae | 2 | **thin** | 50% | 100% | 50% | 100% |
| Amidella | 2 | **thin** | 100% | 100% | 100% | 100% |
| Arenariae | 1 | **thin** | 0% | 0% | 0% | 100% |
| Caesareae | 3 | **thin** | 67% | 67% | 67% | 100% |
| Lepidella | 2 | **thin** | 0% | 100% | 0% | 100% |
| Phalloideae | 3 | **thin** | 33% | 33% | 33% | 100% |
| Roanokenses | 3 | **thin** | 33% | 67% | 33% | 100% |
| Strobiliformes | 2 | **thin** | 0% | 50% | 0% | 100% |
| Vaginatae | 3 | **thin** | 67% | 67% | 67% | 100% |
| Validae | 3 | **thin** | 100% | 100% | 100% | 100% |

## By specimen condition

| Group | n | thin | Field top-1 | Field top-3 | Full top-1 | Field retained |
|---|---|---|---|---|---|---|
| description-derived | 30 |  | 52% | 70% | 52% | 100% |

Thinly sampled (n < 5): (none), Amanita, Amarrendiae, Amidella, Arenariae, Caesareae, Lepidella, Phalloideae, Roanokenses, Strobiliformes, Vaginatae, Validae.

## Failures (provisional classification)

| Case | Input | Class | Detail |
|---|---|---|---|
| sc-amanita_cokeri | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_cokeri | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_cokeri | field_base_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_vaginata | field | coverage | no observed character touches the reference section's profile (10 sections tied) |
| sc-amanita_vaginata | full | coverage | no observed character touches the reference section's profile (10 sections tied) |
| sc-amanita_vaginata | field_base_masked | coverage | no observed character touches the reference section's profile (10 sections tied) |
| sc-amanita_vaginata | field_annulus_masked | coverage | no observed character touches the reference section's profile (10 sections tied) |
| sc-amanita_gemmata | field | coverage | no observed character touches the reference section's profile (10 sections tied) |
| sc-amanita_gemmata | full | ranking logic | reference section not sole first (1 ranked above, 2 tied) while the reference species survives |
| sc-amanita_gemmata | field_base_masked | coverage | no observed character touches the reference section's profile (10 sections tied) |
| sc-amanita_gemmata | field_annulus_masked | coverage | no observed character touches the reference section's profile (10 sections tied) |
| sc-amanita_grauiana | field_base_masked | ranking logic | reference section not sole first (2 ranked above, 0 tied) while the reference species survives |
| sc-amanita_umbrinella | field | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_umbrinella | full | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_umbrinella | field_base_masked | ranking logic | reference section not sole first (2 ranked above, 0 tied) while the reference species survives |
| sc-amanita_umbrinella | field_annulus_masked | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_hemibapha | field | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_hemibapha | full | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_hemibapha | field_base_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_hemibapha | field_annulus_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_crocea | field_annulus_masked | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_ceciliae | field_annulus_masked | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_sagittaria | field_base_masked | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| loo-amanita_sagittaria | full | coverage | taxon absent from key; one candidate remains (amanita_vaginata) with no documented match — shown as insufficient evidence |
| sc-amanita_arenaria | field | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_arenaria | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: spore_amyloid |
| sc-amanita_arenaria | field_base_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_arenaria | field_annulus_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_bisporigera | field | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_bisporigera | full | ranking logic | reference section not sole first (1 ranked above, 1 tied) while the reference species survives |
| sc-amanita_bisporigera | field_base_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_bisporigera | field_annulus_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| loo-amanita_bisporigera | full | coverage | taxon absent from key; one candidate remains (amanita_vaginata) with no documented match — shown as insufficient evidence |
| sc-amanita_virosa | field | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_virosa | full | ranking logic | reference section not sole first (0 ranked above, 1 tied) while the reference species survives |
| sc-amanita_virosa | field_base_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_virosa | field_annulus_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_abrupta | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_abrupta | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_abrupta | field_base_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_abrupta | field_annulus_masked | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_onusta | field_base_masked | ranking logic | reference section not sole first (0 ranked above, 1 tied) while the reference species survives |
| sc-amanita_onusta | field_annulus_masked | ranking logic | reference section not sole first (0 ranked above, 1 tied) while the reference species survives |
| sc-amanita_strobiliformis | field | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_strobiliformis | full | ranking logic | reference section not sole first (2 ranked above, 2 tied) while the reference species survives |
| sc-amanita_strobiliformis | field_base_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_strobiliformis | field_annulus_masked | coverage | no observed character touches the reference section's profile (9 sections tied) |
| sc-amanita_ravenelii | field | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_ravenelii | full | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_ravenelii | field_base_masked | ranking logic | reference section not sole first (0 ranked above, 1 tied) while the reference species survives |
| sc-amanita_ravenelii | field_annulus_masked | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
| sc-amanita_flavoconia | field_base_masked | ranking logic | reference section not sole first (0 ranked above, 1 tied) while the reference species survives |
| sc-amanita_thiersii | field | ranking logic | reference section not sole first (2 ranked above, 0 tied) while the reference species survives |
| sc-amanita_thiersii | full | ranking logic | reference section not sole first (2 ranked above, 0 tied) while the reference species survives |
| sc-amanita_thiersii | field_base_masked | ranking logic | reference section not sole first (2 ranked above, 0 tied) while the reference species survives |
| sc-amanita_thiersii | field_annulus_masked | ranking logic | reference section not sole first (3 ranked above, 1 tied) while the reference species survives |
| loo-amanita_thiersii | full | coverage | taxon absent from key; one candidate remains (amanita_vaginata) with no documented match — shown as insufficient evidence |
| sc-amanita_vittadinii | field | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_vittadinii | full | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_vittadinii | field_base_masked | source data or section profile | the reference taxon's own coded value contradicts its section's profile on: annulus_type |
| sc-amanita_vittadinii | field_annulus_masked | ranking logic | reference section not sole first (1 ranked above, 0 tied) while the reference species survives |
