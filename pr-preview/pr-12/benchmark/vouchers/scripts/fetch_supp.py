"""Supplementary queries for key taxa thin/absent in the 'DNA Barcode ITS' set:
search the same taxon for other DNA-evidence observation fields. <=1 req/s, cached."""
import os as _os
HERE=_os.path.dirname(_os.path.abspath(__file__))
ROOT=_os.path.dirname(_os.path.dirname(_os.path.dirname(HERE)))

import json, time, os, gzip, urllib.request, urllib.parse
UA = "amanita-key-benchmark/0.1"; C = _os.path.join(HERE, "cache")+"/supp"
TAXA = {"caesarea": 204588, "pantherina": 48418, "junquillea(gemmata)": 350046, "umbrinella": 892249,
        "hemibapha": 350045, "crocea": 350033, "crocea_complex": 1558540, "ceciliae": 154366,
        "ceciliae_complex": 1558546, "arenaria": 961023, "virosa": 58685, "strobiliformis": 350061,
        "ravenelii": 350056, "cokeri": 127674, "vittadinii": 938922, "glischrus": 1607426,
        "glioderma": 1607428, "rubescens": 67661, "muscaria": 48715, "pseudovolvata_prov": 1678369}
FIELDS = ["Genbank Accession Number", "GenBank number (URL)", "ITS sequence", "DNA Barcode ITS #2", "BOLD ID", "DNA Barcode ITS"]
log = []
for tname, tid in TAXA.items():
    for f in FIELDS:
        fn = f"{C}/{tid}_{f.replace(' ', '_').replace('(', '').replace(')', '').replace('#', 'n')}.json.gz"
        q = {"taxon_id": tid, "field:" + f: "", "per_page": 200}
        url = "https://api.inaturalist.org/v1/observations?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote)
        if not os.path.exists(fn):
            raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120).read()
            gzip.open(fn, "wb").write(raw); time.sleep(1.1)
        d = json.loads(gzip.open(fn).read())
        log.append({"taxon": tname, "taxon_id": tid, "field": f, "url": url, "total": d["total_results"]})
        if d["total_results"]: print(tname, f, d["total_results"], flush=True)
json.dump(log, open(f"{C}/query_log.json", "w"), indent=1)
