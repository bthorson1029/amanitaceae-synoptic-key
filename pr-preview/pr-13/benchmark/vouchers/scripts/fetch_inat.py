"""Fetch all Amanitaceae (taxon 118249) iNat observations that have the 'DNA Barcode ITS' field.
Paginates by id_above, 200 per page, <=1 req/s. Raw pages cached gzip in cache/inat_pages/."""
import os as _os
HERE=_os.path.dirname(_os.path.abspath(__file__))
ROOT=_os.path.dirname(_os.path.dirname(_os.path.dirname(HERE)))

import json, time, gzip, os, urllib.request, urllib.parse
UA = "amanita-key-benchmark/0.1"
CACHE = _os.path.join(HERE, "cache")+"/inat_pages"
BASE = "https://api.inaturalist.org/v1/observations"
def get(url):
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception as e:
            print("retry", attempt, e); time.sleep(5 * (attempt + 1))
    raise RuntimeError(url)
id_above = 0; page = 0
while True:
    fn = f"{CACHE}/page_{page:03d}.json.gz"
    if os.path.exists(fn):
        data = json.loads(gzip.open(fn).read())
    else:
        q = {"taxon_id": 118249, "field:DNA Barcode ITS": "", "per_page": 200,
             "order_by": "id", "order": "asc", "id_above": id_above}
        url = BASE + "?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote)
        raw = get(url); time.sleep(1.1)
        data = json.loads(raw)
        with gzip.open(fn, "wb") as f: f.write(raw)
        with open(f"{CACHE}/page_{page:03d}.url", "w") as f: f.write(url)
    res = data["results"]
    print(page, len(res), data.get("total_results"), flush=True)
    if not res: break
    id_above = res[-1]["id"]; page += 1
