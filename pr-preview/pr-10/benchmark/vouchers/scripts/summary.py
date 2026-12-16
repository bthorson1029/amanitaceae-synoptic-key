import os as _os
HERE=_os.path.dirname(_os.path.abspath(__file__))
ROOT=_os.path.dirname(_os.path.dirname(_os.path.dirname(HERE)))

import json
from collections import Counter
r = json.load(open(_os.path.join(_os.path.dirname(HERE), "voucher_candidates.json")))
taxa = json.load(open(_os.path.join(ROOT, "data", "taxa.json")))["taxa"]
st = json.load(open(_os.path.join(HERE, "cache")+"/build_stats.json"))
supp = json.load(open(_os.path.join(HERE, "cache")+"/supp/query_log.json"))
L = []; A = L.append
A("# Amanitaceae DNA-supported voucher CANDIDATES (unreviewed)\n")
A("Generated 2026-12-16 from cached iNaturalist API v1 responses. **Candidates only**: no morphological traits were coded, no photos were examined, every row has `condition=unreviewed` and `proposed_finest_rank` marked `(needs review)`. Human experts must score traits blind and confirm IDs.\n")
A("Files: `voucher_candidates.csv` / `voucher_candidates.json` (one row per iNat observation). Scripts: `benchmark/vouchers/scripts/` (fetch_inat.py, fetch_supp.py, fetch_places.py, resolve_taxa.py, build.py, summary.py); raw responses cached in `benchmark/vouchers/scripts/cache/` (not committed).\n")
cls = Counter(x["record_class"] for x in r)
A(f"## Totals\n\n- Rows (observations): **{len(r)}**; distinct collection_groups: **{len({x['collection_group'] for x in r})}**")
A(f"- in_key=true: **{sum(x['in_key']=='true' for x in r)}**; in_key=false: **{sum(x['in_key']=='false' for x in r)}**")
for k, v in cls.most_common(): A(f"  - record_class `{k}`: {v}")
A(f"- Extra observations added only because they share a collection (voucher / MO number / GenBank accession) with a selected obs: {st['n_dupe_added']}")
A(f"- Quality grade: {dict(Counter(x['quality_grade'] for x in r))}")
gb = [x for x in r if x["genbank_accession"]]
A(f"- Rows with a GenBank accession recorded on iNat: {len(gb)}; verified to exist via NCBI esummary (nuccore): {sum(x['genbank_verified']=='true' for x in gb)}; not found: {sum(x['genbank_verified']=='false' for x in gb)}")
A(f"- Rows with a voucher/fungarium/MO number: {sum(bool(x['voucher_number']) for x in r)}; with MO URL: {sum(bool(x['mo_url']) for x in r)}")
A(f"- Licenses: {dict(Counter(x['obs_license'] for x in r))} (only links are stored, no photos)\n")
A("## In-key taxa (30 in data/taxa.json)\n\n| key_taxon_id | key name | section | rows | collections | iNat name(s) matched | regions |\n|---|---|---|---|---|---|---|")
for t in taxa:
    rows = [x for x in r if x["key_taxon_id"] == t["id"]]
    names = sorted({f"{x['reference_identification']} ({x['reference_rank']})" for x in rows})
    regs = sorted({f"{x['region_country']}/{x['region_state']}" for x in rows})
    A(f"| {t['id']} | {t['name']} | {t['section'] or '-'} | {len(rows)} | {len({x['collection_group'] for x in rows})} | {'; '.join(names) or '**none found**'} | {'; '.join(regs)} |")
A("\nKey taxa with **zero** DNA-barcoded iNat candidates: " + ", ".join(k for k, v in st["shortfall"].items() if v == 0) + ".")
A("Key taxa with fewer than 6: " + ", ".join(f"{k} ({v})" for k, v in st["shortfall"].items() if v) + ".\n")
A("## By section\n\nIn-key rows use `key_section` (taxa.json, Cui et al. 2018); out-of-key rows use the iNat section ancestor (`inat_section`, blank where iNat has none, e.g. Limacella/Zhuliangomyces/Saproamanita or unplaced taxa).\n\n| section | in-key rows | out-of-key rows |\n|---|---|---|")
secs = sorted({x["key_section"] for x in r if x["in_key"] == "true"} | {x["inat_section"] or "(none)" for x in r if x["in_key"] == "false"})
for s in secs:
    A(f"| {s} | {sum(x['key_section']==s for x in r if x['in_key']=='true')} | {sum((x['inat_section'] or '(none)')==s for x in r if x['in_key']=='false')} |")
A("\n## Out-of-key taxa\n\n| class | community taxon | rows |\n|---|---|---|")
for (c, n), v in sorted(Counter((x["record_class"], x["reference_identification"]) for x in r if x["in_key"] == "false").items()):
    A(f"| {c} | {n} | {v} |")
A("\n## Regions\n\n| country | rows |\n|---|---|")
for k, v in Counter(x["region_country"] or "(obscured/unknown)" for x in r).most_common(): A(f"| {k} | {v} |")
A("\nUS/Canada states: " + ", ".join(f"{k} {v}" for k, v in Counter(x["region_state"] for x in r if x["region_country"] in ("United States", "Canada")).most_common()) + "\n")
A("""## Exact API queries

1. Main pool (all Amanitaceae obs with the `DNA Barcode ITS` field, any quality grade; paginated by id; 46 pages, 9,027 obs; 7,698 research grade):
   `https://api.inaturalist.org/v1/observations?taxon_id=118249&field%3ADNA%20Barcode%20ITS=&per_page=200&order_by=id&order=asc&id_above=<last id>`
   (taxon 118249 = Amanitaceae; `taxon_name=Amanitaceae` returned 0 so taxon_id was used. The `/v1/observation_fields` endpoint does not exist (404), so field ids were read from `ofvs` in observations.)
2. Key taxon name resolution: `https://api.inaturalist.org/v1/taxa?q=<name>&per_page=10` (see cache/key_taxa_inat.json).
3. Supplementary search for thin/absent key taxa with other DNA fields (`Genbank Accession Number`, `GenBank number (URL)`, `ITS sequence`, `DNA Barcode ITS #2`, `BOLD ID`, `DNA Barcode ITS`):
   `https://api.inaturalist.org/v1/observations?taxon_id=<id>&field%3A<field name>=&per_page=200` -- found nothing beyond the main pool for caesarea, pantherina, umbrinella, arenaria, virosa, strobiliformis, vittadinii (all 0). Full log: cache/supp/query_log.json.
4. Place names: `https://api.inaturalist.org/v1/places/<id,id,...>?per_page=200` (admin_level 0 = country, 10 = state).
5. Taxon ancestors for section labels: `https://api.inaturalist.org/v1/taxa/<id,id,...>`.
6. GenBank check: `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=nuccore&retmode=json&id=<acc,acc,...>&tool=amanita-key-benchmark` (records existence + organism name only).

Rate limits respected (iNat ~1.1 s between requests, NCBI ~0.4 s); User-Agent `amanita-key-benchmark/0.1`.

Observation fields used (id): DNA Barcode ITS (2330), Genbank Accession Number (7555), GenBank number (URL) (4191), Voucher Number(s) (2863), Voucher Number (8257), Accession Number (3347), Herbarium Name (9539), Herbarium Catalog Number (9540/9541), Voucher Specimen Taken (1162), Mushroom Observer URL (5005), Provisional Species Name (10675), Barcode Inferred Species or Name (20740), Species Name Override (20259), ID Update Needed (21348).

## Selection rules

- `reference_identification` = iNat community taxon (taken from identifications when it differs from the observation taxon; if no community taxon, the observation taxon is used and noted).
- In-key match = community taxon name equal to the key name or an iNat synonym (Saproamanita thiersii for A. thiersii; Zhuliangomyces glischrus for Limacella glischra; Amanita junquillea for A. gemmata because iNat lists gemmata as its synonym); `complex`-rank matches (A. crocea, A. ceciliae, A. rubescens, A. flavoconia) used only as fallback; `match_note` records what was matched. Casual-grade excluded.
- Ranking: research grade, barcode-inferred name agreeing with community taxon, no `ID Update Needed=Yes`, GenBank accession, voucher number, MO link; then spread over distinct country/state, observers and collections (max 6 per key taxon, 3 per lookalike, 2 per provisional).
- In-key candidates whose `Barcode Inferred Species or Name` names a different taxon were **excluded from the in-key set**; up to 2 per key taxon are listed as `discordant_out_of_key` (in_key=false) because they are useful hard cases.
- collection_group: union-find over the whole 9,027-obs pool on GenBank accession, MO observation number, voucher / herbarium catalog numbers (bare numbers and short codes are scoped to the observer to avoid collisions), and iNat-URL voucher links. Other observations of a selected collection were added next to it with the same group id.

## Limits and caveats

- iNat community ID is crowd consensus, not independent expert review; many identifiers rely on the same DNA results.
- Presence of the DNA Barcode ITS field does **not** mean the sequence matches the name; the sequence was not re-analysed here. `Barcode Inferred Species or Name` is a user-entered field. GenBank "verified" only means the accession exists in nuccore; its organism name is recorded but not reconciled.
- The DNA-barcoded pool is overwhelmingly North American (MycoMap/FunDiS). Several key taxa are Eurasian/Australasian and have **no** candidates (caesarea, pantherina, vaginata (iNat has no species-level A. vaginata, only provisional segregates), grauiana, umbrinella, pseudovolvata (only the N. American provisional 'pseudovolvata', listed out-of-key), sagittaria, arenaria, virosa (N. American A. amerivirosa listed as lookalike), strobiliformis, vittadinii, hemibapha (the one obs has community taxon at section Caesareae), ceciliae (only discordant complex-level obs)).
- Name-concept mismatches need expert decisions: iNat 'Amanita muscaria' (species level) and 'Amanita rubescens'/'Amanita flavoconia' records are mostly North American / New Zealand and may not correspond to the key's var. muscaria / var. rubescens / var. flavoconia concepts; A. muscaria var. guessowii (A. amerimuscaria) and subsp. flavivolvata were treated as out-of-key lookalikes. Several taxa the brief listed as lookalikes (jacksonii, crocea, cokeri, bisporigera, abrupta, onusta, thiersii, ravenelii, flavoconia) are actually in the key and were treated as in-key.
- `photo_count` and `obs_license` are as of fetch; obscured coordinates leave country/state blank. Duplicate-collection detection depends on what observers typed into fields and can both miss and (rarely) over-merge links; groups whose members disagree on community taxon are flagged in `notes`.
""")
open(_os.path.join(_os.path.dirname(HERE), "SUMMARY.md"), "w").write("\n".join(L))
print("\n".join(L)[:4000])
