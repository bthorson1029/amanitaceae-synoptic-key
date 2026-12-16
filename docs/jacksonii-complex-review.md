# The *Amanita jacksonii* complex: cases for expert review

Status: **open, needs human experts.** Prepared 2026-12-16 for the pilot of provisional
names and unresolved groups (action plan item 6). Everything here is also encoded in
`data/taxon_concepts.json`. Each answer to a question below becomes one sourced
relationship there; nothing is changed by inference.

## What the key does today

The key has one row for this group: `amanita_jacksonii`. It is coded from the source page's
description, which pools collections from Québec, New England, New York, North Carolina and
Hidalgo (Mexico) and treats *A. tullossii* as a synonym (concept `TC-0002`).

Sánchez-Ramírez et al. (2026) support **seven species** within *A. jacksonii* s.l. They
restrict *A. jacksonii* s.s. to the Appalachian region and eastern Canada, and they unite
lineages *A.* sp. jack5 and jack6 into one species. The abstract says traditional
morphology and standard markers were not enough to separate the species. The study used
exon capture of more than 100 loci.

So when *A. jacksonii* survives in the key, the app now says **"Result stops at the complex:
*Amanita jacksonii* s.l."** It explains why and lists the members the dataset does not code:
sp-T31, sp-S10 (both placements provisional) and jack5 + jack6. It also lists what would
narrow the identification. sp-F11 and sp-AR01 are recorded only as *unverified* candidates,
because the source pages compare them with *A. jacksonii* but do not place them in the
complex. The key does not use them.

We have read only the abstracts of the 2015 and 2026 papers. We have not seen the 2026
lineage table. **No temporary code is mapped to a 2026 lineage here.**

## Evidence on the source pages

| | *A. jacksonii* (page) | sp-T31 | sp-S10 | sp-F11 | sp-AR01 |
|---|---|---|---|---|---|
| Name status | nomen acceptum | cryptonom. temp. | cryptonom. temp. | cryptonom. temp. | cryptonom. temp. |
| Source completeness tag | detailed | detailed | **incomplete** | detailed | detailed |
| Cap | brilliant red to red-orange, orange over striae | brownish red to red-orange; margin quickly yellow, fading to whitish | "bicoloured" (discussion only; no cap description in technical tab) | reddish to yellowish orange disc, yellow over striae | scarlet to dark rust-red |
| Striation | 0.4–0.45 R | not recorded | not recorded | 0.35–0.5 R | striate |
| Stipe decoration | orange felted covering breaking into fibrils and patches | yellow scales | not recorded | yellow appressed patches | **no** red-orange fibrils or squamules (stated as the field separator from *A. jacksonii*) |
| Volva | saccate; small limbus internus, orange above | saccate, tubular; sides of stipe base attached; yellowish limbus internus | not recorded | saccate; **no obvious limbus internus** | saccate, white |
| Spore Q (range; Q′) | 1.20–1.53; 1.33 | 1.33–1.67; 1.49 | 1.39–1.64; 1.51 ⚠ | 1.54–1.88; 1.69 | 1.36–1.58; 1.45 |
| Spore data base | 337 spores / 16 basidiomes / 12 collections | 100/5/2 | 80/2/2, immature + overmature | 40/2/2 | 60/3/1 |
| Localities | QC, ME, CT, MA, NY, NC; Hidalgo | TX (Jasper Co.); **MO (Hawn St. Pk.)** | **MO (Hawn St. Pk.)**; NC; SC | not stated in fields read | not stated in fields read |
| Sequenced vouchers | RET 393-6 (nrITS) | RET 637-9 (nrITS) | RET 797-7 (nrITS, nrLSU) | GenBank deposit by Sánchez et al. | GenBank deposit by Sánchez et al. |

⚠ The source warns that sp-S10's spore data come from one immature collection with giant
spores and one overmature collection with truncated length and Q distributions. Treat its
range as provisional.

## Case 1: *Amanita* sp-S10 (now treated as *A. jacksonii*)

**Update 2026-12-16.** iNaturalist
[Taxonomic Swap 175788](https://www.inaturalist.org/taxon_changes/175788), committed on
2026-08-03, replaced *Amanita* sp. 'S10' ([1679149](https://www.inaturalist.org/taxa/1679149))
with *A. jacksonii* ([204589](https://www.inaturalist.org/taxa/204589)). Its stated basis is
"available genomic data shows conspecificity". It cites iNaturalist flag 823308 and a
dikarya.us job page, and we have not reviewed either of those here. The registry records the
swap as a merge (`TR-0026`, event `TE-0003`). sp-S10 is no longer listed as a separate member
of the complex, and its three vouchers now resolve to *A. jacksonii* sensu iNaturalist
(`TC-0012`).

iNaturalist's *A. jacksonii* is the broad concept. Its observations run from eastern Canada
and the eastern U.S.A. through Mexico to Central America. The 2026 study restricts
*A. jacksonii* s.s. to the Appalachians and eastern Canada, and sp-S10's vouchers come from
Missouri, South Carolina and Raleigh, NC. So the swap places sp-S10 in *A. jacksonii* s.l.
It does not tell us which of the 2026 species sp-S10 belongs to. The registry keeps
iNaturalist's concept separate from the source page's concept and from the 2026 concept until
a source says how they relate.

The notes below describe the source page as it stood before the merge.

**What the source page says can be resolved.** It separates sp-S10 from *A. jacksonii*
by three characters. The cap is bicoloured. The spores are proportionately narrower
(Q′ 1.51 vs 1.33). The margin of the half-opened cap is decurved. The page separates it from
sp-F11 by broader spores, and from sp-AR01 by more yellow on the cap margin.

**What remains uncertain.**
- The technical tab has no gross description of cap, gills or stipe. The key could code
  only spores and ecology, so sp-S10 would always be *Incomplete description* in the key.
- The spore Q ranges of sp-S10 and sp-T31 overlap almost entirely (1.39–1.64 vs 1.33–1.67).
  The S10 data may be distorted by immaturity.
- sp-S10 (now *A. jacksonii* on iNaturalist) and sp-T31 are both recorded from **Hawn State Park, Ste. Genevieve Co.,
  Missouri** (RET 477-1 vs RET 453-1, 516-3, 552-4 and 637-9). Both have caps with a yellow
  margin. Nothing recorded on the pages separates them in the field.

## Case 2: *Amanita* sp-T31

**What the source page says can be resolved.** The page segregated sp-T31 morphologically
from Texas material, using a red-orange cap whose margin quickly turns yellow to whitish,
yellow stipe scales and a tubular volva attached along the sides of the stipe base. The page
says it is morphologically similar to sp-AR01, sp-F11 and *A. jacksonii*. One Missouri
collection (RET 637-9) was nrITS-sequenced.

**What remains uncertain.**
- Gills, odour and taste are not recorded.
- It is not recorded which 2026 lineage holds sp-T31, or whether that lineage also holds
  sp-S10.
- Its spore Q overlaps with sp-S10 and sp-AR01. Against *A. jacksonii* the overlap is only
  partial: Q 1.33–1.53 is shared.

## What the key's characters can and cannot do here

- **Can (field):** separate sp-AR01 from *A. jacksonii* by stipe decoration. That needs a
  colour qualifier for `stipe_surface`, which the locked vocabulary does not have.
- **Can (micro, partly):** separate sp-F11 from *A. jacksonii* by spore Q, which barely
  overlaps (1.54 vs 1.53). The other pairs overlap.
- **Cannot:** separate sp-T31 from former sp-S10 with anything recorded. sp-T31 is still an
  active taxon on iNaturalist ([1679152](https://www.inaturalist.org/taxa/1679152)), so if
  sp-S10 is *A. jacksonii*, this is now a sp-T31 vs *A. jacksonii* question.
- **Vocabulary gaps:** the vocabulary has no state for a "margin a different colour from the
  disc" (bicoloured cap) and no character for the limbus internus. Both distinguish members
  on the source pages. Adding them is a vocabulary change and needs Bryce's decision.
- **Data issue found on the way (now fixed):** the matrix used to code *A. jacksonii*'s volva
  as `limbate collar`, read from "limbus internus", and its striation as `short-striate`.
  That excluded it under the classic Caesar's observation of a sac and a deeply grooved
  margin. The field-data audit (PR #7) corrected both through `data/reviews.json`.

## Questions for reviewers

1. **Lineage mapping.** Which species in Sánchez-Ramírez et al. 2026 hold sp-T31 (RET 637-9),
   sp-S10 (RET 797-7), sp-F11 and sp-AR01? Which hold the Hidalgo material on the
   *A. jacksonii* page?
2. **sp-S10 = *A. jacksonii*.** iNaturalist Swap 175788 rests on genomic data (flag 823308
   and a dikarya.us job). Does that data place sp-S10 in *A. jacksonii* s.s. of 2026, or only
   in the broad sense? Given that, does any field or microscopic character separate sp-T31 from
   *A. jacksonii* at Hawn State Park, where both are now recorded?
3. **sp-F11 and sp-AR01.** Should they be placed in *A. jacksonii* s.l.? They stay
   *unverified* until a source says so.
4. **The key's *A. jacksonii* row.** Should it be recoded from *A. jacksonii* s.s. material
   only (Appalachians and eastern Canada)? The other option is to keep it as the broad
   concept and leave the complex-level result as the endpoint.
5. **2015 vs 2026 circumscription.** Is the 2015 "North American Caesar's mushroom species
   complex" the same group as *A. jacksonii* s.l. of 2026, or a broader one? The registry
   compares them but does not equate them.

## How answers get recorded

Each answer becomes a relationship in `data/taxon_concepts.json` with its source (paper,
page or dated personal communication) and a revision date. `pipeline/concepts.py` refuses
a relationship without both. It has no "same as" predicate, so an equivalence has to be
expressed as a sourced merge, split or name change. Those revisions are append-only, so
voucher links made before them stay traceable. `tests/test_concepts.py` exercises a name
change, a split, a merge and an unresolved collection against this registry.

## Sources

- R. E. Tulloss et al., amanitaceae.org (dikarya.us mirror), retrieved 2026-12-16:
  [A. jacksonii](https://dikarya.us/amanitaceae/pages/amanita-jacksonii/),
  [sp-T31](https://dikarya.us/amanitaceae/pages/amanita-sp-t31/),
  [sp-S10](https://dikarya.us/amanitaceae/pages/amanita-sp-s10/),
  [sp-F11](https://dikarya.us/amanitaceae/pages/amanita-sp-f11/),
  [sp-AR01](https://dikarya.us/amanitaceae/pages/amanita-sp-ar01/).
- Sánchez-Ramírez S, Tulloss RE, Margaritescu S, Piñero D, Moncalvo JM. 2026. Phylogenomic
  species delimitation reveals distinct pace and mode of lineage evolution in *Amanita
  jacksonii*. *Mol. Phylogenet. Evol.* 218: 108575.
  [doi:10.1016/j.ympev.2026.108575](https://doi.org/10.1016/j.ympev.2026.108575) (abstract read).
- Sánchez-Ramírez S, Tulloss RE, et al. 2015. In and out of refugia: historical patterns of
  diversity and demography in the North American Caesar's mushroom species complex.
  *Mol. Ecol.* 24: 5938–5956. [doi:10.1111/mec.13413](https://doi.org/10.1111/mec.13413)
  (abstract read).
- Cui Y-Y, Cai Q, Tang L-P, Liu J-W, Yang ZL. 2018. The family Amanitaceae: molecular
  phylogeny, higher-rank taxonomy and the species in China. *Fungal Diversity* 91: 5–230.
