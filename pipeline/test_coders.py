#!/usr/bin/env python3
"""Regression tests for the scraper's parser and the extract.py keyword/regex coders.

    python3 pipeline/test_coders.py

No network. Two kinds of case:

* fixture cases parse the saved pages in tests/fixtures/ (real dikarya.us markup, trimmed)
  through scraper/scrape.py and then extract.py, end to end;
* synthetic cases feed full-text-style wording for one field straight to the coders, so
  each trap the pilot found (amyloid ⊂ inamyloid, "L-tyrosine", bare "bulb", generic
  "warts", microstructure in the partial-veil field, …) has a test that names it.

Run after every change to extract.py or scrape.py. Exit status is non-zero on failure.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "scraper"), os.path.join(ROOT, "pipeline")]
import extract  # noqa: E402
import scrape   # noqa: E402

FIX = os.path.join(ROOT, "tests", "fixtures")
CHARS = json.load(open(os.path.join(ROOT, "data", "characters.json"), encoding="utf-8"))["characters"]


def page(slug):
    return scrape.parse_species(open(os.path.join(FIX, slug + ".html"), encoding="utf-8").read(), slug)


def synth(fields, genus="Amanita", slug="amanita-testii", **place):
    """A record with the given fields; values are HTML strings (plain text is fine)."""
    recf = {}
    for k, v in fields.items():
        runs = v if isinstance(v, list) else [{"text": extract.strip_tags(v), "conf": "high"}]
        h = v if isinstance(v, str) else "".join(r["text"] for r in v)
        recf[k] = {"html": h, "text": extract.strip_tags(h), "runs": runs}
    p = {"subfamily": None, "genus": genus, "subgenus": None, "section": None, "stirps": None}
    p.update(place)
    return {"slug": slug, "url": "x", "name": slug, "author": "", "placement": p, "fields": recf}


def code(rec):
    m, t, c = extract.code_all([rec], CHARS)
    return m[extract.taxon_id(rec["slug"])], t[0], c


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


# ------------------------------------------------------------------ scraper / fixtures
@case
def index_lists_taxa_with_completeness():
    names = scrape.parse_index(open(os.path.join(FIX, "index.html"), encoding="utf-8").read())
    by = {n["slug"]: n for n in names}
    assert "section-vaginatae" not in by and "amanita" not in by, "rank pages must be skipped"
    assert by["amanita-abrupta"]["completeness"] == "detailed"
    assert by["limacella-alachuana"]["completeness"] == "partially detailed"
    assert by["zhuliangomyces-illinitus"]["author"] == "(Fr. : Fr.) Redhead"
    assert by["amanita-alboumbelliformis"]["completeness"] == "unstated"


@case
def species_page_reads_technical_tab_only():
    r = page("amanita-phalloides")
    assert "BRIEF TAB" not in json.dumps(r), "brief tab text leaked into the record"
    assert r["placement"]["subgenus"] == "Amanitina" and r["placement"]["section"] == "Phalloideae"
    assert "GenBank nos." not in r["fields"] and "synonyms" not in r["fields"]
    assert r["fields"]["pileus"]["text"].startswith("(40±) 65 - 152")


@case
def colour_codes_become_confidence():
    r = page("amanita-albida")
    runs = r["fields"]["pileus"]["runs"]
    assert [x["conf"] for x in runs] == ["type", "low", "high"], runs
    m, _, _ = code(r)
    assert m["pileus_diameter"]["conf"] == "type", m["pileus_diameter"]
    assert m["host_family"]["conf"] == "type"


@case
def phalloides_end_to_end():
    m, t, c = code(page("amanita-phalloides"))
    expect = {
        "spore_amyloid": "amyloid", "clamps": "absent", "volva_form": ["limbate collar"],
        "pileus_striation": "nonstriate", "margin_appendiculate": False,
        "context_color_change": "unchanging", "lamellae_attachment": "free",
        "lamellae_spacing": "crowded", "bulb_form": "globose/subglobose",
        "annulus_type": "membranous skirt", "annulus_position": "superior",
        "koh_pileus": "none", "basidia_spore_number": "4-spored",
        "toxicity": "deadly (amatoxins)",
    }
    for k, v in expect.items():
        assert m[k]["value"] == v, (k, m[k]["value"])
    assert m["spore_length"]["value"] == {"min": 7.5, "max": 10.1, "ext_min": 6.8, "ext_max": 13.5}
    assert m["pileus_diameter"]["value"] == {"min": 65.0, "max": 152.0, "ext_min": 40.0, "ext_max": 300.0}
    assert m["stipe_width"]["value"]["max"] == 17.5
    assert "Fagaceae" in m["host_family"]["value"] and "Europe" in m["region"]["value"]
    assert t["completeness"] > 0.8 and not t["is_stub"]


# ------------------------------------------------------------------ synthetic traps
@case
def amyloid_substring_trap():
    m, _, c = code(synth({"basidiospores": "8 - 10 × 6 - 7 µm, hyaline, smooth, inamyloid, globose."}))
    assert m["spore_amyloid"]["value"] == "inamyloid"
    m, _, c = code(synth({"basidiospores": "8 - 10 × 6 - 7 µm, nonamyloid, globose."}))
    assert m["spore_amyloid"]["value"] == "inamyloid"


@case
def amyloid_conflict_is_flagged():
    m, _, c = code(synth({"basidiospores": "amyloid (rarely appearing inamyloid in old material)."}))
    assert m["spore_amyloid"]["flag"] == "review"
    assert any(x["character"] == "spore_amyloid" for x in c)


@case
def spore_shape_does_not_double_count():
    m, _, _ = code(synth({"basidiospores": "subglobose to broadly ellipsoid, rarely elongate."}))
    assert m["spore_shape"]["value"] == ["subglobose", "broadly ellipsoid", "elongate"], m["spore_shape"]


@case
def uncertain_number_is_flagged():
    m, _, _ = code(synth({"stipe": "60 - 120 × 24?? - 28 mm, white, smooth."}))
    assert "stipe_length" not in m or m["stipe_length"].get("flag") == "uncertain-number"


@case
def striation_long_by_ratio():
    m, _, _ = code(synth({"pileus": "50 - 90 mm wide, gray; <i>margin</i> striate (0.35 - 0.5R), nonappendiculate."}))
    assert m["pileus_striation"]["value"] == "long-striate/sulcate"
    assert m["margin_appendiculate"]["value"] is False


@case
def striation_sulcate_and_short():
    m, _, _ = code(synth({"pileus": "orange; <i>margin</i> sulcate-striate."}))
    assert m["pileus_striation"]["value"] == "long-striate/sulcate"
    m, _, _ = code(synth({"pileus": "red; <i>margin</i> striate (0.1 - 0.15R)."}))
    assert m["pileus_striation"]["value"] == "short-striate"
    m, _, c = code(synth({"pileus": "red; <i>margin</i> striate, appendiculate."}))
    assert m["pileus_striation"]["flag"] == "review" and m["margin_appendiculate"]["value"] is True


@case
def bare_bulb_is_flagged_not_guessed():
    m, _, c = code(synth({"stipe": "80 - 140 × 10 - 20 mm, white; <i>bulb</i> 30 × 25 mm, white, firm."}))
    assert "bulb_form" not in m
    assert any(x["character"] == "bulb_form" for x in c)


@case
def bulb_marginate_and_napiform():
    m, _, _ = code(synth({"stipe": "white; <i>bulb</i> napiform, deeply rooting."}))
    assert m["bulb_form"]["value"] == "napiform"
    m, _, _ = code(synth({"stipe": "white; <i>bulb</i> subglobose, marginate."}))
    assert m["bulb_form"]["value"] == "marginate"


@case
def annulus_prefers_stipe_clause_over_microstructure():
    rec = synth({"stipe": "white; <i>partial veil</i> superior, fragile, soon collapsing.",
                 "partial veil": "filamentous, undifferentiated hyphae 2 - 6 µm wide, membranous."})
    m, _, _ = code(rec)
    assert m["annulus_type"]["value"] == "fragile/floccose", m["annulus_type"]
    assert "stipe" in m["annulus_type"]["by"]


@case
def exannulate_codes_absent():
    m, _, _ = code(synth({"stipe": "60 - 100 × 8 - 12 mm, exannulate, white; <i>universal veil</i> saccate, membranous."}))
    assert m["annulus_type"]["value"] == "absent"
    assert m["volva_form"]["value"] == ["saccate membranous"]


@case
def generic_warts_are_flagged():
    m, _, c = code(synth({"pileus": "yellow; <i>universal veil</i> as small warts, white."}))
    assert "uv_remnants_pileus" not in m
    assert any(x["character"] == "uv_remnants_pileus" for x in c)


@case
def pyramidal_warts_code_cleanly():
    m, _, c = code(synth({"pileus": "white; <i>universal veil</i> as pyramidal warts, white, up to 3 mm high."}))
    assert m["uv_remnants_pileus"]["value"] == ["conical/pyramidal warts"]
    assert not c


@case
def l_tyrosine_hyphen_is_not_the_result():
    m, _, _ = code(synth({"macrochemicaltests": "Spot test for tyrosinase (L-tyrosine) - positive on stipe.  "
                                                "Spot test for laccase (syringaldazine) - negative."}))
    assert m["spot_tests_other"]["value"] == ["tyrosinase +", "laccase -"], m["spot_tests_other"]


@case
def koh_yellow():
    m, _, _ = code(synth({"macrochemicaltests": "KOH on pileus - yellow."}))
    assert m["koh_pileus"]["value"] == "yellow"


@case
def odor_not_recorded_codes_nothing():
    m, _, _ = code(synth({"odor/taste": "<i>Odor</i> not recorded.  <i>Taste</i> not recorded."}))
    assert "odor" not in m


@case
def odor_chlorine_and_raphanoid():
    m, _, _ = code(synth({"odor/taste": "<i>Odor</i> of chlorine; <i>Taste</i> raphanoid."}))
    assert m["odor"]["value"] == ["chlorine"], m["odor"]


@case
def limacelloid_genera_get_no_section():
    m, t, _ = code(synth({"pileus": "40 - 60 mm wide, viscid, brown."}, genus="Zhuliangomyces",
                         slug="zhuliangomyces-testii", section="Limacella"))
    assert "section" not in m and "subgenus" not in m and t["section"] is None
    assert m["pileus_surface"]["value"] == ["viscid"]


@case
def region_from_material_examined():
    m, _, _ = code(synth({"material examined": "U.S.A.: NEW JERSEY—Ocean Co. ... CHINA: YUNNAN ..."}))
    assert m["region"]["value"] == ["North America", "Asia"], m["region"]


@case
def silence_is_unknown_not_negative():
    m, t, _ = code(synth({"pileus": "50 - 80 mm wide."}))
    assert set(m) == {"pileus_diameter"}, m
    assert t["is_stub"]


def main():
    failed = 0
    for fn in CASES:
        try:
            fn()
            print(f"  ok    {fn.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"  FAIL  {fn.__name__}: {e}")
    print(f"{len(CASES) - failed}/{len(CASES)} passing")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
