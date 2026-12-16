#!/usr/bin/env python3
"""Build blind scoring packets for a frozen voucher tranche.

    python3 benchmark/vouchers/scripts/make_packets.py --key-file ~/amanita-packet-key.txt \
        --scorers AB,CD [--tranche feasibility_v1] [--out benchmark/vouchers/private/feasibility_v1]

Step 1 fetches each observation of the tranche from the iNaturalist API (<=1 request/s,
cached under scripts/cache/packet_obs/, not committed). Step 2 writes, into --out
(git-ignored; never commit it):

    scorer_<initials>/packets.html   photos only, one section per collection, in an order
                                     unique to that scorer
    scorer_<initials>/worksheet.csv  reviewer_template.csv with one row per packet
    curator/packet_map.csv           packet_id -> collection_group and primary case_id
    curator/blinding_check.csv       one row per photo: tick that no name, label or
                                     determination slip is visible before sending

What a scorer sees: packet id, photos (from every observation of the collection),
the photographer's attribution and licence, the country and the month collected.
What a scorer never sees: any name, the observation page, its description, comments,
identifications, observation fields, GenBank or voucher numbers, or the case id.

Packet ids are an HMAC of the collection group under a secret key the curator keeps
outside the repository, so the public files cannot be used to look a packet up. The
same key always gives the same ids, which lets the curator rebuild packets exactly.
Blinding is still an honour system: a determined scorer could reverse-search a photo.
"""
import argparse
import csv
import hashlib
import hmac
import html
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
VDIR = os.path.dirname(HERE)
BENCH = os.path.dirname(VDIR)
ROOT = os.path.dirname(BENCH)
CACHE = os.path.join(HERE, "cache", "packet_obs")
UA = "amanita-key-benchmark/0.1"
API = "https://api.inaturalist.org/v1/observations/"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def fetch(obs_id):
    os.makedirs(CACHE, exist_ok=True)
    fn = os.path.join(CACHE, f"{obs_id}.json")
    if os.path.exists(fn):
        return json.load(open(fn, encoding="utf-8"))
    for attempt in range(5):
        try:
            req = urllib.request.Request(API + str(obs_id), headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
            break
        except Exception as e:  # network hiccup: back off and retry
            print("retry", obs_id, attempt, e, file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    else:
        raise RuntimeError(f"could not fetch observation {obs_id}")
    time.sleep(1.1)
    o = json.loads(raw)["results"][0]
    # keep only what packets may use; nothing that names or identifies the collection
    keep = {"id": o["id"], "observed_on": o.get("observed_on"),
            "photos": [{"id": p["id"], "url": p["url"], "license_code": p.get("license_code"),
                        "attribution": p.get("attribution")} for p in o.get("photos", [])]}
    with open(fn, "w", encoding="utf-8", newline="\n") as f:
        json.dump(keep, f, indent=1)
    return keep


def packet_id(key, group):
    d = hmac.new(key, group.encode("utf-8"), hashlib.sha256).hexdigest().upper()
    return f"P-{d[:4]}-{d[4:8]}"


def scorer_order(key, scorer, pids):
    return sorted(pids, key=lambda p: hmac.new(key, f"{scorer}|{p}".encode(), hashlib.sha256).hexdigest())


def size(url, s):
    return url.replace("/square.", f"/{s}.")


def month(observed_on):
    if not observed_on:
        return "unknown"
    return MONTHS[int(observed_on[5:7]) - 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key-file", required=True, help="file holding the secret packet key (keep it out of git)")
    ap.add_argument("--scorers", required=True, help="comma-separated scorer initials, e.g. AB,CD")
    ap.add_argument("--tranche", default="feasibility_v1")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    key = open(os.path.expanduser(a.key_file), "rb").read().strip()
    if len(key) < 16:
        sys.exit("packet key must be at least 16 bytes; e.g. python3 -c \"import secrets;print(secrets.token_hex(32))\"")
    key_path = os.path.realpath(os.path.expanduser(a.key_file))
    if key_path.startswith(os.path.realpath(ROOT) + os.sep):
        sys.exit("keep the packet key outside the repository")
    scorers = [s.strip().upper() for s in a.scorers.split(",") if s.strip()]
    manifest = json.load(open(os.path.join(VDIR, f"{a.tranche}.json"), encoding="utf-8"))
    cands = {r["case_id"]: r for r in csv.DictReader(open(os.path.join(VDIR, "voucher_candidates.csv"), encoding="utf-8"))}
    out = a.out or os.path.join(VDIR, "private", a.tranche)

    packets = []
    for col in manifest["collections"]:
        photos, months, countries = [], set(), set()
        for cid in col["case_ids"]:
            o = fetch(cands[cid]["inat_obs_id"])
            months.add(month(o["observed_on"]))
            countries.add(cands[cid]["region_country"] or "not disclosed")
            seen = {p["id"] for p in photos}
            photos += [dict(p, case_id=cid) for p in o["photos"] if p["id"] not in seen]
        packets.append({"packet_id": packet_id(key, col["collection_group"]), "col": col,
                        "photos": photos, "month": " / ".join(sorted(months)),
                        "country": " / ".join(sorted(countries))})
    ids = [p["packet_id"] for p in packets]
    if len(set(ids)) != len(ids):
        sys.exit("packet id collision; use a different key")
    byid = {p["packet_id"]: p for p in packets}

    os.makedirs(os.path.join(out, "curator"), exist_ok=True)
    with open(os.path.join(out, "curator", "packet_map.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["packet_id", "collection_group", "primary_case_id", "case_ids", "tranche", "split", "n_photos"])
        for p in sorted(packets, key=lambda x: x["packet_id"]):
            c = p["col"]
            w.writerow([p["packet_id"], c["collection_group"], c["primary_case_id"], " ".join(c["case_ids"]),
                        a.tranche, c["split"], len(p["photos"])])
    with open(os.path.join(out, "curator", "blinding_check.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["packet_id", "photo_id", "photo_url", "license_code",
                    "name_or_label_visible (yes/no)", "action (keep/crop/drop)", "checked_by"])
        for p in sorted(packets, key=lambda x: x["packet_id"]):
            for ph in p["photos"]:
                w.writerow([p["packet_id"], ph["id"], size(ph["url"], "original"), ph["license_code"], "", "", ""])

    tpl = list(csv.reader(open(os.path.join(BENCH, "reviewer_template.csv"), encoding="utf-8")))
    header, allowed = tpl[0], tpl[1]
    for s in scorers:
        d = os.path.join(out, f"scorer_{s}")
        os.makedirs(d, exist_ok=True)
        order = scorer_order(key, s, ids)
        with open(os.path.join(d, "worksheet.csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerow(allowed)
            for pid in order:
                row = dict.fromkeys(header, "")
                row.update(case_id=pid, collection_group=pid, evidence_url=f"packets.html#{pid}", reviewer=s)
                w.writerow([row[k] for k in header])
        with open(os.path.join(d, "packets.html"), "w", encoding="utf-8", newline="\n") as f:
            f.write(render_html(s, order, byid, a.tranche))
    print(f"{len(packets)} packets, {sum(len(p['photos']) for p in packets)} photos, scorers {', '.join(scorers)} -> {out}")
    print("Before sending: fill curator/blinding_check.csv and crop or drop any photo that shows a name or label.")


def render_html(scorer, order, byid, tranche):
    E = html.escape
    L = ["<!doctype html><html lang='en'><meta charset='utf-8'>",
         f"<title>Amanita key blind scoring — {E(tranche)} — scorer {E(scorer)}</title>",
         "<style>body{font:15px/1.45 system-ui,sans-serif;max-width:1100px;margin:auto;padding:1em}"
         "section{border-top:2px solid #444;margin-top:2em;padding-top:.5em}"
         ".ph{display:inline-block;width:320px;margin:4px;vertical-align:top;font-size:12px;color:#555}"
         ".ph img{width:320px;height:auto;display:block}nav a{margin-right:.6em}</style>",
         f"<h1>Blind scoring packets ({E(tranche)}) — scorer {E(scorer)}</h1>",
         "<p>Score each packet from these photos only, into the matching row of <code>worksheet.csv</code>. "
         "Do not search for the photos, open the observation pages or look at the repository's voucher files. "
         "Leave a cell blank if you did not score it, write <code>?</code> if the trait cannot be seen on this "
         "collection, and use <code>a | b</code> when unsure between states. Record the specimen condition. "
         "Do not compare notes with other scorers before you submit.</p>",
         "<p>If a photo shows a name, label or determination slip, stop, note the packet id and tell the curator.</p>",
         "<nav>" + "".join(f"<a href='#{E(p)}'>{E(p)}</a>" for p in order) + "</nav>"]
    for n, pid in enumerate(order, 1):
        p = byid[pid]
        L.append(f"<section id='{E(pid)}'><h2>{n}. {E(pid)}</h2>"
                 f"<p>Country: {E(p['country'])} · Month collected: {E(p['month'])} · {len(p['photos'])} photos</p>")
        for ph in p["photos"]:
            L.append(f"<div class='ph'><a href='{E(size(ph['url'], 'original'))}' target='_blank' rel='noreferrer'>"
                     f"<img loading='lazy' src='{E(size(ph['url'], 'large'))}' alt='packet {E(pid)} photo'></a>"
                     f"{E(ph.get('attribution') or '')}</div>")
        L.append("</section>")
    L.append("</html>\n")
    return "\n".join(L)


if __name__ == "__main__":
    main()
