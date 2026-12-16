"""Build candidate voucher list from cached iNat pages (+ NCBI esummary + iNat taxa ancestors).
Run: python3 -I benchmark/vouchers/scripts/build.py
No morphological traits are coded; only metadata/ID fields are recorded."""
import os as _os
HERE=_os.path.dirname(_os.path.abspath(__file__))
ROOT=_os.path.dirname(_os.path.dirname(_os.path.dirname(HERE)))

import json, re, os, gzip, csv, time, sys, urllib.request, urllib.parse
from collections import defaultdict, Counter
sys.path.insert(0, HERE)
from load import load_all

UA = "amanita-key-benchmark/0.1"
CACHE = _os.path.join(HERE, "cache")+""
OUT = _os.path.dirname(HERE)
os.makedirs(OUT, exist_ok=True)

taxa = json.load(open(_os.path.join(ROOT, "data", "taxa.json")))["taxa"]
TAXA = {t["id"]: t for t in taxa}
places = {int(k): v for k, v in json.load(open(f"{CACHE}/places.json")).items()}

# key taxon id -> list of (iNat name, rank set, match note)
KEY_MATCH = {
    "amanita_phalloides": [("Amanita phalloides", {"species"}, "exact name")],
    "amanita_muscaria": [("Amanita muscaria", {"species"}, "exact name (species level)"),
                         ("Amanita muscaria muscaria", {"subspecies", "variety"}, "iNat infraspecific A. muscaria subsp. muscaria")],
    "amanita_caesarea": [("Amanita caesarea", {"species"}, "exact name")],
    "amanita_cokeri": [("Amanita cokeri", {"species"}, "exact name")],
    "amanita_vaginata": [("Amanita vaginata", {"species", "variety"}, "exact name")],
    "limacella_glioderma": [("Limacella glioderma", {"species"}, "exact name")],
    "amanita_pantherina": [("Amanita pantherina", {"species", "variety"}, "exact name")],
    "amanita_gemmata": [("Amanita gemmata", {"species"}, "exact name"),
                        ("Amanita junquillea", {"species"}, "iNat treats A. gemmata as synonym of A. junquillea")],
    "amanita_grauiana": [("Amanita grauiana", {"species"}, "exact name")],
    "amanita_umbrinella": [("Amanita umbrinella", {"species"}, "exact name")],
    "amanita_jacksonii": [("Amanita jacksonii", {"species"}, "exact name")],
    "amanita_hemibapha": [("Amanita hemibapha", {"species"}, "exact name")],
    "amanita_crocea": [("Amanita crocea", {"species"}, "exact name"),
                       ("Amanita crocea", {"complex"}, "iNat 'Amanita crocea' complex (coarser than species)")],
    "amanita_ceciliae": [("Amanita ceciliae", {"species"}, "exact name"),
                         ("Amanita ceciliae", {"complex"}, "iNat 'Amanita ceciliae' complex (coarser than species)")],
    "amanita_pseudovolvata": [("Amanita pseudovolvata", {"species"}, "exact name")],
    "amanita_sagittaria": [("Amanita sagittaria", {"species"}, "exact name")],
    "amanita_arenaria": [("Amanita arenaria", {"species"}, "exact name")],
    "amanita_bisporigera": [("Amanita bisporigera", {"species"}, "exact name")],
    "amanita_virosa": [("Amanita virosa", {"species"}, "exact name")],
    "amanita_abrupta": [("Amanita abrupta", {"species"}, "exact name")],
    "amanita_onusta": [("Amanita onusta", {"species"}, "exact name")],
    "amanita_strobiliformis": [("Amanita strobiliformis", {"species"}, "exact name")],
    "amanita_ravenelii": [("Amanita ravenelii", {"species"}, "exact name")],
    "amanita_rubescens": [("Amanita rubescens", {"species"}, "exact name (species level; key = var. rubescens)"),
                          ("Amanita rubescens", {"complex"}, "iNat 'Amanita rubescens' complex (coarser; may be a N. American segregate)")],
    "amanita_flavoconia": [("Amanita flavoconia", {"species"}, "exact name (species level; key = var. flavoconia)"),
                           ("Amanita flavoconia", {"complex"}, "iNat 'Amanita flavoconia' complex (coarser; may be a provisional segregate)")],
    "amanita_thiersii": [("Saproamanita thiersii", {"species"}, "synonym: iNat uses Saproamanita thiersii for A. thiersii")],
    "amanita_vittadinii": [("Saproamanita vittadinii", {"species"}, "synonym: iNat uses Saproamanita vittadinii")],
    "limacella_glischra": [("Zhuliangomyces glischrus", {"species"}, "synonym: iNat uses Zhuliangomyces glischrus for L. glischra")],
    "zhuliangomyces_subillinitus": [("Zhuliangomyces subillinitus", {"species"}, "exact name")],
    "amanita_porphyria": [("Amanita porphyria", {"species"}, "exact name")],
}
# names usable in barcode-inferred-name fallback (when community taxon is coarser than species)
KEY_ALIASES = {k: {n.lower() for n, _, _ in v} | {TAXA[k]["name"].lower()} for k, v in KEY_MATCH.items()}
KEY_ALIASES["limacella_glischra"].add("limacella glischra")
KEY_ALIASES["amanita_thiersii"].add("amanita thiersii")

# Out-of-key lookalikes / near relatives (iNat community taxon name -> note)
LOOKALIKES = {
    "Amanita sp. 'amerirubescens'": "lookalike of A. rubescens (Tulloss provisional name)",
    "Amanita rubescens alba": "iNat infraspecific of A. rubescens (N. American white form); not var. rubescens",
    "Amanita brunnescens": "Validae lookalike",
    "Amanita lavendula": "Validae lookalike (= A. citrina var. lavendula sensu lato)",
    "Amanita citrina": "Validae near relative",
    "Amanita ocreata": "Phalloideae destroying-angel lookalike",
    "Amanita amerivirosa": "Phalloideae lookalike of A. virosa (N. American segregate)",
    "Amanita muscaria guessowii": "iNat var. guessowii (= A. amerimuscaria per Tulloss); expert to decide if in-key A. muscaria",
    "Amanita muscaria flavivolvata": "iNat subsp. flavivolvata; expert to decide if in-key A. muscaria",
    "Amanita persicina": "sect. Amanita lookalike",
    "Amanita velosa": "near relative",
    "Amanita frostiana": "sect. Amanita lookalike",
    "Amanita parcivolvata": "sect. Amanita lookalike",
    "Amanita rhacopus": "near relative",
    "Amanita fulva": "Vaginatae lookalike",
    "Amanita arkansana": "Caesareae lookalike of A. jacksonii",
    "Amanita polypyramis": "Lepidella/Roanokenses lookalike",
    "Amanita daucipes": "Lepidella/Roanokenses lookalike",
    "Amanita rhopalopus": "Roanokenses lookalike",
    "Amanita albocreata": "near relative",
    "Saproamanita pruittii": "near relative of S. thiersii",
    "Zhuliangomyces illinitus": "near relative of Z. glischrus / Z. subillinitus",
}
LOOKALIKE_N = 3
PROVISIONALS = ["Amanita sp. 'T31'", "Amanita sp. 'pacificogemmata'", "Amanita sp. 'gemmata-CA01'",
                "Amanita sp. 'vaginata-OR01'", "Amanita sp. 'flavoconia-01'", "Amanita sp. 'flavoconia-03'",
                "Amanita sp. 'abrupta-IN01'", "Amanita sp. 'pseudovolvata'", "Amanita sp. 'muscaria-PNW03'",
                "Amanita sp. 'subcokeri'", "Amanita sp. 'exiguirubescens'", "Amanita sp. 'onusta-MI01'",
                "Limacella sp. 'glioderma-OR01'", "Zhuliangomyces sp. 'CMP0152'", "Limacella sp. 'L-IL01'"]
PROV_N = 2
KEY_N = 6

def ofv(o, fid):
    return [str(f["value"]).strip() for f in o.get("ofvs", []) if f["field_id"] == fid and f.get("value") not in (None, "")]

def community(o):
    """Return (name, rank, id, source) of community taxon."""
    ct = o.get("community_taxon_id")
    if ct:
        if o.get("taxon") and o["taxon"]["id"] == ct:
            return o["taxon"]["name"], o["taxon"]["rank"], ct, "community"
        for i in o.get("identifications", []):
            if i.get("taxon") and i["taxon"]["id"] == ct:
                return i["taxon"]["name"], i["taxon"]["rank"], ct, "community"
    if o.get("taxon"):
        return o["taxon"]["name"], o["taxon"]["rank"], o["taxon"]["id"], "observation_taxon(no community taxon)"
    return None, None, None, "none"

ACC_RE = re.compile(r"\b([A-Z]{1,2}_?\d{5,8})(?:\.\d+)?\b")
def genbank(o):
    accs = []
    for v in ofv(o, 7555) + ofv(o, 4191):
        for m in ACC_RE.findall(v.upper()):
            if m not in accs:
                accs.append(m)
    return accs

MO_RE = re.compile(r"mushroomobserver\.org/(?:observer/show_observation/|obs/|observations/)?(\d+)", re.I)
def mo_info(o):
    urls = ofv(o, 5005); nums = []
    for u in urls:
        for m in MO_RE.findall(u):
            nums.append(m)
    for v in ofv(o, 2863) + ofv(o, 8257):  # "MO123456" style
        for m in re.findall(r"\bMO[-# ]?(\d{4,7})\b", v, re.I):
            nums.append(m)
    return urls, sorted(set(nums))

def voucher_numbers(o):
    vals = []
    for fid in (2863, 8257, 3347):
        vals += ofv(o, fid)
    hn = ofv(o, 9539)
    for c in ofv(o, 9540) + ofv(o, 9541):
        vals.append(c)
    return vals, hn

def place_info(o):
    country = state = ""
    for p in o.get("place_ids") or []:
        pi = places.get(p)
        if not pi: continue
        if pi["admin_level"] == 0 and not country: country = pi["name"]
        if pi["admin_level"] == 10 and not state: state = pi["name"]
    return country, state

obs = [o for o in load_all() if o.get("taxon")]
OBS = {o["id"]: o for o in obs}
print("obs loaded", len(obs))

# ---------- collection groups (union-find over whole cached set) ----------
parent = {}
def find(x):
    parent.setdefault(x, x)
    while parent[x] != x:
        parent[x] = parent[parent[x]]; x = parent[x]
    return x
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb: parent[ra] = rb
link_reason = defaultdict(set)
for o in obs:
    node = f"obs:{o['id']}"; find(node)
    keys = [f"gb:{a}" for a in genbank(o)]
    _, monums = mo_info(o)
    keys += [f"mo:{n}" for n in monums]
    vals, _ = voucher_numbers(o)
    login = o["user"]["login"]
    for v in vals:
        for m in re.findall(r"inaturalist\.org/observations/(\d+)", v):
            keys.append(f"obs:{m}")
        if "http" in v.lower(): continue
        for part in re.split(r"[;,/]| and ", v):
            p = re.sub(r"\s+", "", part).upper()
            if len(p) < 3 or p in {"YES", "NO", "N/A", "NA", "NONE", "UNKNOWN"}: continue
            # bare numbers / short codes are scoped to the observer to avoid cross-collector collisions
            if p.isdigit() or len(p) < 7:
                keys.append(f"v:{login}:{p}")
            else:
                keys.append(f"v:{p}")
    for k in keys:
        union(node, k); link_reason[node].add(k)
groups = defaultdict(list)
for o in obs:
    groups[find(f"obs:{o['id']}")].append(o["id"])
def dup_ids(oid):
    return [x for x in groups[find(f"obs:{oid}")] if x != oid]

# ---------- scoring ----------
def score(o, cname):
    s = 0
    if o["quality_grade"] == "research": s += 100
    elif o["quality_grade"] == "casual": s -= 200
    bi = [v.lower() for v in ofv(o, 20740) + ofv(o, 20259) + ofv(o, 10675)]
    if cname and any(v == cname.lower() for v in bi): s += 30
    if any(v and cname and v != cname.lower() for v in [x.lower() for x in ofv(o, 20740)]): s -= 40
    if any(v.lower() == "yes" for v in ofv(o, 21348)): s -= 50
    if genbank(o): s += 15
    vals, _ = voucher_numbers(o)
    if vals or any(v.lower().startswith("y") for v in ofv(o, 1162)): s += 10
    if mo_info(o)[0]: s += 3
    s += min(len(o.get("photos", [])), 5)
    if o.get("license_code"): s += 2
    return s

def select(cands, n, used_obs):
    """cands: list of obs (already filtered). Pick up to n spread over regions/users/collections."""
    cands = [o for o in cands if o["id"] not in used_obs]
    cands.sort(key=lambda o: (-o["_score"], o["id"]))
    picked, regions, users, grps = [], set(), Counter(), set()
    for strict in (3, 2, 1, 0):
        for o in cands:
            if len(picked) >= n: break
            if o in picked: continue
            g = find(f"obs:{o['id']}")
            if g in grps: continue
            reg = place_info(o)
            if strict >= 3 and (reg in regions or users[o["user"]["id"]] >= 1): continue
            if strict == 2 and reg in regions: continue
            if strict == 1 and users[o["user"]["id"]] >= 2: continue
            picked.append(o); regions.add(reg); users[o["user"]["id"]] += 1; grps.add(g)
    return picked

for o in obs:
    cn, cr, cid, src = community(o)
    o["_cname"], o["_crank"], o["_cid"], o["_csrc"] = cn, cr, cid, src
    o["_score"] = score(o, cn)

rows_spec = []  # (obs, record_class, key_taxon_id, match_note)
used = set()
shortfall = {}
def norm(n):
    return re.sub(r"\s+", " ", re.sub(r"\b(subsp|var|f)\.\s*", "", n.lower())).strip()
def discordant(o, kid=None):
    """barcode-inferred name present and names something other than the community taxon / key aliases"""
    ok = {norm(o["_cname"] or "")} | ({norm(a) for a in KEY_ALIASES[kid]} if kid else set())
    return [v for v in ofv(o, 20740) if " " in v.strip() and norm(v) not in ok]
held_out = []
for kid, rules in KEY_MATCH.items():
    picked = []
    for name, ranks, note in rules:
        allc = [o for o in obs if o["_cname"] == name and o["_crank"] in ranks and o["quality_grade"] != "casual"]
        cands = [o for o in allc if not discordant(o, kid)]
        held_out += [(o, kid) for o in allc if discordant(o, kid)]
        got = select(cands, KEY_N - len(picked), used)
        for o in got:
            picked.append((o, note)); used.add(o["id"])
        if len(picked) >= KEY_N: break
    if len(picked) < KEY_N:
        # fallback: barcode-inferred / provisional / override name equals key name while community taxon is coarser
        cands = []
        for o in obs:
            if o["_crank"] in ("species", "subspecies", "variety", "form") or o["quality_grade"] == "casual": continue
            vals = {v.lower() for v in ofv(o, 20740) + ofv(o, 10675) + ofv(o, 20259)}
            if vals & KEY_ALIASES[kid]:
                cands.append(o)
        for o in select(cands, KEY_N - len(picked), used):
            picked.append((o, f"matched via barcode-inferred/provisional name field; community taxon is coarser ({o['_cname']}, {o['_crank']})"))
            used.add(o["id"])
    if len(picked) < KEY_N:
        shortfall[kid] = len(picked)
    for o, note in picked:
        rows_spec.append((o, "in_key", kid, note))

# community taxon = key taxon but barcode-inferred name differs: keep up to 2 per key taxon as out-of-key review cases
hk = Counter()
for o, kid in sorted(held_out, key=lambda x: (-x[0]["_score"], x[0]["id"])):
    if o["id"] in used or hk[kid] >= 2: continue
    rows_spec.append((o, "discordant_out_of_key", "", f"community taxon matches key taxon {kid} but barcode-inferred name is '{'; '.join(discordant(o, kid))}'; held out of in-key set pending expert review"))
    used.add(o["id"]); hk[kid] += 1
for name, note in LOOKALIKES.items():
    cands = [o for o in obs if o["_cname"] == name and o["quality_grade"] == "research"]
    for o in select(cands, LOOKALIKE_N, used):
        rows_spec.append((o, "lookalike_out_of_key", "", note)); used.add(o["id"])
for name in PROVISIONALS:
    cands = [o for o in obs if o["_cname"] == name and o["quality_grade"] == "research"]
    for o in select(cands, PROV_N, used):
        rows_spec.append((o, "provisional_out_of_key", "", "provisional (manuscript/herbarium) name; out of key")); used.add(o["id"])

# add other observations of the same collection (duplicates) so they stay together
extra = []
for o, cls, kid, note in rows_spec:
    for d in dup_ids(o["id"])[:3]:
        if d not in used and d in OBS:
            extra.append((OBS[d], cls, kid, note + f"; added as duplicate observation of same collection as obs {o['id']}"))
            used.add(d)
# order: keep group members adjacent
order = []
for spec in rows_spec:
    order.append(spec)
    order += [e for e in extra if find(f"obs:{e[0]['id']}") == find(f"obs:{spec[0]['id']}")]
print("selected", len(order), "of which duplicates added", len(extra))

# ---------- iNat ancestor names for section labels ----------
anc_ids = sorted({a for o, *_ in order for a in (o["taxon"].get("ancestor_ids") or [])} |
                 {o["_cid"] for o, *_ in order if o["_cid"]})
anc_file = f"{CACHE}/ancestors.json"
anc = json.load(open(anc_file)) if os.path.exists(anc_file) else {}
need = [i for i in anc_ids if str(i) not in anc]
for i in range(0, len(need), 30):
    url = "https://api.inaturalist.org/v1/taxa/" + ",".join(map(str, need[i:i + 30]))
    d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120).read())
    for r in d["results"]:
        anc[str(r["id"])] = {"name": r["name"], "rank": r["rank"], "ancestor_ids": r.get("ancestor_ids")}
    time.sleep(1.1)
json.dump(anc, open(anc_file, "w"))
def inat_section(o):
    ids = list(o["taxon"].get("ancestor_ids") or [])
    if o["_cid"] and str(o["_cid"]) in anc:
        ids = list(anc[str(o["_cid"])].get("ancestor_ids") or ids)
    sec = sub = ""
    for a in ids:
        t = anc.get(str(a))
        if not t: continue
        if t["rank"] == "section": sec = t["name"]
        if t["rank"] == "subgenus": sub = t["name"]
    return sub, sec

# ---------- NCBI esummary verification ----------
ncbi_file = f"{CACHE}/ncbi_esummary.json"
ncbi = json.load(open(ncbi_file)) if os.path.exists(ncbi_file) else {}
accs = sorted({a for o, *_ in order for a in genbank(o)})
need = [a for a in accs if a not in ncbi]
for i in range(0, len(need), 50):
    batch = need[i:i + 50]
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?" + urllib.parse.urlencode(
        {"db": "nuccore", "retmode": "json", "id": ",".join(batch), "tool": "amanita-key-benchmark"})
    raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120).read()
    with gzip.open(f"{CACHE}/ncbi_batch_{len(ncbi):05d}_{i:04d}.json.gz", "wb") as f: f.write(raw)
    d = json.loads(raw); res = d.get("result", {})
    found = {}
    for u in res.get("uids", []):
        r = res[u]; found[r["caption"].upper()] = {"organism": r.get("organism", ""), "accessionversion": r.get("accessionversion", ""), "title": r.get("title", "")}
    for a in batch:
        ncbi[a] = found.get(a.replace("_", ""), found.get(a)) or {"missing": True}
    time.sleep(0.4)
json.dump(ncbi, open(ncbi_file, "w"), indent=0)

# ---------- write rows ----------
COLS = ["case_id", "collection_group", "inat_obs_id", "evidence_url", "dna_barcode_present", "genbank_accession",
        "genbank_verified", "genbank_organism", "voucher_number", "mo_url", "region_country", "region_state",
        "place_guess", "observed_on", "reference_identification", "reference_rank", "provisional_name", "in_key",
        "key_taxon_id", "key_section", "proposed_finest_rank", "condition", "photo_count", "obs_license", "notes",
        # extra columns
        "record_class", "quality_grade", "community_taxon_source", "inat_subgenus", "inat_section",
        "barcode_inferred_name", "species_name_override", "id_update_needed", "match_note", ]
gid_map = {}
rows = []
for n, (o, cls, kid, note) in enumerate(order, 1):
    root = find(f"obs:{o['id']}")
    if root not in gid_map: gid_map[root] = f"G{len(gid_map) + 1:04d}"
    acc = genbank(o)
    ver, orgs = "", []
    if acc:
        ver = "true" if all(not ncbi.get(a, {}).get("missing") for a in acc) else "false"
        orgs = [ncbi[a]["organism"] for a in acc if not ncbi.get(a, {}).get("missing")]
    vals, hn = voucher_numbers(o)
    mo_urls, monums = mo_info(o)
    vn = list(dict.fromkeys(vals + [f"MO{m}" for m in monums]))
    country, state = place_info(o)
    cname, crank = o["_cname"], o["_crank"]
    prov = ""
    if "sp. '" in (cname or ""): prov = cname
    else:
        pv = [v for v in ofv(o, 10675) if "'" in v or "sp." in v]
        if pv: prov = pv[0]
    bi = "; ".join(ofv(o, 20740)); so = "; ".join(ofv(o, 20259)); iu = "; ".join(ofv(o, 21348))
    notes = []
    if bi and cname and bi.lower() != cname.lower(): notes.append(f"barcode-inferred name '{bi}' differs from community taxon")
    if iu.lower().startswith("yes"): notes.append("iNat 'ID Update Needed' = Yes")
    if o["quality_grade"] != "research": notes.append(f"quality_grade={o['quality_grade']}")
    if o["_csrc"] != "community": notes.append("no community taxon; observation taxon used")
    if acc and ver == "false": notes.append("GenBank accession not found by NCBI esummary: " + ",".join(a for a in acc if ncbi.get(a, {}).get("missing")))
    if orgs and cname and not any(cname.split(" ")[-1].strip("'").lower()[:6] in og.lower() for og in orgs):
        notes.append(f"GenBank organism '{'; '.join(orgs)}' does not contain community epithet")
    dups = dup_ids(o["id"])
    if dups: notes.append("same collection as obs " + ",".join(map(str, dups)) + " (via " + ",".join(sorted(link_reason[f'obs:{o['id']}']))[:120] + ")")
    if hn: notes.append("herbarium: " + "; ".join(hn))
    if not o.get("license_code"): notes.append("all rights reserved (store link only)")
    notes.append(note)
    sub, sec = inat_section(o)
    t = TAXA.get(kid) if kid else None
    pfr = ("species" if crank in ("species", "subspecies", "variety", "form") else (crank or "")) + " (needs review)"
    rows.append({
        "case_id": f"V{n:04d}", "collection_group": gid_map[root], "inat_obs_id": o["id"],
        "evidence_url": f"https://www.inaturalist.org/observations/{o['id']}", "dna_barcode_present": "true",
        "genbank_accession": ";".join(acc), "genbank_verified": ver, "genbank_organism": "; ".join(orgs),
        "voucher_number": "; ".join(vn), "mo_url": "; ".join(mo_urls), "region_country": country, "region_state": state,
        "place_guess": o.get("place_guess") or "", "observed_on": o.get("observed_on") or "",
        "reference_identification": cname, "reference_rank": crank, "provisional_name": prov,
        "in_key": "true" if cls == "in_key" else "false", "key_taxon_id": kid or "",
        "key_section": (t["section"] or f"(genus {t['genus']}, no section)") if t else "",
        "proposed_finest_rank": pfr, "condition": "unreviewed", "photo_count": len(o.get("photos", [])),
        "obs_license": o.get("license_code") or "all-rights-reserved", "notes": " | ".join(notes),
        "record_class": cls, "quality_grade": o["quality_grade"], "community_taxon_source": o["_csrc"],
        "inat_subgenus": sub, "inat_section": sec, "barcode_inferred_name": bi, "species_name_override": so,
        "id_update_needed": iu, "match_note": note,
    })
gref = defaultdict(set)
for r in rows: gref[r["collection_group"]].add(r["reference_identification"])
for r in rows:
    if len(gref[r["collection_group"]]) > 1:
        r["notes"] += " | WARNING: observations of this collection_group have different community taxa: " + "; ".join(sorted(gref[r["collection_group"]]))
with open(f"{OUT}/voucher_candidates.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)
json.dump(rows, open(f"{OUT}/voucher_candidates.json", "w"), indent=1, ensure_ascii=False)
json.dump({"shortfall": shortfall, "n_rows": len(rows), "n_dupe_added": len(extra)}, open(f"{CACHE}/build_stats.json", "w"))
print("rows", len(rows)); print("shortfall", shortfall)
