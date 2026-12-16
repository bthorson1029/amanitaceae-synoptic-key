#!/usr/bin/env python3
"""Code crawled source descriptions into the character matrix, with provenance.

    python3 pipeline/extract.py [--records cache/records.json]

Reads cache/records.json (written by scraper/scrape.py) and the LOCKED vocabulary in
data/characters.json, and writes

    data/matrix.json     taxonId -> characterId -> {value, conf, src, by, flag?}
    data/taxa.json       {"taxa": [...]}       one record per taxon, with completeness
    data/conflicts.json  {"conflicts": [...]}  things a human must look at
    data/source_passages.json  taxonId -> "field › sub-heading" -> full source text, for the
                         parts of the description the field characters are read from. The
                         review queue shows them, and a reviewer decision records a hash of
                         the passage it was made against (pipeline/review.py), so a change
                         in the source flags that decision for renewed review.

Rules this file enforces (README › "The three non-negotiable rules"):

* An absent cell means *unknown*. A cell is written only when the source text states
  the character; a stated negative ("nonappendiculate", "clamps not observed") is a
  real value, silence is not.
* Every cell carries ``src`` (the source snippet it was read from), ``by`` (how it was
  coded) and ``conf`` (the source's own colour code for that snippet: ``type`` /
  ``high`` / ``low``; see scraper/scrape.py).
* Anything ambiguous is flagged (``flag``) and listed in conflicts.json rather than
  guessed — e.g. "amyloid" vs "inamyloid" both present, a bulb with no shape word,
  generic "warts" (no such state in the locked vocabulary).

Where a character is read from:

    Source descriptions put sub-structures in italic sub-headings inside a field, e.g. the
    ``stipe`` field holds ``<i>bulb</i> …; <i>partial veil</i> …; <i>universal veil</i> …``.
    ``subfields()`` splits on those, so the ring is read from the stipe's *partial veil*
    clause (gross morphology) first, and only falls back to a separate ``partial veil``
    field (which usually describes tissue microstructure) when the stipe is silent.
"""
import argparse
import html as htmllib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

SUBHEADS = ("context", "margin", "universal veil", "partial veil", "bulb", "lamellulae",
            "odor", "taste", "apiculus", "contents", "annulus", "volva", "lamella edge")
UNKNOWN_MARKERS = re.compile(r"\?\?|t\.b\.d\.|not recorded|not described|not observed in exsiccata")


# =========================================================================== text helpers
def strip_tags(s):
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = htmllib.unescape(s).replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


def norm_numbers(s):
    """Drop superscript qualifiers glued to numbers: 40± -> 40, 54+ -> 54, 4.5- - 7.5 -> 4.5 - 7.5."""
    s = s.replace("–", "-").replace("—", "-").replace("−", "-")
    s = re.sub(r"(\d)[±+]", r"\1", s)
    s = re.sub(r"(\d)-(?=\s+-\s*\d)", r"\1", s)      # "4.5- - 7.5"  (superscript minus)
    s = re.sub(r"(\d)-(?=\s*\))", r"\1-", s)
    return s


def subfields(field):
    """Split a field's HTML on italic sub-headings -> {'': main text, 'bulb': ..., ...}."""
    if not field:
        return {}
    h = field.get("html") or field.get("text", "")
    heads = "|".join(re.escape(x) for x in SUBHEADS)
    parts = re.split(r"<i>\s*(%s)\s*</i>" % heads, h, flags=re.I)
    out = {"": strip_tags(parts[0])}
    for i in range(1, len(parts) - 1, 2):
        key = parts[i].strip().lower()
        out[key] = (out.get(key, "") + " " + strip_tags(parts[i + 1])).strip()
    return out


def snippet(text, m=None, width=150):
    if m is None:
        return text[:width]
    a = max(0, m.start() - 40)
    return ("…" if a else "") + text[a:a + width]


def conf_for(field, phrase):
    """The source colour-code of the run that contains ``phrase`` (default high)."""
    if not field:
        return "high"
    runs = field.get("runs") or []
    src = re.sub(r"\s+", " ", phrase).strip().lower()
    for n in (40, 20, 10):
        p = src[:n].strip()
        if len(p) < 4:
            break
        for r in runs:
            if p in r["text"].lower():
                return r["conf"]
    if not runs or any(r["conf"] == "high" for r in runs):
        return "high"
    return runs[0]["conf"]


def striation_extent(t):
    """Largest striation length stated as a fraction of the radius ("0.4R - 0.45R", "(0.15 - 0.3R)").

    Parenthetical extremes such as "((0+R-) 0.1R - 0.2R (-0.4R))" are dropped first, so the
    usual range decides. Returns None when no R-fraction is given ("short striate (??R)").
    """
    t = norm_numbers(t)
    t = re.sub(r"\(\s*-\s*[\d.]+\+?\s*R?\s*\)|\(\s*[\d.]+\+?\s*R?\s*-\s*\)", " ", t)
    vals = [float(x) for x in re.findall(r"(?<![\d.])(\d*\.\d+|\d)\s*\+?\s*R(?![a-z])", t)]
    vals += [float(x) for x in re.findall(r"(?<![\d.])(\d*\.\d+)\s*-\s*(?=\d*\.\d+\s*R)", t)]
    return max(vals) if vals else None


def words(pattern):
    return re.compile(r"(?<![a-z])(?:%s)(?![a-z])" % pattern, re.I)


# =========================================================================== numeric
NUM = r"(\d+(?:\.\d+)?)"
RANGE = (r"(?:\(\s*%s\s*-?\s*\)\s*)?%s(?:\s*-\s*%s)?(?:\s*\(\s*-\s*%s\s*\))?" % (NUM, NUM, NUM, NUM))


def parse_range(m, off=0):
    lo_ext, a, b, hi_ext = (m.group(off + i) for i in (1, 2, 3, 4))
    a = float(a)
    b = float(b) if b else a
    v = {"min": min(a, b), "max": max(a, b)}
    if lo_ext and float(lo_ext) < v["min"]:
        v["ext_min"] = float(lo_ext)
    if hi_ext and float(hi_ext) > v["max"]:
        v["ext_max"] = float(hi_ext)
    return v


def two_dims(text, unit):
    """'(a-) b - c (-d) × (e-) f - g (-h) unit' -> (length, width, match) or None."""
    t = norm_numbers(text)
    m = re.search(RANGE + r"\s*[×x]\s*" + RANGE + r"\s*" + re.escape(unit), t)
    if not m:
        return None
    return parse_range(m, 0), parse_range(m, 4), m, t


# =========================================================================== vocab maps
COLOURS = [
    ("white", r"white|whitish|albino|snow"),
    ("cream/ivory", r"cream|creamy|ivory|buff|pallid"),
    ("yellow", r"yellow|yellowish|lemon|sulphur|sulfur|citrine|straw|golden|ochraceous"),
    ("orange", r"orange|orangish|apricot"),
    ("red", r"red|reddish|scarlet|crimson|vermilion|cherry|vinaceous|wine"),
    ("pink", r"pink|pinkish|rose|rosy|salmon|incarnate|flesh"),
    ("brown", r"brown|brownish|umber|umbrinous|chestnut|fuscous|sepia|cinnamon|bay|chocolate|rusty|ferruginous"),
    ("tan", r"tan|fulvous|beige|fawn|isabelline|tawny"),
    ("olive/green", r"olive|olivaceous|green|greenish|olive-green"),
    ("gray", r"gray|grey|grayish|greyish|cinereous|mouse|ashy|leaden|slate"),
    ("blackish", r"black|blackish|fuliginous|sooty|dark brown|nearly black"),
]
HOSTS = [
    ("Pinaceae", r"Pinus|Picea|Abies|Tsuga|Pseudotsuga|Larix|Cedrus|Keteleeria|pines?|spruces?|firs?|hemlocks?|larch|conifers?|coniferous"),
    ("Fagaceae", r"Quercus|Fagus|Castanea|Castanopsis|Lithocarpus|Notholithocarpus|Chrysolepis|oaks?|beech(?:es)?|chestnuts?"),
    ("Betulaceae", r"Betula|Alnus|Carpinus|Corylus|Ostrya|birch(?:es)?|alders?|hornbeams?|hazels?"),
    ("Myrtaceae", r"Eucalyptus|Corymbia|Melaleuca|Leptospermum|Kunzea|Angophora|eucalypts?"),
    ("Dipterocarpaceae", r"Shorea|Dipterocarpus|Hopea|Vateria|Monotes|Marquesia|dipterocarps?"),
    ("Salicaceae", r"Populus|Salix|aspens?|poplars?|willows?|cottonwoods?"),
    ("Fabaceae", r"Acacia|Brachystegia|Julbernardia|Isoberlinia|Dicymbe|Aldina|Gilbertiodendron|Afzelia|Pericopsis|Uapaca"),
    ("other", r"Nothofagus|Cistus|Helianthemum|Dryas|Tilia|Pisonia|Coccoloba|Allocasuarina|Casuarina|Kobresia"),
]
REGIONS = [
    ("North America", r"U\.?S\.?A\.?|Canada|United States|Alaska|California|Oregon|Washington|Idaho|Montana|Colorado|Arizona|New Mexico|Texas|Florida|Georgia|Alabama|Mississippi|Louisiana|Arkansas|Tennessee|Kentucky|Carolina|Virginia|Maryland|Delaware|New Jersey|New York|Pennsylvania|Ohio|Michigan|Indiana|Illinois|Wisconsin|Minnesota|Iowa|Missouri|Massachusetts|Connecticut|Rhode Island|Vermont|New Hampshire|Maine|Quebec|Ontario|British Columbia|Nova Scotia|Newfoundland|North America|Mexico"),
    ("Central/South America", r"Costa Rica|Panama|Guatemala|Belize|Honduras|Nicaragua|El Salvador|Colombia|Venezuela|Ecuador|Peru|Bolivia|Brazil|Chile|Argentina|Uruguay|Paraguay|Guyana|Suriname|Puerto Rico|Cuba|Dominican Republic|Jamaica|Trinidad|Martinique|Guadeloupe|South America|Central America"),
    ("Europe", r"Europe|European|France|Italy|Spain|Portugal|Germany|Austria|Switzerland|Netherlands|Belgium|England|Scotland|Wales|Ireland|U\.K\.|United Kingdom|Great Britain|Denmark|Norway|Sweden|Finland|Iceland|Poland|Czech|Slovakia|Hungary|Romania|Bulgaria|Greece|Croatia|Slovenia|Serbia|Estonia|Latvia|Lithuania|Ukraine|Russia|Sardinia|Corsica|Sicily"),
    ("Africa", r"Africa|African|Madagascar|Congo|Zaire|Zambia|Zimbabwe|Tanzania|Kenya|Uganda|Malawi|Mozambique|Burundi|Rwanda|Benin|Togo|Ghana|Nigeria|Cameroon|Gabon|Guinea|Ivory Coast|C[ôo]te d.Ivoire|Senegal|Morocco|Algeria|Tunisia|Ethiopia|Botswana|Namibia|Angola"),
    ("Asia", r"Asia|Asian|China|Chinese|Yunnan|Tibet|Taiwan|Japan|Korea|India|Nepal|Bhutan|Pakistan|Sri Lanka|Thailand|Vietnam|Laos|Cambodia|Malaysia|Singapore|Borneo|Sabah|Sarawak|Indonesia|Java|Sumatra|Philippines|Myanmar|Burma|Bangladesh|Siberia|Iran|Turkey|Israel|Kashmir"),
    ("Australasia", r"Australia|Australian|Tasmania|New Zealand|Papua|New Guinea|New Caledonia|Queensland|Victoria, Austr|New South Wales"),
]


# =========================================================================== coders
class Coder:
    """Collects cells and conflicts for one taxon."""

    def __init__(self, rec, vocab):
        self.rec = rec
        self.vocab = vocab
        self.f = rec.get("fields", {})
        self.cells = {}
        self.conflicts = []
        self.sub = {k: subfields(v) for k, v in self.f.items()}

    def field(self, name):
        return self.f.get(name)

    def text(self, name, sub=""):
        return self.sub.get(name, {}).get(sub, "")

    def locate(self, src):
        """Where in the source description ``src`` was read: "stipe › universal veil", "pileus"."""
        full = re.sub(r"\s+", " ", (src or "").strip("…")).strip()
        for n in (40, 15):
            probe = full[:n]
            if len(probe) < 4:
                return None
            for name, parts in self.sub.items():
                for key, text in parts.items():
                    if probe in text or probe in norm_numbers(text):
                        return f"{name} › {key}" if key else name
        return None

    def put(self, char, value, field, src, by, flag=None, conf=None, loc=None):
        if value in (None, [], ""):
            return
        spec = self.vocab[char]
        vals = value if isinstance(value, list) else [value]
        if spec["type"] in ("cat1", "catN"):
            bad = [v for v in vals if v not in spec["states"]]
            if bad:
                self.conflict(char, f"value(s) {bad} not in the locked vocabulary")
                flag = flag or "vocab-review"
                vals = [v for v in vals if v in spec["states"]]
                if not vals:
                    return
            if spec["type"] == "cat1" and len(vals) > 1:
                self.conflict(char, f"several states stated ({vals}); kept the first, needs review")
                flag = flag or "review"
            value = vals[0] if spec["type"] == "cat1" else sorted(set(vals), key=spec["states"].index)
        cell = {"value": value,
                "conf": conf or ("low" if UNKNOWN_MARKERS.search(src or "") else conf_for(field, src.strip("…"))),
                "src": src, "by": by}
        loc = loc or ("breadcrumb" if by == "breadcrumb" else self.locate(src))
        if loc:
            cell["loc"] = loc
        if UNKNOWN_MARKERS.search(src or "") and spec["type"] == "num":
            flag = flag or "uncertain-number"
        if flag:
            cell["flag"] = flag
        self.cells[char] = cell

    def conflict(self, char, detail):
        self.conflicts.append({"taxon": self.rec["_id"], "character": char, "detail": detail})

    # ---------------------------------------------------------------- placement
    def placement(self):
        p = self.rec.get("placement", {})
        for char, rank in (("subgenus", "subgenus"), ("section", "section")):
            v = p.get(rank)
            if v and p.get("genus") == "Amanita":
                self.put(char, v, None, f"breadcrumb: {rank} {v}", "breadcrumb", conf="high")

    # ---------------------------------------------------------------- spores, basidia
    def spores(self):
        fld = self.field("basidiospores")
        t = self.text("basidiospores")
        if not t:
            return
        t = re.sub(r"send to graphing tool", "", t).strip()
        dims = two_dims(t, "µm")
        if dims:
            L, W, m, nt = dims
            src = snippet(nt, m)
            flag = "uncertain-number" if "??" in m.group(0) else None
            self.put("spore_length", L, fld, src, "regex", flag)
            self.put("spore_width", W, fld, src, "regex", flag)
        mq = re.search(r"(?<![A-Za-z’'])Q\s*=\s*" + RANGE, norm_numbers(t))
        if mq:
            self.put("spore_q", parse_range(mq, 0), fld, snippet(norm_numbers(t), mq), "regex")
        neg = re.search(r"(?<![a-z])(?:in|non-?|not\s+)amyloid(?![a-z])", t, re.I)
        pos = [m for m in re.finditer(r"(?<![a-z-])amyloid(?![a-z])", t, re.I)
               if not re.search(r"(?:in|non-?|not\s+)$", t[max(0, m.start() - 4):m.start()], re.I)]
        if neg and pos:
            self.conflict("spore_amyloid", "both 'amyloid' and 'inamyloid' appear in the spore text")
            first = neg if neg.start() < pos[0].start() else pos[0]
            self.put("spore_amyloid", "inamyloid" if first is neg else "amyloid", fld,
                     snippet(t, first), "regex-fulltext", "review")
        elif neg:
            self.put("spore_amyloid", "inamyloid", fld, snippet(t, neg), "regex-fulltext")
        elif pos:
            self.put("spore_amyloid", "amyloid", fld, snippet(t, pos[0]), "regex-fulltext")
        shapes = list(re.finditer(r"(?<![a-z])(broadly ellipsoid|subglobose|globose|elongate|"
                                  r"cylindric|ellipsoid)(?![a-z])", t, re.I))
        if shapes:
            self.put("spore_shape", [m.group(1).lower() for m in shapes], fld,
                     snippet(t, shapes[0]), "keyword")

    def basidia(self):
        fld = self.field("basidia")
        t = self.text("basidia")
        if not t:
            return
        m = re.search(r"clamps?\s+(?:connections?\s+)?(not observed|not seen|absent|lacking|"
                      r"not found|present|common|frequent|abundant|occasional|infrequent|rare|observed)",
                      t, re.I)
        if m:
            v = "absent" if re.match(r"not|absent|lacking", m.group(1), re.I) else "present"
            self.put("clamps", v, fld, snippet(t, m), "regex-fulltext")
        dom = re.search(r"(?:dominantly|predominantly|mostly|usually)\s+([124])-", t)
        fours = re.search(r"(?<!\d)4-(?:sterigmate|spored|,)", t)
        twos = re.search(r"(?<!\d)2-(?:sterigmate|spored|,)", t)
        if dom and dom.group(1) in "42":
            self.put("basidia_spore_number", f"{dom.group(1)}-spored", fld, snippet(t, dom), "regex")
        elif fours and twos:
            self.put("basidia_spore_number", "mixed", fld, snippet(t, fours), "regex")
        elif fours or twos:
            m = fours or twos
            self.put("basidia_spore_number", "4-spored" if m is fours else "2-spored", fld,
                     snippet(t, m), "regex")

    # ---------------------------------------------------------------- pileus
    def pileus(self):
        fld = self.field("pileus")
        main = self.text("pileus")
        if not main:
            return
        dm = re.search(RANGE + r"\s*mm\s+(?:wide|broad|diam)", norm_numbers(main))
        if dm:
            self.put("pileus_diameter", parse_range(dm, 0), fld, snippet(norm_numbers(main), dm), "regex")
        # colour: main clause only (context and veil have their own sub-headings)
        cols = colours_in(main)
        if cols:
            self.put("pileus_color", cols, fld, snippet(main), "keyword")
        surf = []
        for state, pat in (("viscid", r"viscid|sticky|tacky|slimy|glutinous|lubricous|subviscid"),
                           ("shiny", r"shiny|shining|glossy|lustrous"),
                           ("pruinose", r"pruinose|pruina"),
                           ("dry", r"dry(?!\))(?! weather)")):
            for m in words(pat).finditer(main):
                pre = main[max(0, m.start() - 6):m.start()].lower()
                if state == "dry" and "when" in pre:
                    continue
                surf.append(state)
                break
        if surf:
            self.put("pileus_surface", surf, fld, snippet(main), "keyword")

        margin = self.text("pileus", "margin")
        if margin:
            self.margin(fld, margin)
        uv = self.text("pileus", "universal veil")
        if uv:
            self.uv_pileus(fld, uv)

    def margin(self, fld, t):
        loc = "pileus › margin"
        neg = re.search(r"non-?striate|not striate|without striation|striation absent", t, re.I)
        pos = re.search(r"(?<![a-z])(?<!non)(?<!non-)(sulcate|tuberculate|plicate|striate|striation)", t, re.I)
        if neg and (not pos or neg.start() < pos.start()):
            # "nonstriate at first, becoming short striate in age" -> nonstriate (first state)
            self.put("pileus_striation", "nonstriate", fld, snippet(t, neg), "keyword", loc=loc)
        elif pos:
            m = pos
            hi = striation_extent(t)
            if re.search(r"(?<![a-z])(?<!non)(?<!non-)(?:sulcate|tuberculate|plicate|long-?striate)", t, re.I) or (
                    hi is not None and hi >= 0.3):
                self.put("pileus_striation", "long-striate/sulcate", fld, snippet(t, m), "keyword", loc=loc)
            elif hi is not None or re.search(r"short-?striate|faintly striate|briefly striate", t, re.I):
                self.put("pileus_striation", "short-striate", fld, snippet(t, m), "keyword", loc=loc)
            else:
                self.put("pileus_striation", "short-striate", fld, snippet(t, m), "keyword", "review", loc=loc)
                self.conflict("pileus_striation", "margin striate but extent not stated; coded short-striate")
        else:
            m = re.search(r"non-?sulcate", t, re.I)
            if m:
                # Tulloss writes "nonsulcate" where other authors write "nonstriate"; it does not
                # rule out a faint striation, so it is coded but sent to review.
                self.put("pileus_striation", "nonstriate", fld, snippet(t, m), "keyword", "review", loc=loc)
                self.conflict("pileus_striation", "margin 'nonsulcate' read as nonstriate; confirm")
        if re.search(r"non-?appendiculate|not appendiculate", t, re.I):
            self.put("margin_appendiculate", False, fld, snippet(t), "keyword", loc=loc)
        elif re.search(r"appendiculate|with (?:veil )?remnants hanging", t, re.I):
            self.put("margin_appendiculate", True, fld, snippet(t), "keyword", loc=loc)

    def uv_pileus(self, fld, t):
        st = []
        if re.search(r"^\s*(?:usually\s+|often\s+|typically\s+)?absent|^\s*none|lacking", t, re.I):
            st.append("absent")
        if re.search(r"pyramid|conic(?:al)?\s+(?:to\s+\w+\s+)?warts|conic(?:al)?(?=[^;]*warts)", t, re.I):
            st.append("conical/pyramidal warts")
        if re.search(r"patch|plaque", t, re.I):
            st.append("patches")
        if re.search(r"flocc|felted|cottony|woolly|tomentose", t, re.I):
            st.append("floccose")
        if re.search(r"powder|pulverulent|mealy|farinose|farinaceous", t, re.I):
            st.append("powdery")
        if re.search(r"warts?", t, re.I) and "conical/pyramidal warts" not in st:
            self.conflict("uv_remnants_pileus",
                          "generic 'warts' with no conical/pyramidal qualifier; no generic-warts state in vocab")
            if not st:
                self.put("uv_remnants_pileus", [], fld, snippet(t), "keyword")
                return
        if st:
            self.put("uv_remnants_pileus", st, fld, snippet(t), "keyword",
                     "vocab-review" if re.search(r"warts?", t, re.I) and
                     "conical/pyramidal warts" not in st else None)

    # ---------------------------------------------------------------- context
    def context_change(self):
        bits = [(n, self.text(n, "context")) for n in ("pileus", "stipe")] + [("lamellae", self.text("lamellae"))]
        found = []
        for name, t in bits:
            for state, pat in (("reddening", r"reddening|becoming (?:\w+ )?red|rubescent|staining (?:\w+ )?red|vinaceous when (?:cut|bruised)|"
                                              r"oxidizing (?:on exposure )?to (?:\w+ )?red|bruising (?:\w+ ){0,2}(?:pink|red)"),
                               ("yellowing", r"yellowing|becoming (?:\w+ )?yellow|staining (?:\w+ )?yellow"),
                               ("other", r"bluing|blueing|browning when|darkening when|staining (?:\w+ )?brown|becoming (?:\w+ )?brown when|"
                                         r"becoming (?:\w+ ){0,3}brown (?:\w+ ){0,2}on cut|(?:\w+ ){0,3}tannish when cut"),
                               ("unchanging", r"unchanging|not changing|no color change")):
                m = re.search(pat, t, re.I)
                if m:
                    found.append((state, name, t, m))
        if not found:
            return
        changes = [x for x in found if x[0] != "unchanging"]
        state, name, t, m = (changes or found)[0]
        flag = "review" if changes and any(x[0] == "unchanging" for x in found) else None
        self.put("context_color_change", state, self.field(name), snippet(t, m), "keyword", flag)

    def pileipellis(self):
        t = self.text("pileipellis")
        if not t:
            return
        fld = self.field("pileipellis")
        m = re.search(r"(non-?gelatinized|not gelatinized|not gelatinous)", t, re.I)
        if m:
            self.put("pileipellis_gelatinized", False, fld, snippet(t, m), "keyword")
            return
        m = re.search(r"gelatiniz|gelatinous|subgelatin", t, re.I)
        if m:
            self.put("pileipellis_gelatinized", True, fld, snippet(t, m), "keyword")

    # ---------------------------------------------------------------- lamellae
    def lamellae(self):
        fld = self.field("lamellae")
        t = self.text("lamellae")
        if not t:
            return
        m = re.search(r"(?<![a-z])(narrowly adnate|adnexed|adnate|free)(?![a-z])", t, re.I)
        if m:
            v = {"free": "free", "narrowly adnate": "narrowly adnate", "adnexed": "adnexed",
                 "adnate": "adnate ± decurrent line"}[m.group(1).lower()]
            self.put("lamellae_attachment", v, fld, snippet(t, m), "keyword")
        m = re.search(r"(?<![a-z])(crowded|subcrowded|close|subdistant|distant)(?![a-z])", t, re.I)
        if m:
            v = {"subcrowded": "crowded"}.get(m.group(1).lower(), m.group(1).lower())
            self.put("lamellae_spacing", v, fld, snippet(t, m), "keyword")
        cols = [c for c in colours_in(t) if c in self.vocab["lamellae_color"]["states"]]
        if cols:
            self.put("lamellae_color", cols, fld, snippet(t), "keyword")

    # ---------------------------------------------------------------- stipe
    def stipe(self):
        fld = self.field("stipe")
        main = self.text("stipe")
        if not main:
            return
        dims = two_dims(main, "mm")
        if dims:
            L, W, m, nt = dims
            self.put("stipe_length", L, fld, snippet(nt, m), "regex")
            self.put("stipe_width", W, fld, snippet(nt, m), "regex")
        surf = []
        for state, pat in (("smooth", r"smooth|glabrous"), ("fibrillose", r"fibril\w*"),
                           ("floccose", r"flocc\w*|floccul\w*"), ("squamose", r"squam\w*|scales|scaly"),
                           ("striate", r"striate"), ("reticulate", r"reticul\w*")):
            if words(pat).search(main):
                surf.append(state)
        if surf:
            self.put("stipe_surface", surf, fld, snippet(main), "keyword")

        bulb = self.text("stipe", "bulb")
        self.bulb(fld, main, bulb)
        self.annulus(fld, main)
        self.volva(fld)

    def bulb(self, fld, main, bulb):
        src_text = bulb or main
        # A marginate rim is a structure, not just a shape, so it wins wherever it is mentioned;
        # otherwise the FIRST shape the description gives is the usual one ("globose to subglobose
        # to ovoid to subnapiform" is globose, "ovoid to subfusiform" is ovoid).
        pats = (("fusiform-rooting", r"(?<![a-z])(?:sub)?fusiform|rooting|radicating|radicate|root-like"),
                ("napiform", r"(?<![a-z])(?:sub)?napiform|turnip"),
                ("abrupt", r"(?<![a-z])(?<!not )(?<!non)(?:sub)?abrupt"),
                ("globose/subglobose", r"(?<![a-z])(?:subglobose|globose|ovoid|subovoid)"))
        if bulb or re.search(r"bulb", src_text, re.I):
            m = re.search(r"(?<![a-z])(?:sub)?marginate", src_text, re.I)
            if m:
                self.put("bulb_form", "marginate", fld, snippet(src_text, m), "keyword")
                return
            hits = sorted((m.start(), state, m) for state, pat in pats
                          for m in [re.search(pat, src_text, re.I)] if m)
            if hits:
                _, state, m = hits[0]
                flag = None
                others = {h[1] for h in hits[1:]} - {state}
                if state == "globose/subglobose" and "fusiform-rooting" in others and re.search(
                        r"rooting|radicat|root-like", src_text, re.I):
                    flag = "review"
                    self.conflict("bulb_form", "first shape is globose/ovoid but the bulb is also said to root")
                self.put("bulb_form", state, fld, snippet(src_text, m), "keyword", flag)
                return
        m = re.search(r"(?:no|without|lacking)\s+(?:a\s+)?(?:basal\s+)?bulb|bulb\s+absent|"
                      r"not\s+bulbous|non-?bulbous", main, re.I)
        mb = re.search(r"^\s*(?:not mentioned;\s*)?(?:lacking|absent|none)(?![a-z])", bulb or "", re.I)
        if mb:   # the stipe's own "bulb" sub-heading says there is none
            self.put("bulb_form", "none", fld, snippet(bulb, mb), "keyword")
        elif m:
            self.put("bulb_form", "none", fld, snippet(main, m), "keyword")
        elif bulb:
            self.conflict("bulb_form", "a basal bulb is described but no shape word was found")

    def annulus(self, fld, main):
        pv = self.text("stipe", "partial veil") or self.text("stipe", "annulus")
        source = "stipe › partial veil"
        if not pv:
            pv = self.text("partial veil")
            fld = self.field("partial veil") or fld
            source = "partial veil field"
        whole = " ".join(self.sub.get("stipe", {}).values()) + " " + pv
        m = re.search(r"exannulate|annulus absent|partial veil absent|without (?:a )?(?:ring|annulus)", whole, re.I)
        if m:
            self.put("annulus_type", "absent", fld, snippet(whole, m), "keyword")
            return
        if not pv:
            return
        # Ordered: a ring the source calls double is double; a ring it calls a skirt, pendent or
        # membranous is a membranous skirt even if it later "collapses" or "tears"; only then do
        # fragile / floccose words decide.
        for state, pat in (("absent", r"^\s*absent"), ("double", r"(?<![a-z])double(?!-edged)"),
                           ("membranous skirt", r"skirt|pendent|pendant|pendulous|(?<![a-z])membranous"),
                           ("fragile/floccose", r"fragile|evanescent|fugacious|floccose|flocculose|friable|"
                                                r"cortinate|fibrillose|collapsing|soon disappearing|ephemeral|"
                                                r"easily torn|falling away|submembranous|felted"),
                           ("membranous skirt", r"persistent|subpersistent|flaring")):
            m = re.search(pat, pv, re.I)
            if m:
                self.put("annulus_type", state, fld, snippet(pv, m), f"keyword ({source})")
                break
        m = re.search(r"(?<![a-z])(superior|apical|subapical|median|inferior|low on stipe)(?![a-z])", pv, re.I)
        if m:
            v = m.group(1).lower()
            v = "superior" if v in ("superior", "apical", "subapical") else (
                "inferior" if v in ("inferior", "low on stipe") else "median")
            self.put("annulus_position", v, fld, snippet(pv, m), f"keyword ({source})")

    def volva(self, fld):
        t = self.text("stipe", "universal veil") or self.text("stipe", "volva")
        if not t:
            return
        st = []
        for state, pat in (("absent", r"^\s*(?:usually\s+)?absent|^\s*none|not evident|lacking"),
                           ("saccate membranous", r"saccate|sac-?like|(?<![a-z])sac(?![a-z])|"
                                                  r"membranous,? (?:\w+ ){0,3}(?:sac|cup)|cupulate"),
                           ("limbate collar", r"limbate|(?<!glutinous )collar|(?<![a-z])limb(?![a-z])"),
                           ("marginate-bulb rim", r"marginate|rim on (?:the )?(?:top|upper)"),
                           ("circumscissile ring-zones", r"circumscissile|cothurnate|(?<![a-z])rings?(?![a-z])|"
                                                         r"concentric|girdles|belts?(?![a-z])"),
                           ("conical/pyramidal warts", r"pyramid|conic(?:al)?\s+warts"),
                           ("friable-floccose patches/warts", r"friable|flocc|patch|felted|cottony"),
                           ("powdery-mealy", r"powder|pulverul|mealy|farinose|farinaceous")):
            if re.search(pat, t, re.I):
                st.append(state)
        if "saccate membranous" in st:
            # In a sac description "limb" is the sac's free upper edge, "limbus internus" an inner
            # layer and "cottony" the texture of its outer surface — none is a separate volva form.
            if not re.search(r"limbate", t, re.I):
                st = [x for x in st if x != "limbate collar"]
            if not re.search(r"friable|patch", t, re.I):
                st = [x for x in st if x != "friable-floccose patches/warts"]
            if not re.search(r"circumscissile", t, re.I):
                st = [x for x in st if x != "circumscissile ring-zones"]
        if "limbate collar" in st and "saccate membranous" in st:
            st.remove("saccate membranous")  # "limbate volva … membranous" is a limbate volva
        flag = None
        if ("limbate collar" in st and "saccate membranous" not in st
                and re.search(r"limbate volva", t, re.I) and re.search(r"(?<![a-z])membranous", t, re.I)):
            # Tulloss's "limbate volva" (A. phalloides) is a membranous sac whose free limb rises
            # well above the bulb; a field observer calls that a sac. The locked vocabulary
            # splits sac and collar, so keep both and send the cell to review rather than
            # exclude the taxon for either answer.
            st.insert(st.index("limbate collar"), "saccate membranous")
            flag = "vocab-review"
            self.conflict("volva_form", "membranous 'limbate volva' coded as both saccate membranous "
                                        "and limbate collar; confirm how the vocabulary should map it")
        if st:
            self.put("volva_form", st, fld, snippet(t), "keyword", flag)
        elif re.search(r"warts?", t, re.I):
            self.conflict("volva_form", "generic 'warts' on stipe base; no generic-warts state in vocab")

    # ---------------------------------------------------------------- odor, chemistry
    def odor(self):
        fld = self.field("odor/taste")
        t = self.text("odor/taste", "odor") or self.text("odor/taste")
        if not t or re.match(r"\s*not recorded", t, re.I):
            return
        st = []
        for state, pat in (("none", r"none|not distinctive|indistinct|odorless|no odor|absent"),
                           ("sweet/nauseous", r"sweet|nauseous|nauseating|cloying|sickening|honey"),
                           ("raphanoid", r"radish|raphanoid"),
                           ("chlorine", r"chlorine|bleach|chlorinated"),
                           ("of decay/carrion", r"carrion|decay|putrid|rotting|rotten|dead"),
                           ("other", r"fish|garlic|alliaceous|onion|farinaceous|floury|meal|spermatic|"
                                     r"fruity|potato|earthy|musty|acid|unpleasant|pleasant|aromatic|anise")):
            if re.search(r"(?<![a-z])(?:%s)" % pat, t, re.I):
                st.append(state)
        if st:
            self.put("odor", st, fld, snippet(t), "keyword")

    def chemistry(self):
        fld = self.field("macrochemicaltests")
        t = self.text("macrochemicaltests")
        if not t:
            return
        m = re.search(r"KOH(?:\s+on\s[\w ]+?)?\s*[-–:]\s*([^;.]+)", t)
        if m:
            r = m.group(1).lower()
            v = "none" if re.match(r"\s*(negative|no reaction|none|nil)", r) else (
                "yellow" if "yellow" in r else "other")
            self.put("koh_pileus", v, fld, snippet(t, m), "regex")
        st = []
        for enz in ("tyrosinase", "laccase"):
            m = re.search(enz + r"[^.;]*?(?:\s[-–]|:)\s*(negative|positive|no reaction|[a-z]+)", t, re.I)
            if m:
                neg = re.match(r"negative|no reaction", m.group(1), re.I)
                st.append(f"{enz} {'-' if neg else '+'}")
        if re.search(r"Melzer|H2SO4|H₂SO₄|guaiac|phenol|FeSO4|NH4OH|ammonia", t):
            st.append("other")
        if st:
            self.put("spot_tests_other", st, fld, snippet(t), "regex")

    # ---------------------------------------------------------------- ecology, region, toxicity
    def ecology(self):
        fld = self.field("ecology")
        t = self.text("ecology")
        if t:
            hosts = [fam for fam, pat in HOSTS if re.search(r"(?<![A-Za-z])(?:%s)(?![a-z])" % pat, t)]
            if hosts:
                self.put("host_family", hosts, fld, snippet(t), "keyword")
        geo = " ".join(filter(None, [t, self.text("material examined")]))
        regions = [r for r, pat in REGIONS if re.search(r"(?<![A-Za-z])(?:%s)(?![a-z])" % pat, geo, re.I)]
        if regions:
            src_field = fld or self.field("material examined")
            self.put("region", regions, src_field, snippet(geo), "keyword",
                     loc=" + ".join(n for n in ("ecology", "material examined") if self.text(n)))

    def toxicity(self):
        t = " ".join(self.text(n) for n in ("discussion", "intro", "ecology"))
        if not t.strip():
            return
        m = re.search(r"amatoxin|amanitin|deadly poisonous|fatal poisonings?", t, re.I)
        if m:
            self.put("toxicity", "deadly (amatoxins)", self.field("discussion"), snippet(t, m), "keyword")
            return
        m = re.search(r"toxic|poisonous|ibotenic|muscimol|norleucine|poisoning", t, re.I)
        if m and not re.search(r"non-?toxic|not toxic", t, re.I):
            self.put("toxicity", "toxic", self.field("discussion"), snippet(t, m), "keyword")
            return
        m = re.search(r"(?<!in)(?<!not )edible", t, re.I)
        if m:
            self.put("toxicity", "reportedly edible", self.field("discussion"), snippet(t, m), "keyword")

    def uv_tissue(self):
        t = self.text("universal veil")
        if not t or UNKNOWN_MARKERS.fullmatch(t.strip()):
            return
        fil = re.search(r"filamentous[^;]*?(dominat|dominant|abundant|plentiful|very common)", t, re.I)
        inf = re.search(r"inflated cells[^;]*?(dominat|dominant|abundant|plentiful|very common)", t, re.I)
        if fil and inf:
            self.put("uv_tissue", "mixed", self.field("universal veil"), snippet(t, fil), "regex")
        elif fil or inf:
            v = "filamentous-dominated" if fil else "abundant inflated cells"
            self.put("uv_tissue", v, self.field("universal veil"), snippet(t, fil or inf), "regex")

    def run(self):
        for step in (self.placement, self.spores, self.basidia, self.pileus, self.context_change,
                     self.pileipellis, self.lamellae, self.stipe, self.odor, self.chemistry,
                     self.ecology, self.toxicity, self.uv_tissue):
            step()
        # characters that never apply outside their scope (e.g. sections are Amanita-only)
        genus = self.rec.get("placement", {}).get("genus")
        for cid in list(self.cells):
            ap = self.vocab[cid].get("appliesTo", "all")
            if ap != "all" and ap != genus:
                del self.cells[cid]
        return self.cells, self.conflicts


def colours_in(text):
    t = re.sub(r"\(e\.g\.,?[^)]*\)", " ", text)       # Methuen codes / examples
    t = t.split(" in age")[0] if len(t.split(" in age")[0]) > 40 else t
    found = []
    for state, pat in COLOURS:
        if re.search(r"(?<![a-z])(?:%s)(?![a-z])" % pat, t, re.I):
            found.append(state)
    return found


# =========================================================================== driver
def taxon_id(slug):
    return re.sub(r"[^a-z0-9]+", "_", slug.lower()).strip("_")


def rank_of(slug):
    if "-var-" in slug:
        return "variety"
    if "-f-" in slug:
        return "form"
    return "species"


# The fields whose text a reviewer needs to see for the field characters (review.READ_FROM).
PASSAGE_FIELDS = ("pileus", "stipe", "partial veil", "pileus context", "stipe context")


def passages(rec):
    """{"field › sub-heading" or "field": full text} for PASSAGE_FIELDS, in source order."""
    out = {}
    for name in PASSAGE_FIELDS:
        for key, text in subfields(rec.get("fields", {}).get(name)).items():
            if text:
                out[f"{name} › {key}" if key else name] = text
    return out


def code_all(records, chars):
    vocab = {c["id"]: c for c in chars}
    scored = [c for c in chars if not c.get("display_only")]
    matrix, taxa, conflicts = {}, [], []
    for rec in records:
        tid = taxon_id(rec["slug"])
        rec = dict(rec, _id=tid)
        cells, conf = Coder(rec, vocab).run()
        matrix[tid] = {c["id"]: cells[c["id"]] for c in chars if c["id"] in cells}
        conflicts.extend(conf)
        n_scored = sum(1 for c in scored if c["id"] in cells)
        p = rec.get("placement", {})
        taxa.append({
            "id": tid,
            "name": strip_tags(rec.get("name", "")),
            "authorship": rec.get("author", ""),
            "rank": rank_of(rec["slug"]),
            "genus": p.get("genus") or rec["slug"].split("-")[0].capitalize(),
            "subgenus": p.get("subgenus") if p.get("genus") == "Amanita" else None,
            "section": p.get("section") if p.get("genus") == "Amanita" else None,
            "stirps": p.get("stirps"),
            "sourceUrl": rec["url"],
            "thumbnail": "",
            "completeness": round(n_scored / len(scored), 3),
            "coded_characters": len(cells),
            "is_stub": len(cells) < 5,
            # which parts of the description exist on the source page, so a missing cell can be
            # told apart: "the source says nothing here" vs "the source says something we did not code"
            "source_fields": sorted(f"{name} › {key}" if key else name
                                    for name, fld in rec.get("fields", {}).items()
                                    for key, text in subfields(fld).items()
                                    if text and not UNKNOWN_MARKERS.fullmatch(text.strip())),
        })
    return matrix, taxa, conflicts


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", default=os.path.join(ROOT, "cache", "records.json"))
    ap.add_argument("--out", default=DATA)
    a = ap.parse_args(argv)
    if not os.path.exists(a.records):
        sys.exit(f"missing {a.records} — run: python3 scraper/scrape.py crawl")
    records = json.load(open(a.records, encoding="utf-8"))["records"]
    chars = json.load(open(os.path.join(DATA, "characters.json"), encoding="utf-8"))["characters"]
    matrix, taxa, conflicts = code_all(records, chars)

    def dump(obj, name):
        with open(os.path.join(a.out, name), "w", encoding="utf-8", newline="\n") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
            f.write("\n")
    dump(matrix, "matrix.json")
    dump({"taxa": taxa}, "taxa.json")
    dump({"conflicts": conflicts}, "conflicts.json")
    dump({"about": "Generated by pipeline/extract.py from the cached crawl — do not edit. Source text "
                   "the field characters are read from; the review queue shows it and review.py hashes it.",
          "source": json.load(open(a.records, encoding="utf-8")).get("source"),
          "passages": {taxon_id(r["slug"]): passages(r) for r in records}}, "source_passages.json")
    cov = {}
    for cells in matrix.values():
        for k in cells:
            cov[k] = cov.get(k, 0) + 1
    print(f"{len(taxa)} taxa coded, {len(conflicts)} conflicts for review")
    print("coverage: " + " · ".join(f"{c['id']} {cov.get(c['id'], 0)}/{len(taxa)}" for c in chars))


if __name__ == "__main__":
    main()
