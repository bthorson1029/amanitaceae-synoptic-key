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
        "spore_amyloid": "amyloid", "clamps": "absent", "volva_form": ["saccate membranous", "limbate collar"],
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


# ------------------------------------------------------------------ 2026-12-16 field audit
# Each case below is a mis-coding the audit of the 30-taxon crawl found, in the source's own words.

@case
def nonsulcate_is_not_sulcate():
    # was coded long-striate/sulcate for A. cokeri, onusta, thiersii, vittadinii
    m, _, c = code(synth({"pileus": "white; <i>margin</i> nonsulcate, appendiculate;"}))
    assert m["pileus_striation"]["value"] == "nonstriate" and m["pileus_striation"]["flag"] == "review"
    m, _, _ = code(synth({"pileus": "white; <i>margin</i> non-sulcate, appendiculate, projecting;"}))
    assert m["pileus_striation"]["value"] == "nonstriate"


@case
def striation_ratio_with_r_on_both_ends():
    # A. jacksonii "striate (0.4R - 0.45R)" was coded short-striate with a review flag
    m, _, c = code(synth({"pileus": "red; <i>margin</i> striate (0.4R - 0.45R), nonappendiculate;"}))
    assert m["pileus_striation"]["value"] == "long-striate/sulcate" and "flag" not in m["pileus_striation"]
    m, _, _ = code(synth({"pileus": "tan; <i>margin</i> short striate (0.1–0.15R), nonappendiculate;"}))
    assert m["pileus_striation"]["value"] == "short-striate" and "flag" not in m["pileus_striation"]
    # parenthetical extremes do not decide: usual range 0.1R - 0.2R, rare extreme 0.4R
    m, _, _ = code(synth({"pileus": "white; <i>margin</i> usually short striate ((0+R-) 0.1R - 0.2R (-0.4R));"}))
    assert m["pileus_striation"]["value"] == "short-striate"


@case
def saccate_volva_with_a_limb_is_saccate():
    # A. caesarea, jacksonii, crocea, sagittaria, pseudovolvata were coded limbate collar
    for t in ("as saccate volva, membranous, thick, with short limbus internus near base of stipe.",
              "as saccate volva, often with two lobes, white, soft, cottony on exterior, top of limb reaching 43 mm.",
              "as subglobose to ovoid sac, sometimes with extended limb on one side."):
        m, _, _ = code(synth({"stipe": "white; <i>universal veil</i> " + t}))
        assert m["volva_form"]["value"] == ["saccate membranous"], (t, m["volva_form"])
    m, _, _ = code(synth({"stipe": "white; <i>universal veil</i> as limbate volva, white, friable, fugacious."}))
    assert m["volva_form"]["value"] == ["limbate collar", "friable-floccose patches/warts"], m["volva_form"]


@case
def membranous_limbate_volva_is_also_a_sac():
    # A. phalloides: "as limbate volva, ... membranous, persistent, ... top of limb up 26 - 65 mm
    # from base of bulb" was coded limbate collar only, so answering "loose sac" excluded it.
    m, _, c = code(synth({"stipe": "white; <i>universal veil</i> as limbate volva, white on exterior, "
                                   "membranous, persistent, with top of limb up 26 - 65 mm from base of bulb."}))
    assert m["volva_form"]["value"] == ["saccate membranous", "limbate collar"], m["volva_form"]
    assert m["volva_form"]["flag"] == "vocab-review"
    assert any(x["character"] == "volva_form" for x in c)


@case
def limbus_internus_is_not_a_limb():
    # A. rubescens "gray pulverulence above bulb (remains of limbus internus) ... grayish patches"
    m, _, _ = code(synth({"stipe": "white; <i>universal veil</i> occasionally with gray pulverulence above "
                                   "bulb (remains of limbus internus), often left in soil as grayish patches."}))
    assert m["volva_form"]["value"] == ["friable-floccose patches/warts", "powdery-mealy"], m["volva_form"]


@case
def bulb_first_shape_wins():
    # A. muscaria was napiform, A. pantherina fusiform-rooting, A. onusta napiform
    for t, want in (("globose to subglobose to ovoid to subnapiform with broad rounded bottom", "globose/subglobose"),
                    ("up to 21 mm long, ovoid to subfusiform", "globose/subglobose"),
                    ("subfusiform to ventricose-fusiform to nearly napiform, with root-like extension", "fusiform-rooting"),
                    ("subglobose to ovoid, often submarginate to marginate", "marginate"),
                    ("more or less subnapiform with rounded bottom, not abrupt", "napiform")):
        m, _, _ = code(synth({"stipe": "white; <i>bulb</i> " + t + ";"}))
        assert m["bulb_form"]["value"] == want, (t, m["bulb_form"])


@case
def bulb_lacking_is_none():
    m, _, c = code(synth({"stipe": "white; <i>bulb</i> lacking; <i>universal veil</i> as saccate volva."}))
    assert m["bulb_form"]["value"] == "none" and not any(x["character"] == "bulb_form" for x in c)


@case
def skirt_that_collapses_is_still_a_skirt():
    # A. caesarea, flavoconia, rubescens, porphyria were coded fragile/floccose
    m, _, _ = code(synth({"stipe": "white; <i>partial veil</i> superior, membranous, persistent, skirt-like, collapsing with age;"}))
    assert m["annulus_type"]["value"] == "membranous skirt"
    m, _, _ = code(synth({"stipe": "white; <i>partial veil</i> supra- to submedian, membranous, double-edged, pendent;"}))
    assert m["annulus_type"]["value"] == "membranous skirt"
    m, _, _ = code(synth({"stipe": "white; <i>partial veil</i> submembranous to subfelted, eventually falling away in chunks;"}))
    assert m["annulus_type"]["value"] == "fragile/floccose"


@case
def exannulate_in_stipe_context():
    # A. sagittaria states "exannulate" inside the stipe's context sub-heading
    m, _, _ = code(synth({"stipe": "white; <i>context</i> white, hollow; exannulate, but in early development with fugacious zone;"}))
    assert m["annulus_type"]["value"] == "absent"


@case
def oxidizing_red_and_slow_browning():
    m, _, _ = code(synth({"pileus": "white; <i>context</i> white, bruising pale pinkish orange, oxidizing on exposure to reddish;"}))
    assert m["context_color_change"]["value"] == "reddening"
    m, _, _ = code(synth({"stipe": "white; <i>context</i> solid, white, becoming rusty brown very slowly on cut surfaces;"}))
    assert m["context_color_change"]["value"] == "other"


@case
def every_cell_records_where_it_was_read():
    m, _, _ = code(synth({"stipe": "60 - 100 × 8 - 12 mm, white; <i>universal veil</i> as saccate volva."}))
    assert m["volva_form"]["loc"] == "stipe › universal veil", m["volva_form"]
    assert m["stipe_length"]["loc"] == "stipe", m["stipe_length"]


# ------------------------------------------------------------------ reviewer decisions survive a rebuild
import review  # noqa: E402

VOCAB = {c["id"]: c for c in CHARS}


def _rebuild(rec, reviews):
    m, t, c = extract.code_all([rec], CHARS)
    review.validate(reviews, VOCAB, {x["id"] for x in t})
    return review.apply(m, reviews)


@case
def corrections_survive_a_clean_rebuild():
    rec = synth({"stipe": "white; <i>universal veil</i> as limbate volva, white."})
    tid = extract.taxon_id(rec["slug"])
    reviews = {"reviews": [
        {"taxon": tid, "character": "volva_form", "decision": "correct", "value": ["saccate membranous"],
         "basis": {"value": ["limbate collar"]}, "reviewer": "test", "date": "2026-12-16", "note": "n"}]}
    first, st1 = _rebuild(rec, reviews)
    second, st2 = _rebuild(rec, reviews)            # a second, from-scratch extraction
    assert first == second
    cell = first[tid]["volva_form"]
    assert cell["value"] == ["saccate membranous"] and cell["machine"]["value"] == ["limbate collar"]
    assert cell["review"]["status"] == "corrected" and not st1[(tid, "volva_form")].get("stale_basis")


@case
def accepted_cell_goes_back_to_review_when_the_machine_changes():
    rec = synth({"stipe": "white; <i>universal veil</i> as limbate volva, white."})
    tid = extract.taxon_id(rec["slug"])
    rv = {"reviews": [{"taxon": tid, "character": "volva_form", "decision": "accept",
                       "basis": {"value": ["saccate membranous"]}, "reviewer": "t", "date": "2026-12-16"}]}
    out, st = _rebuild(rec, rv)
    assert st[(tid, "volva_form")]["status"] == "needs-re-review"


@case
def rejected_cell_becomes_unknown():
    rec = synth({"stipe": "white; <i>universal veil</i> as limbate volva, white."})
    tid = extract.taxon_id(rec["slug"])
    rv = {"reviews": [{"taxon": tid, "character": "volva_form", "decision": "reject",
                       "basis": {"value": ["limbate collar"]}, "reviewer": "t", "date": "2026-12-16",
                       "note": "not supported by the source"}]}
    out, st = _rebuild(rec, rv)
    assert "volva_form" not in out[tid] and st[(tid, "volva_form")]["status"] == "rejected"


@case
def invalid_review_fails_loudly():
    rec = synth({"stipe": "white; <i>universal veil</i> as limbate volva, white."})
    tid = extract.taxon_id(rec["slug"])
    for bad in ({"taxon": tid, "character": "volva_form", "decision": "correct", "value": ["big sac"],
                 "reviewer": "t", "date": "d"},
                {"taxon": "nope", "character": "volva_form", "decision": "accept", "reviewer": "t", "date": "d"},
                {"taxon": tid, "character": "volva_form", "decision": "maybe", "reviewer": "t", "date": "d"}):
        try:
            _rebuild(rec, {"reviews": [bad]})
        except SystemExit:
            continue
        raise AssertionError(f"accepted an invalid review: {bad}")


def _rebuild_with_source(rec, reviews):
    m, t, c = extract.code_all([rec], CHARS)
    review.validate(reviews, VOCAB, {x["id"] for x in t})
    passages = {extract.taxon_id(rec["slug"]): extract.passages(rec)}
    return m, passages, review.apply(m, reviews, passages)


@case
def a_changed_source_passage_reopens_the_decision():
    rec = synth({"stipe": "white; <i>universal veil</i> as saccate volva, membranous, white."})
    tid = extract.taxon_id(rec["slug"])
    m, passages, _ = _rebuild_with_source(rec, {"reviews": []})
    sha = review.source_sha(passages[tid], "volva_form", m[tid]["volva_form"])
    rv = {"reviews": [{"taxon": tid, "character": "volva_form", "decision": "accept",
                       "basis": {"value": ["saccate membranous"], "source_sha": sha},
                       "reviewer": "t", "date": "2026-12-16"}]}
    _, _, (out, st) = _rebuild_with_source(rec, rv)
    assert st[(tid, "volva_form")]["status"] == "accepted"
    # same coded value, but the source wording under the decision has changed
    edited = synth({"stipe": "white; <i>universal veil</i> as saccate volva, membranous, white to gray."})
    _, _, (out, st) = _rebuild_with_source(edited, rv)
    rec2 = st[(tid, "volva_form")]
    assert rec2["status"] == "needs-re-review" and rec2["stale"] == ["source passage changed"], rec2


@case
def deferral_is_recorded_with_a_reason_and_changes_nothing():
    rec = synth({"stipe": "white; <i>universal veil</i> as saccate volva, membranous, white."})
    tid = extract.taxon_id(rec["slug"])
    d = {"taxon": tid, "character": "volva_form", "decision": "defer", "reviewer": "t", "date": "2026-12-16",
         "basis": {"value": ["saccate membranous"]}}
    try:
        _rebuild_with_source(rec, {"reviews": [d]})
        raise AssertionError("a deferral without a reason was accepted")
    except SystemExit:
        pass
    m, _, (out, st) = _rebuild_with_source(rec, {"reviews": [dict(d, note="waiting on vocabulary")]})
    assert out[tid]["volva_form"]["value"] == m[tid]["volva_form"]["value"]
    assert st[(tid, "volva_form")]["status"] == "deferred"


@case
def a_correction_that_can_exclude_needs_a_second_reviewer():
    rec = synth({"stipe": "white; <i>universal veil</i> as limbate volva, white."})
    tid = extract.taxon_id(rec["slug"])
    base = {"taxon": tid, "character": "volva_form", "decision": "correct", "basis": {"value": ["limbate collar"]},
            "reviewer": "t", "date": "2026-12-16", "note": "n"}
    _, _, (_, st) = _rebuild_with_source(rec, {"reviews": [dict(base, value=["limbate collar", "saccate membranous"])]})
    assert "second_review" not in st[(tid, "volva_form")]          # only widens: cannot exclude
    _, _, (_, st) = _rebuild_with_source(rec, {"reviews": [dict(base, value=["saccate membranous"])]})
    assert st[(tid, "volva_form")]["second_review"] == "needed"
    sr = {"reviewer": "u", "date": "2026-12-17", "note": "agree"}
    _, _, (_, st) = _rebuild_with_source(rec, {"reviews": [dict(base, value=["saccate membranous"], second_review=sr)]})
    assert st[(tid, "volva_form")]["second_review"] == sr
    try:
        _rebuild_with_source(rec, {"reviews": [dict(base, value=["saccate membranous"],
                                                    second_review=dict(sr, reviewer="t"))]})
        raise AssertionError("the first reviewer was accepted as their own second reviewer")
    except SystemExit:
        pass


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
