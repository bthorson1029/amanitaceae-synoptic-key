"""Resolve iNat place_ids of all cached obs to names/admin levels (batches, <=1 req/s, cached)."""
import os as _os
HERE=_os.path.dirname(_os.path.abspath(__file__))
ROOT=_os.path.dirname(_os.path.dirname(_os.path.dirname(HERE)))

import json, time, os, gzip, sys, urllib.request
sys.path.insert(0, HERE); from load import load_all
UA = "amanita-key-benchmark/0.1"; C = _os.path.join(HERE, "cache")+"/places"
ids = sorted({p for o in load_all() for p in (o.get("place_ids") or [])})
print(len(ids), "place ids")
out = {}
B = 200
for i in range(0, len(ids), B):
    fn = f"{C}/batch_{i // B:03d}.json.gz"
    if not os.path.exists(fn):
        url = "https://api.inaturalist.org/v1/places/" + ",".join(map(str, ids[i:i + B])) + "?per_page=" + str(B)
        raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120).read()
        gzip.open(fn, "wb").write(raw); time.sleep(1.1)
    for r in json.loads(gzip.open(fn).read())["results"]:
        out[r["id"]] = {"name": r["name"], "admin_level": r.get("admin_level"), "display_name": r.get("display_name")}
json.dump(out, open(_os.path.join(HERE, "cache")+"/places.json", "w"))
print(len(out), "resolved")
