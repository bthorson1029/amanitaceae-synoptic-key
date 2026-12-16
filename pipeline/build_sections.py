#!/usr/bin/env python3
"""Emit data/sections.json: editorial section trait profiles + the Simple-mode question set.

Everything in this file is an EDITORIAL PRIOR (Bas 1969; Tulloss, Studies in the Amanitaceae;
Cui et al. 2018), not data pulled from the source. It is kept out of matrix.json on purpose.

How the app uses a profile (see scoreSections() in web/app.template.html):
    a selection that intersects a trait's states           -> +w   support
    a selection that misses it entirely                    -> -w   conflict (demotes, never deletes)
    a selection on a character the profile is silent about ->  0   (rule 2 at section level)
Sections are RANKED by this score. A taxon is never removed because of a profile.

Weights: w=3 asserts "nearly diagnostic for the section" — the claim most in need of review.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def T(char, states, w, note):
    return {"char": char, "states": list(states), "w": w, "note": note}


DISCLAIMER = ("Section trait profiles are editorial priors (Bas 1969; Tulloss, Studies in the Amanitaceae; Cui et al. 2018) used only to RANK sections. They are not derived from the source descriptions and never eliminate a taxon. Per-taxon values in matrix.json remain the only source-derived data.")

# --------------------------------------------------------------------------- citations
# Where the profiles come from, kept apart from the species descriptions (matrix.json) and
# from each other: the *section concept* has published sources; the *weights* do not.
WEIGHT_BASIS = {
    "status": "editorial, unvalidated",
    "statement": ("Trait weights (w = 1 to 3) are editorial judgments drafted for this pilot. They are "
                  "not taken from a published key or from the species descriptions, and they have not "
                  "been tested against identified specimens. w = 3 asserts that a trait is nearly "
                  "diagnostic for the section; each trait's 'note' gives the reasoning. They are the "
                  "first thing the voucher benchmark (action plan item 3) should test."),
    "trait_citations": "not yet recorded: no trait has a page-level citation yet",
}
CONCEPT_SOURCES = {
    "cui2018": "Cui Y-Y, Cai Q, Tang L-P, Liu J-W, Yang ZL. 2018. The family Amanitaceae: molecular "
               "phylogeny, higher-rank taxonomy and the species in China. Fungal Diversity 91: 5–230.",
    "tulloss": "Tulloss RE, Yang ZL (eds). Studies in the Amanitaceae (amanitaceae.org), section pages.",
    "bas1969": "Bas C. 1969. Morphology and subdivision of Amanita and a monograph of its section "
               "Lepidella. Persoonia 5: 285–579.",
}
# Which sources each section's concept (circumscription and diagnostic characters) rests on.
SECTION_BASIS = {
    "Vaginatae": ["cui2018", "tulloss"], "Amanita": ["cui2018", "tulloss"],
    "Caesareae": ["cui2018", "tulloss"], "Amarrendiae": ["cui2018", "tulloss"],
    "Phalloideae": ["cui2018", "tulloss", "bas1969"], "Validae": ["cui2018", "tulloss", "bas1969"],
    "Amidella": ["cui2018", "tulloss", "bas1969"], "Roanokenses": ["cui2018", "tulloss", "bas1969"],
    "Strobiliformes": ["cui2018", "tulloss", "bas1969"], "Lepidella": ["cui2018", "tulloss", "bas1969"],
    "Arenariae": ["cui2018", "tulloss"],
}


SECTIONS = [
    {
        "id": "Vaginatae",
        "subgenus": "Amanita",
        "label": "sect. Vaginatae",
        "common": "the grisettes",
        "gloss": "Ringless, with a tall loose sac at the base and a strongly grooved cap margin. If there is no ring and the margin is deeply lined, start here.",
        "review": "stable — the most field-recognisable section",
        "traits": [
            T("annulus_type", ["absent"], 3,
              "grisettes are ringless; this is the single strongest field cue"),
            T("pileus_striation", ["long-striate/sulcate"], 3,
              "margin deeply grooved for a quarter of the radius or more"),
            T("volva_form", ["saccate membranous"], 3,
              "a tall, free, membranous sac (a true volva)"),
            T("bulb_form", ["none"], 2,
              "stipe base tapers into the sac, no distinct bulb"),
            T("uv_remnants_pileus", ["absent", "patches"], 2,
              "cap usually bald, occasionally with one big sheet of volva"),
            T("context_color_change", ["unchanging"], 1,
              "flesh does not redden"),
            T("spore_amyloid", ["inamyloid"], 3,
              "subgenus Amanita — confirmatory, not required"),
            T("spore_shape", ["globose", "subglobose"], 1,
              "spores usually round"),
        ],
    },
    {
        "id": "Amanita",
        "subgenus": "Amanita",
        "label": "sect. Amanita",
        "common": "fly agarics and panthers",
        "gloss": "Ringed, with the universal veil left as warts or patches on the cap and as concentric rings or a rim on a rounded bulb — never a tall free sac.",
        "review": "stable",
        "traits": [
            T("annulus_type", ["membranous skirt", "fragile/floccose"], 2,
              "a ring is present, usually a skirt"),
            T("uv_remnants_pileus", ["patches", "floccose", "powdery"], 3,
              "the classic spots on a fly agaric"),
            T("volva_form", ["circumscissile ring-zones", "friable-floccose patches/warts", "marginate-bulb rim", "powdery-mealy"], 3,
              "veil breaks up into rings/scales on the bulb rather than forming a sac"),
            T("pileus_striation", ["short-striate"], 2,
              "margin lined only near the edge"),
            T("bulb_form", ["globose/subglobose", "abrupt", "marginate"], 2,
              "a rounded or abruptly enlarged base"),
            T("pileus_color", ["red", "orange", "yellow", "brown", "tan", "white"], 1,
              "bright caps are common but not required"),
            T("koh_pileus", ["none"], 1,
              "no strong KOH reaction in most of the section"),
            T("spore_amyloid", ["inamyloid"], 3,
              "subgenus Amanita — confirmatory"),
        ],
    },
    {
        "id": "Caesareae",
        "subgenus": "Amanita",
        "label": "sect. Caesareae",
        "common": "Caesar's mushrooms and allies",
        "gloss": "Ringed AND with a tall white sac, cap usually warm-coloured and bald, margin lined. The combination of a skirt plus a free sac plus a striate margin is the giveaway.",
        "review": "stable",
        "traits": [
            T("annulus_type", ["membranous skirt"], 3,
              "persistent skirt — this separates it from Vaginatae"),
            T("volva_form", ["saccate membranous"], 3,
              "tall white free sac — this separates it from sect. Amanita"),
            T("pileus_striation", ["short-striate", "long-striate/sulcate"], 2,
              "margin lined"),
            T("uv_remnants_pileus", ["absent"], 2,
              "cap bald — the volva stays at the base"),
            T("pileus_color", ["orange", "red", "yellow"], 2,
              "warm caps in the classic species"),
            T("lamellae_color", ["yellow", "cream/ivory"], 1,
              "gills often yellow"),
            T("bulb_form", ["none"], 1,
              "base cylindric inside the sac"),
            T("spore_amyloid", ["inamyloid"], 3,
              "subgenus Amanita — confirmatory"),
        ],
    },
    {
        "id": "Amarrendiae",
        "subgenus": "Amanita",
        "label": "sect. Amarrendiae",
        "common": "southern-hemisphere Amanita (incl. sequestrate forms)",
        "gloss": "A mostly Australian and South American section of subgenus Amanita (inamyloid spores), including species that never open properly (sequestrate). Field circumscription is weak — treat a hit here as provisional.",
        "review": "NEW, PROVISIONAL (Cui et al. 2018) — thin profile, deliberately low-weighted; needs Bryce's review",
        "traits": [
            T("spore_amyloid", ["inamyloid"], 3,
              "subgenus Amanita — confirmatory"),
            T("volva_form", ["friable-floccose patches/warts", "limbate collar"], 1,
              "veil fragile, left as patches or a low collar"),
            T("region", ["Australasia", "Central/South America"], 1,
              "southern-hemisphere distribution"),
            T("host_family", ["Myrtaceae", "other"], 1,
              "with eucalypts or Nothofagus"),
        ],
    },
    {
        "id": "Phalloideae",
        "subgenus": "Amanitina",
        "label": "sect. Phalloideae",
        "common": "death caps and destroying angels",
        "gloss": "Ringed, with a sac at the base, and a SMOOTH (unlined) cap margin. The deadly amatoxin species live here.",
        "review": "stable — and the section where a wrong call is lethal",
        "danger": "Contains the amatoxin-producing species. Nothing in this tool may be used to decide edibility.",
        "traits": [
            T("annulus_type", ["membranous skirt"], 3,
              "persistent membranous skirt"),
            T("volva_form", ["saccate membranous"], 3,
              "a true sac at the base"),
            T("pileus_striation", ["nonstriate"], 3,
              "smooth margin — this is what separates it from Caesareae"),
            T("uv_remnants_pileus", ["absent", "patches"], 2,
              "cap normally bald"),
            T("bulb_form", ["globose/subglobose", "none"], 1,
              "rounded base inside the sac"),
            T("pileus_color", ["olive/green", "white", "yellow", "brown", "gray"], 1,
              "green-capped or plain white"),
            T("odor", ["sweet/nauseous", "none"], 1,
              "sickly-sweet with age in several species"),
            T("context_color_change", ["unchanging"], 1,
              "flesh unchanging"),
            T("spore_amyloid", ["amyloid"], 3,
              "subgenus Amanitina — confirmatory"),
            T("spore_shape", ["globose", "subglobose"], 1,
              "spores round to nearly round"),
        ],
    },
    {
        "id": "Validae",
        "subgenus": "Amanitina",
        "label": "sect. Validae",
        "common": "blushers and their relatives",
        "gloss": "Ringed, smooth margin, and NO sac — the base is a firm bulb, often rimmed, with the veil left as crumbly patches. Flesh frequently reddens.",
        "review": "stable",
        "traits": [
            T("annulus_type", ["membranous skirt"], 3,
              "a well-formed ring"),
            T("volva_form", ["friable-floccose patches/warts", "marginate-bulb rim", "circumscissile ring-zones", "powdery-mealy"], 3,
              "crumbly veil on a bulb, never a free sac"),
            T("pileus_striation", ["nonstriate"], 3,
              "margin smooth"),
            T("bulb_form", ["marginate", "napiform", "abrupt", "globose/subglobose"], 3,
              "a firm, often rimmed bulb"),
            T("context_color_change", ["reddening", "yellowing", "unchanging"], 2,
              "reddening flesh (the blusher) is a strong pointer into this section"),
            T("uv_remnants_pileus", ["patches", "floccose", "powdery"], 2,
              "warts/patches on the cap"),
            T("spore_amyloid", ["amyloid"], 3,
              "subgenus Amanitina — confirmatory"),
            T("spore_shape", ["ellipsoid", "broadly ellipsoid"], 1,
              "spores usually ellipsoid"),
        ],
    },
    {
        "id": "Amidella",
        "subgenus": "Amanitina",
        "label": "sect. Amidella",
        "common": "the 'volvate Lepidella'",
        "gloss": "A thick sac at the base plus a thin, often collapsing ring, and flesh that reddens strongly when cut. Spores are notably elongate.",
        "review": "prior — field separation from Phalloideae rests mainly on the reddening flesh",
        "traits": [
            T("volva_form", ["saccate membranous"], 3,
              "thick, often stained sac"),
            T("context_color_change", ["reddening"], 3,
              "strong reddening is the field character for this section"),
            T("annulus_type", ["fragile/floccose", "membranous skirt", "absent"], 1,
              "ring thin and easily lost"),
            T("pileus_striation", ["nonstriate", "short-striate"], 2,
              "margin smooth or barely lined"),
            T("uv_remnants_pileus", ["absent", "patches"], 1,
              "cap usually bald"),
            T("pileus_color", ["white", "cream/ivory", "tan", "brown"], 1,
              "pale caps"),
            T("bulb_form", ["none", "fusiform-rooting"], 1,
              "base tapering rather than bulbous"),
            T("spore_amyloid", ["amyloid"], 3,
              "subgenus Amanitina — confirmatory"),
            T("spore_shape", ["elongate", "cylindric", "ellipsoid"], 2,
              "distinctly long spores (high Q)"),
        ],
    },
    {
        "id": "Roanokenses",
        "subgenus": "Amanitina",
        "label": "sect. Roanokenses",
        "common": "ringless lepidelloid Amanita",
        "gloss": "Powdery to shaggy veil everywhere, a ring that is floccose or missing altogether, a rooting or turnip-shaped base, and a smooth margin.",
        "review": "prior — treated as a section here per the locked vocabulary; several authors rank it as a subsection of Lepidella",
        "traits": [
            T("annulus_type", ["fragile/floccose", "absent"], 3,
              "ring floccose and evanescent, or none"),
            T("volva_form", ["friable-floccose patches/warts", "powdery-mealy", "conical/pyramidal warts"], 3,
              "crumbly, powdery or warty veil — never a sac"),
            T("uv_remnants_pileus", ["floccose", "powdery", "patches", "conical/pyramidal warts"], 2,
              "shaggy or mealy cap; some species (A. cokeri) carry frankly conical warts, which is why this trait alone does not separate Roanokenses from Lepidella"),
            T("bulb_form", ["napiform", "fusiform-rooting", "abrupt"], 3,
              "turnip-shaped or rooting base"),
            T("pileus_striation", ["nonstriate"], 2,
              "margin smooth"),
            T("pileus_color", ["white", "cream/ivory", "tan"], 1,
              "typically pale"),
            T("margin_appendiculate", ["true"], 1,
              "veil fragments often hang from the cap edge"),
            T("spore_amyloid", ["amyloid"], 3,
              "subgenus Amanitina — confirmatory"),
        ],
    },
    {
        "id": "Strobiliformes",
        "subgenus": "Amanitina",
        "label": "sect. Strobiliformes",
        "common": "the big warty lepidellas",
        "gloss": "Large, pale, stout Amanita with warts or thick patches on the cap, a creamy or shaggy ring that soon falls apart, and a big swollen or rooting base. Split from the old broad Lepidella by Cui et al. 2018.",
        "review": "NEW (Cui et al. 2018) — profile drafted from Tulloss's section page and type species A. strobiliformis; needs Bryce's review",
        "traits": [
            T("uv_remnants_pileus", ["conical/pyramidal warts", "patches", "floccose", "powdery"], 2,
              "warts or thick patches; many species also mealy"),
            T("volva_form", ["friable-floccose patches/warts", "conical/pyramidal warts", "powdery-mealy"], 2,
              "veil crumbles into warts and patches on the bulb — never a sac"),
            T("bulb_form", ["fusiform-rooting", "napiform", "abrupt", "marginate"], 2,
              "large swollen to rooting bulb"),
            T("annulus_type", ["fragile/floccose"], 2,
              "ring creamy or floccose, soon collapsing"),
            T("pileus_striation", ["nonstriate"], 2,
              "margin smooth"),
            T("margin_appendiculate", ["true"], 2,
              "cap edge hung with veil fragments"),
            T("pileus_color", ["white", "cream/ivory", "gray", "tan"], 1,
              "pale to grayish"),
            T("spore_amyloid", ["amyloid"], 3,
              "subgenus Amanitina — confirmatory"),
        ],
    },
    {
        "id": "Lepidella",
        "subgenus": "Lepidella",
        "label": "sect. Lepidella",
        "common": "the shaggy saprotrophic lepidellas",
        "gloss": "In the narrow modern sense (Cui et al. 2018), the only section of subgenus Lepidella: A. vittadinii, A. thiersii and allies. Cap and stipe shaggy with soft scales, ring floccose or membranous, little or no bulb; many grow in grass rather than with trees.",
        "review": "REVISED (Cui et al. 2018) — moved from subg. Amanitina to subg. Lepidella and narrowed; the old broad-Lepidella traits (pyramidal warts, rooting bulb) now sit with Strobiliformes and Roanokenses",
        "traits": [
            T("uv_remnants_pileus", ["floccose", "patches"], 2,
              "soft felted or shaggy scales, not hard pyramids"),
            T("stipe_surface", ["squamose", "floccose"], 2,
              "stipe shaggy with recurved scales"),
            T("volva_form", ["friable-floccose patches/warts", "circumscissile ring-zones"], 2,
              "veil left as shaggy zones on the lower stipe"),
            T("bulb_form", ["none", "fusiform-rooting"], 1,
              "little or no bulb"),
            T("annulus_type", ["fragile/floccose", "membranous skirt"], 1,
              "ring floccose to membranous"),
            T("pileus_striation", ["nonstriate"], 1,
              "margin smooth"),
            T("pileus_color", ["white", "cream/ivory", "tan"], 1,
              "white to pale"),
            T("spore_amyloid", ["amyloid"], 3,
              "subgenus Lepidella — confirmatory"),
        ],
    },
    {
        "id": "Arenariae",
        "subgenus": "Amanitina",
        "label": "sect. Arenariae",
        "common": "sand-dune lepidelloid Amanita",
        "gloss": "A small, mostly Australasian/coastal group with a powdery-mealy veil and a smooth margin. Field circumscription is weak — treat a hit here as provisional.",
        "review": "PROVISIONAL — thin profile, deliberately low-weighted so it never outranks a well-supported section. Needs Bryce's review before the full crawl.",
        "traits": [
            T("volva_form", ["powdery-mealy", "friable-floccose patches/warts"], 2,
              "mealy veil"),
            T("uv_remnants_pileus", ["powdery", "floccose"], 2,
              "mealy cap"),
            T("pileus_striation", ["nonstriate"], 1,
              "margin smooth"),
            T("pileus_color", ["white", "cream/ivory", "tan"], 1,
              "pale"),
            T("spore_amyloid", ["amyloid"], 2,
              "subgenus Amanitina — confirmatory"),
        ],
    },
]

# Genera in the family that sit outside the Amanita sections, plus a bucket for Amanita taxa
# whose section is not recorded. These are CONTAINERS: never scored, never hidden (rule 2).
OTHER_GROUPS = [
    {"id": "__limacella", "genus": "Limacella", "label": "Limacelloideae", "common": "the slimy caps", "gloss": "Subfamily Limacelloideae: Limacella, Limacellopsis, Catatrama and Zhuliangomyces (Cui et al. 2018; Redhead 2019). Viscid to glutinous cap, no volva, ring present or absent. Not divided into sections in this key.", "review": "n/a", "traits": []},
    {"id": "__unplaced", "genus": "Amanita", "label": "Section not recorded", "common": "", "gloss": "Taxa whose section is not stated in the source. Under the “unknown never eliminates” rule these stay candidates and are shown here rather than dropped.", "review": "n/a", "traits": []},
]

# ---------------------------------------------------------------------------
# Simple mode ("Just tell me the group"): a short, fixed, one-screen checklist.
#
# Invariants, both asserted at build time by build_simple():
#   1. every question is a tier:"field" character — no scope, no reagent;
#   2. at least one section profile actually uses it — otherwise it cannot move the ranking.
# Simple mode writes into exactly the same selection object the advanced key uses, so the
# two routes cannot disagree. `plain` maps vocabulary state -> what a beginner is shown; the
# vocabulary term itself stays available on hover. A state with no entry shows the raw term.
# ---------------------------------------------------------------------------
def Q(char, prompt, hint, plain, order=None):
    return {"char": char, "prompt": prompt, "hint": hint, "plain": plain, "order": order}


SIMPLE_INTRO = ("Answer whatever you can see. Skip anything you are unsure about — leaving a row blank never rules anything out.")

SIMPLE_QUESTIONS = [
    Q("annulus_type", "Is there a ring on the stem?",
      "Look for a skirt or a ragged zone partway up. If the mushroom is old the ring may have fallen off — pick “not sure” rather than guessing.",
      {
          "absent": "No ring at all",
          "membranous skirt": "Yes — a distinct skirt",
          "fragile/floccose": "Yes — but flimsy, shaggy or half-gone",
          "double": "Yes — a double ring",
      }),
    Q("volva_form", "What is at the very base of the stem?",
      "Dig the whole base out of the ground — this is the single most informative character in the family, and it is destroyed by pulling the mushroom.",
      {
          "saccate membranous": "A loose bag or cup you can put a finger into",
          "limbate collar": "A collar with a free rim on top of the bulb",
          "friable-floccose patches/warts": "Crumbly patches or warts, no bag",
          "conical/pyramidal warts": "Hard pointed warts",
          "powdery-mealy": "Powdery or mealy, like flour",
          "circumscissile ring-zones": "Concentric rings or bands around the bulb",
          "marginate-bulb rim": "A sharp rim or gutter around the bulb",
          "absent": "Nothing — the base is bare",
      }),
    Q("pileus_striation", "Is the edge of the cap lined or grooved?",
      "Hold the cap edge-on against the light. Radial lines that read through as grooves are what matters, not the colour streaking.",
      {
          "nonstriate": "Smooth — no lines",
          "short-striate": "Lightly lined right at the rim",
          "long-striate/sulcate": "Deeply grooved, well in from the rim",
      }),
    Q("uv_remnants_pileus", "Is anything left sitting on top of the cap?",
      "Rain washes these off, so their absence is weaker evidence than their presence.",
      {
          "conical/pyramidal warts": "Hard pointed warts",
          "patches": "One or a few flat patches or sheets",
          "floccose": "Soft shaggy scales or flakes",
          "powdery": "Powder or meal",
          "absent": "Nothing — the cap is bald",
      }),
    Q("bulb_form", "What shape is the very bottom of the stem?",
      "Judge this after you have cleaned the soil off.",
      {
          "none": "No bulb — the stem just ends",
          "globose/subglobose": "A round ball",
          "napiform": "Turnip-shaped",
          "marginate": "A bulb with a distinct rim or shoulder",
          "fusiform-rooting": "Tapering into a deep root",
          "abrupt": "Swelling abruptly, like a spinning top",
      }),
    Q("context_color_change", "Does the cut flesh change colour?",
      "Slice the stem lengthwise and wait a few minutes.",
      {
          "unchanging": "No change",
          "reddening": "Turns pink or red",
          "yellowing": "Turns yellow",
          "other": "Some other colour change",
      }),
    Q("margin_appendiculate", "Are there scraps of veil hanging off the cap edge?",
      "Little tags or a fringe on the rim of the cap, like torn tissue paper.",
      {
          "true": "Yes — a fringe of veil scraps",
          "false": "No — the edge is clean",
      }),
    Q("pileus_color", "What colour is the cap?",
      "Pick every colour that applies — caps fade, and many species run through a range.",
      {}),
]


def observed_states():
    """What the source-derived matrix actually holds for each section (for the review note).
    Categorical/boolean characters only, values sorted; numeric ranges are skipped."""
    chars = {c["id"]: c for c in
             json.load(open(os.path.join(DATA, "characters.json"), encoding="utf-8"))["characters"]}
    taxa = json.load(open(os.path.join(DATA, "taxa.json"), encoding="utf-8"))["taxa"]
    matrix = json.load(open(os.path.join(DATA, "matrix.json"), encoding="utf-8"))
    obs = {}
    for t in taxa:
        sec = t.get("section")
        if not sec:
            continue
        o = obs.setdefault(sec, {"n_taxa": 0, "states": {}})
        o["n_taxa"] += 1
        for cid, cell in matrix.get(t["id"], {}).items():
            c = chars.get(cid)
            if c is None or c["type"] == "num":
                continue
            v = cell["value"]
            vals = v if isinstance(v, list) else [v]
            bucket = o["states"].setdefault(cid, set())
            bucket.update(str(x) for x in vals)
    for o in obs.values():
        o["states"] = {k: sorted(v) for k, v in o["states"].items()}
    return obs


def build_simple(chars_by_id):
    out = []
    for q in SIMPLE_QUESTIONS:
        c = chars_by_id.get(q["char"])
        if c is None:
            raise SystemExit(f"simple-mode question references unknown character {q['char']!r}")
        if c["tier"] != "field":
            raise SystemExit(f"{q['char']} is tier {c['tier']!r}: Simple mode is field-observable characters only")
        users = [s for s in SECTIONS if any(t["char"] == q["char"] for t in s["traits"])]
        if not users:
            raise SystemExit(f"{q['char']} is used by no section profile, so it cannot move the "
                             "section ranking — drop it or add it to a profile")
        # power: share of section pairs whose profiles expect disjoint state sets
        sigs = [frozenset(t["states"]) for s in users for t in s["traits"] if t["char"] == q["char"]]
        pairs = sep = 0
        for i in range(len(sigs)):
            for j in range(i + 1, len(sigs)):
                pairs += 1
                if not (sigs[i] & sigs[j]):
                    sep += 1
        power = round(sep / pairs, 3) if pairs else 0.0
        weight = sum(t["w"] for s in users for t in s["traits"] if t["char"] == q["char"])
        states = q["order"] or ([str(s) for s in c["states"]] if c["states"] else ["true", "false"])
        unknown = set(q["plain"]) - set(states)
        if unknown:
            raise SystemExit(f"{q['char']}: plain labels for states not in the vocabulary: {sorted(unknown)}")
        out.append({"char": q["char"], "prompt": q["prompt"], "hint": q["hint"],
                    "type": c["type"], "label": c["label"],
                    "states": [{"v": s, "label": q["plain"].get(s, s)} for s in states],
                    "power": power, "profile_weight": weight, "used_by": len(users)})
    return out


def main(out_path=None):
    obs = observed_states()
    chars_by_id = {c["id"]: c for c in
                   json.load(open(os.path.join(DATA, "characters.json"), encoding="utf-8"))["characters"]}
    for s in SECTIONS:
        for t in s["traits"]:
            if t["char"] not in chars_by_id:
                raise SystemExit(f"{s['id']}: trait on unknown character {t['char']!r}")
    simple = build_simple(chars_by_id)

    sections = []
    missing = [s["id"] for s in SECTIONS if s["id"] not in SECTION_BASIS]
    if missing:
        raise SystemExit(f"no concept sources recorded for {missing}; add them to SECTION_BASIS")
    for s in SECTIONS:
        sections.append({**s, "status": "prior",
                         "concept_basis": SECTION_BASIS[s["id"]],
                         "observed": obs.get(s["id"], {"n_taxa": 0, "states": {}}),
                         "max_support": sum(t["w"] for t in s["traits"])})
    for g in OTHER_GROUPS:
        sections.append({**g, "status": "container",
                         "observed": obs.get(g["id"], {"n_taxa": 0, "states": {}}),
                         "max_support": 0})

    payload = {
        "version": 1,
        "status": "prior",
        "disclaimer": DISCLAIMER,
        "sources": CONCEPT_SOURCES,
        "weight_basis": WEIGHT_BASIS,
        "sections": sections,
        "simple": {"intro": SIMPLE_INTRO, "questions": simple},
    }
    out_path = out_path or os.path.join(DATA, "sections.json")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(f"Wrote {len(sections)} section profiles -> {out_path}")
    for s in sections:
        if s["status"] != "prior":
            continue
        print(f"  {s['id']:<14} {len(s['traits']):>2} traits, max support {s['max_support']:>2}   "
              f"coded taxa in data: {s['observed']['n_taxa']}")
    print(f"\nSimple mode: {len(simple)} field questions "
          f"(all validated as field-tier and used by a section profile)")
    for q in sorted(simple, key=lambda q: -q["power"]):
        note = ("  <- cannot split the sections that use it; only separates them from the rest"
                if q["power"] == 0 else "")
        print(f"  {q['char']:<22} power {q['power']:.2f}  profile weight {q['profile_weight']:>2}  "
              f"used by {q['used_by']} sections{note}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
