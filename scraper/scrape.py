#!/usr/bin/env python3
"""Crawl species descriptions from the dikarya.us mirror of amanitaceae.org.

The mirror (https://dikarya.us/amanitaceae/) is a static copy of Tulloss & Yang's
*Studies in the Amanitaceae*. Unlike the live site it needs no JavaScript: every
species page already carries its full ``technical`` tab in the HTML (a hidden
``div#technicalInterface``), with one ``td#description___<field>___<id>___technical``
cell per field. So this is plain HTTP + HTML parsing, no headless browser.

Three sub-commands, run in order:

    python3 scraper/scrape.py index      # home page -> data/source_index.json  (all names)
    python3 scraper/scrape.py sections   # section/genus pages -> adds section to the index
    python3 scraper/scrape.py crawl      # data/taxa_seed.json -> cache/records.json

Politeness: robots.txt is honoured, at most one request every --delay seconds
(default 5), an identifying User-Agent is sent, and every page is cached under
cache/html/ so it is fetched once. Delete a cached file to re-fetch it.

Output of ``crawl`` (cache/records.json), one record per slug::

    {"slug": "amanita-phalloides",
     "url": "https://dikarya.us/amanitaceae/pages/amanita-phalloides/",
     "name": "Amanita phalloides", "author": "(Fr. : Fr.) Link. 1833 ...",
     "placement": {"subfamily": null, "genus": "Amanita", "subgenus": "Amanitina",
                   "section": "Phalloideae", "stirps": null},
     "fields": {"pileus": {"html": "...", "text": "...",
                           "runs": [{"text": "...", "conf": "high"}, ...]}, ...}}

``runs`` splits a field's text by the source's colour code (read per node):
magenta / lavender = data from a type study -> ``type``; olive / green = not
thoroughly examined, missing or uncertain -> ``low``; anything else (black) = Tulloss
revision -> ``high``. pipeline/extract.py uses the run a coded snippet came from as the
cell's confidence.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser

from bs4 import BeautifulSoup, NavigableString, Tag

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://dikarya.us/amanitaceae/"
PAGES = BASE + "pages/"
USER_AGENT = ("AmanitaceaeSynopticKey/0.2 (research crawler; one request per 5 s; "
              "+https://github.com/bthorson1029/amanitaceae-synoptic-key)")
GENERA = ("amanita", "limacella", "limacellopsis", "catatrama", "zhuliangomyces")
SECTION_PAGES = [  # Cui et al. 2018 sections plus the Limacelloideae genus/section pages
    "section-amanita", "section-amarrendiae", "section-caesareae", "section-vaginatae",
    "section-amidella", "section-arenariae", "section-phalloideae", "section-roanokenses",
    "section-strobiliformes", "section-validae", "section-lepidella",
]
# Fields that carry nomenclature or sequences, not characters. ("material examined" is
# kept: extract.py reads collection countries from it for the region character.)
SKIP_FIELDS = {"GenBank nos.", "synonyms", "MycoBank nos.",
               "selected illustrations", "lectotypes", "lectotypifications", "holotypes",
               "neotypes", "neotypifications", "epitypes", "revisions", "editors", "citations"}

TYPE_COLOURS = {"magenta", "#ff00ff", "#f0f", "#aa99ff", "#a9f", "lavender", "violet",
                "purple", "fuchsia"}
LOW_COLOURS = {"olive", "#808000", "#119900", "#190", "green", "#008000"}


# --------------------------------------------------------------------------- fetching
class Fetcher:
    def __init__(self, cache_dir, delay=5.0, offline=False):
        self.cache_dir = cache_dir
        self.delay = delay
        self.offline = offline
        self._last = 0.0
        self._robots = None
        os.makedirs(cache_dir, exist_ok=True)

    def _cache_path(self, url):
        rel = urllib.parse.urlparse(url).path.strip("/").replace("/", "__") or "index"
        return os.path.join(self.cache_dir, rel + ".html")

    def _allowed(self, url):
        if self._robots is None:
            self._robots = urllib.robotparser.RobotFileParser()
            self._robots.set_url(urllib.parse.urljoin(BASE, "/robots.txt"))
            try:
                self._robots.read()
            except (urllib.error.URLError, OSError):
                self._robots.allow_all = True  # no robots.txt reachable: nothing disallowed
        return self._robots.can_fetch(USER_AGENT, url)

    def get(self, url):
        path = self._cache_path(url)
        if os.path.exists(path):
            return open(path, encoding="utf-8").read()
        if self.offline:
            raise FileNotFoundError(f"not cached and --offline: {url}")
        if not self._allowed(url):
            raise PermissionError(f"robots.txt disallows {url}")
        wait = self.delay - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                html = r.read().decode(r.headers.get_content_charset() or "utf-8", "replace")
        finally:
            self._last = time.monotonic()
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(html)
        return html


# --------------------------------------------------------------------------- parsing
def slug_of(href):
    m = re.search(r"/amanitaceae/pages/([^/]+)/?", href or "")
    return m.group(1) if m else None


def is_taxon_slug(slug):
    return bool(slug) and slug.split("-")[0] in GENERA and "-" in slug


def clean(s):
    s = s.replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


def parse_index(html):
    """Home page -> [{name, author, slug, url, completeness}] for every listed name."""
    soup = BeautifulSoup(html, "html.parser")
    out, seen = [], set()
    for a in soup.select('a[id^="cladeId"]'):
        slug = slug_of(a.get("href"))
        if not is_taxon_slug(slug) or slug in seen:
            continue
        seen.add(slug)
        tail = []
        for sib in a.next_siblings:
            if isinstance(sib, Tag) and sib.name == "br":
                break
            tail.append(sib.get_text() if isinstance(sib, Tag) else str(sib))
        tail = clean("".join(tail))
        m = re.search(r"\((detailed|partially detailed|incomplete)\)\s*$", tail)
        out.append({
            "name": clean(a.get_text()),
            "author": clean(tail[:m.start()]) if m else tail,
            "slug": slug,
            "url": PAGES + slug + "/",
            "completeness": m.group(1) if m else "unstated",
        })
    return out


def parse_member_page(html):
    """A section page -> the taxon slugs it lists."""
    soup = BeautifulSoup(html, "html.parser")
    slugs = []
    for a in soup.find_all("a", href=True):
        s = slug_of(a["href"])
        if is_taxon_slug(s) and s not in slugs:
            slugs.append(s)
    return slugs


def colour_conf(tag):
    """Confidence implied by the nearest coloured ancestor of a text node."""
    for anc in [tag] + list(tag.parents):
        if not isinstance(anc, Tag):
            continue
        col = (anc.get("color") or "").strip().lower()
        style = (anc.get("style") or "").lower()
        m = re.search(r"(?<![-\w])color\s*:\s*([^;]+)", style)
        if m:
            col = col or m.group(1).strip()
        if not col:
            continue
        col = col.replace(" ", "")
        if col in TYPE_COLOURS or col.startswith("rgb(170,153,255)") or col.startswith("rgb(255,0,255)"):
            return "type"
        if col in LOW_COLOURS or col.startswith("rgb(17,153,0)") or col.startswith("rgb(128,128,0)"):
            return "low"
        return "high"
    return "high"


def field_runs(td):
    """Split a field cell into consecutive runs of equal confidence."""
    runs = []
    for node in td.descendants:
        if not isinstance(node, NavigableString) or node.parent.name in ("script", "style"):
            continue
        text = str(node).replace("\xa0", " ")
        if not text.strip() and not runs:
            continue
        conf = colour_conf(node.parent)
        if runs and runs[-1]["conf"] == conf:
            runs[-1]["text"] += text
        else:
            runs.append({"text": text, "conf": conf})
    for r in runs:
        r["text"] = re.sub(r"\s+", " ", r["text"])
    return [r for r in runs if r["text"].strip()]


def parse_breadcrumb(soup):
    place = {"subfamily": None, "genus": None, "subgenus": None, "section": None, "stirps": None}
    for a in soup.find_all("a", href=True):
        s = slug_of(a["href"])
        if not s:
            continue
        for rank in place:
            if s.startswith(rank + "-") and place[rank] is None:
                place[rank] = clean(a.get_text()).split(" ", 1)[-1] or None
    return place


def parse_species(html, slug):
    soup = BeautifulSoup(html, "html.parser")
    tech = soup.find(id="technicalInterface")
    if tech is None:
        raise ValueError(f"{slug}: no technical tab in page")
    for junk in tech.select(".dataTables_wrapper, script, style"):
        junk.decompose()
    fields = {}
    for lab in tech.select("td.descriptionTextLabel"):
        label = clean(lab.get_text())
        cell = lab.find_next_sibling("td")
        if not label or cell is None or label in SKIP_FIELDS:
            continue
        for a in cell.select("a[name]"):
            a.decompose()
        runs = field_runs(cell)
        fields[label] = {
            "id": cell.get("id", ""),
            "text": clean("".join(r["text"] for r in runs)),
            "runs": runs,
            "html": clean(cell.decode_contents()),
        }
    place = parse_breadcrumb(soup)
    if place["genus"] is None:
        place["genus"] = slug.split("-")[0].capitalize()
    name = fields.get("name", {}).get("text") or slug.replace("-", " ").capitalize()
    return {
        "slug": slug,
        "url": PAGES + slug + "/",
        "name": name,
        "author": fields.get("author", {}).get("text", ""),
        "placement": place,
        "fields": {k: v for k, v in fields.items() if k not in ("name", "author")},
    }


# --------------------------------------------------------------------------- commands
def dump(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")


def cmd_index(args, fx):
    names = parse_index(fx.get(BASE))
    dump({"source": BASE, "names": names}, args.index)
    counts = {}
    for n in names:
        counts[n["completeness"]] = counts.get(n["completeness"], 0) + 1
    print(f"{len(names)} names -> {args.index}  {counts}")


def cmd_sections(args, fx):
    idx = json.load(open(args.index, encoding="utf-8"))
    by_slug = {n["slug"]: n for n in idx["names"]}
    for page in SECTION_PAGES:
        section = page.split("-", 1)[1].capitalize()
        members = parse_member_page(fx.get(PAGES + page + "/"))
        for s in members:
            if s in by_slug:
                by_slug[s]["section"] = section
        print(f"  {section:<14} {len(members):>4} listed")
    dump(idx, args.index)
    placed = sum(1 for n in idx["names"] if n.get("section"))
    print(f"{placed}/{len(idx['names'])} names placed in a section -> {args.index}")


def cmd_crawl(args, fx):
    seed = json.load(open(args.seed, encoding="utf-8"))["taxa"]
    if args.limit:
        seed = seed[:args.limit]
    records, failed = [], []
    for i, t in enumerate(seed, 1):
        slug = t["slug"]
        try:
            rec = parse_species(fx.get(PAGES + slug + "/"), slug)
        except Exception as e:  # keep going; report at the end
            failed.append((slug, str(e)))
            print(f"[{i}/{len(seed)}] FAIL {slug}: {e}")
            continue
        records.append(rec)
        print(f"[{i}/{len(seed)}] {slug}: {len(rec['fields'])} fields, "
              f"section {rec['placement']['section']}")
    dump({"source": BASE, "records": records}, args.out)
    print(f"{len(records)} records -> {args.out}" + (f"; {len(failed)} failed" if failed else ""))
    if failed:
        sys.exit(1)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("command", choices=["index", "sections", "crawl"])
    p.add_argument("--seed", default=os.path.join(ROOT, "data", "taxa_seed.json"))
    p.add_argument("--index", default=os.path.join(ROOT, "data", "source_index.json"))
    p.add_argument("--out", default=os.path.join(ROOT, "cache", "records.json"))
    p.add_argument("--cache", default=os.path.join(ROOT, "cache", "html"))
    p.add_argument("--delay", type=float, default=5.0, help="seconds between requests (min 5)")
    p.add_argument("--limit", type=int, default=0, help="crawl only the first N seed taxa")
    p.add_argument("--offline", action="store_true", help="use cached pages only")
    args = p.parse_args(argv)
    fx = Fetcher(args.cache, delay=max(args.delay, 5.0), offline=args.offline)
    {"index": cmd_index, "sections": cmd_sections, "crawl": cmd_crawl}[args.command](args, fx)


if __name__ == "__main__":
    main()
