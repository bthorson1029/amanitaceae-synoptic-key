"""Resolve key taxon names to iNat taxon ids (cached)."""
import os as _os
HERE=_os.path.dirname(_os.path.abspath(__file__))
ROOT=_os.path.dirname(_os.path.dirname(_os.path.dirname(HERE)))

import json, time, os, urllib.request, urllib.parse
UA = "amanita-key-benchmark/0.1"; C = _os.path.join(HERE, "cache")+"/taxa"
taxa = json.load(open(_os.path.join(ROOT, "data", "taxa.json")))["taxa"]
# key name -> list of iNat names to try (synonyms noted)
SYN = {"Amanita thiersii": ["Saproamanita thiersii", "Amanita thiersii"],
       "Limacella glischra": ["Zhuliangomyces glischrus", "Limacella glischra"],
       "Amanita vaginata var. vaginata": ["Amanita vaginata"],
       "Amanita pantherina var. pantherina": ["Amanita pantherina"],
       "Amanita rubescens var. rubescens": ["Amanita rubescens"],
       "Amanita flavoconia var. flavoconia": ["Amanita flavoconia"]}
out = {}
for t in taxa:
    names = SYN.get(t["name"], [t["name"]])
    out[t["id"]] = []
    for n in names:
        fn = f"{C}/{n.replace(' ', '_')}.json"
        if not os.path.exists(fn):
            url = "https://api.inaturalist.org/v1/taxa?" + urllib.parse.urlencode({"q": n, "per_page": 10})
            raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA})).read()
            open(fn, "wb").write(raw); time.sleep(1.1)
        res = json.load(open(fn))["results"]
        for r in res:
            if r["name"].lower() == n.lower() or (r.get("matched_term", "").lower() == n.lower()):
                out[t["id"]].append({"query": n, "id": r["id"], "name": r["name"], "rank": r["rank"], "active": r.get("is_active"), "matched_term": r.get("matched_term")})
json.dump(out, open(_os.path.join(HERE, "cache")+"/key_taxa_inat.json", "w"), indent=1)
for k, v in out.items(): print(k, [(x["id"], x["name"], x["rank"], x["matched_term"]) for x in v])
