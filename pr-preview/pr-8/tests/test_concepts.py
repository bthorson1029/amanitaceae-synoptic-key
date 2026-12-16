#!/usr/bin/env python3
"""Tests for the taxon-concept registry (data/taxon_concepts.json, pipeline/concepts.py).

    python3 tests/test_concepts.py

The action plan's three scenarios each have a case: a name change, a split and an
unresolved collection. The revisions are applied to an in-memory copy of the real
registry; names used for hypothetical revisions start with "TEST" or are marked as
test-only so they can never be mistaken for real taxonomy.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import concepts as C  # noqa: E402

REG = C.load()
TAXA, SECTIONS = C.context_ids()
SRC = "dikarya:amanita-sp-t31"          # any known source id will do for test revisions
CASES = []


def case(fn):
    CASES.append(fn)
    return fn


def valid(reg):
    errs = C.validate(reg, TAXA, SECTIONS)
    assert not errs, errs


# --------------------------------------------------------------------------- integrity
@case
def registry_is_valid():
    valid(REG)


@case
def there_is_no_equivalence_predicate():
    reg = json.loads(json.dumps(REG))
    reg["relationships"].append({"id": "TR-9999", "subject": "TC-0004", "predicate": "same_as",
                                 "object": "TC-0005", "assertion": "published", "source": SRC,
                                 "revised": "2026-12-16"})
    errs = C.validate(reg, TAXA, SECTIONS)
    assert any("no equivalence predicate" in e for e in errs), errs


@case
def every_relationship_needs_a_source_and_a_date():
    reg = json.loads(json.dumps(REG))
    reg["relationships"].append({"id": "TR-9998", "subject": "TC-0004", "predicate": "compared_with",
                                 "object": "TC-0005", "assertion": "published"})
    errs = C.validate(reg, TAXA, SECTIONS)
    assert any("needs a known source" in e for e in errs), errs
    assert any("needs a revision date" in e for e in errs), errs


@case
def retired_ids_are_never_reused():
    reg = json.loads(json.dumps(REG))
    reg["id_policy"]["retired"] = ["TC-0004"]
    assert any("retired" in e for e in C.validate(reg, TAXA, SECTIONS))


# --------------------------------------------------------------------------- names vs concepts
@case
def a_name_is_not_a_concept():
    # One string, three circumscriptions: the source page's, the 2026 s.s., iNaturalist's.
    assert C.concepts_for_name(REG, "Amanita jacksonii") == ["TC-0002", "TC-0003", "TC-0012"]
    assert len({C.display_name(REG, c) for c in ("TC-0002", "TC-0003", "TC-0012")}) == 3


@case
def similar_names_are_not_matched():
    assert C.concepts_for_name(REG, "Amanita sp-T31") == ["TC-0004"]
    assert C.concepts_for_name(REG, "Amanita sp-T3") == []
    assert C.concepts_for_name(REG, "Amanita sp-T310") == []
    assert C.concepts_for_name(REG, "Amanita  sp-T31 ") == ["TC-0004"]   # whitespace only


@case
def t31_and_s10_are_never_linked_directly():
    # Same park, similar caps, overlapping spores — and still no relationship between
    # them, because no source states one. They meet only as provisional complex members.
    direct = [r for r in REG["relationships"]
              if {r["subject"], r["object"]} == {"TC-0004", "TC-0005"}]
    assert direct == [], direct


@case
def unverified_relationships_are_never_used():
    assert C.complex_of(REG, "TC-0006") is None            # sp-F11: comparison only
    assert "TC-0006" not in C.members(REG, "TC-0001")
    assert "TC-0006" in C.members(REG, "TC-0001", usable_only=False)


# --------------------------------------------------------------------------- scenario 1: name change
@case
def name_change_keeps_concept_and_vouchers():
    before = {v["id"]: C.resolve_voucher(REG, v["id"]) for v in REG["vouchers"]}
    reg = C.rename(REG, "TC-0004", "Amanita testiana", "TEST ONLY — hypothetical", "formal",
                   SRC, "2027-06-01")
    valid(reg)
    assert C.display_name(reg, "TC-0004") == "Amanita testiana"
    for vid in ("RET 453-1", "RET 637-9", "RET 285-1"):
        r = C.resolve_voucher(reg, vid)
        assert r["concept"] == before[vid]["concept"] == "TC-0004", r
        assert r["name"] == "Amanita testiana"
    # the old code still finds the concept, and the history says what happened
    assert C.concepts_for_name(reg, "Amanita sp-T31") == ["TC-0004"]
    roles = dict((n["string"], rl) for n, rl in C.names_of(reg, "TC-0004"))
    assert roles == {"Amanita sp-T31": "former", "Amanita sp. 'T31'": "former",
                     "Amanita testiana": "accepted"}, roles
    assert any(r["predicate"] == "renamed_to" for r in reg["relationships"])
    assert reg["events"][-1]["kind"] == "name change"
    # the original registry is untouched
    assert C.display_name(REG, "TC-0004") == "Amanita sp-T31"


# --------------------------------------------------------------------------- scenario 2: split
@case
def split_stops_old_vouchers_at_the_complex():
    reg, (a, b) = C.split(REG, "TC-0004", [
        {"label": "TEST sp-T31 part A", "name": "Amanita TEST-T31A", "name_type": "temporary_code"},
        {"label": "TEST sp-T31 part B", "name": "Amanita TEST-T31B", "name_type": "temporary_code"},
    ], SRC, "2027-06-01")
    valid(reg)
    r = C.resolve_voucher(reg, "RET 453-1")
    assert r["level"] == "complex" and r["concept"] == "TC-0001", r
    assert "not been re-examined" in r["reason"] and set(r["candidates"]) == {a, b}, r
    # the old concept and its name survive, marked superseded
    old = next(c for c in reg["concepts"] if c["id"] == "TC-0004")
    assert old["status"] == "superseded"
    assert C.concepts_for_name(reg, "Amanita sp-T31") == ["TC-0004"]
    assert "TC-0004" not in C.members(reg, "TC-0001")
    # a re-determination narrows it again, and the history keeps both
    reg = C.determine(reg, "RET 637-9", a, "TEST reviewer", "2027-07-01", "nrITS", SRC)
    r = C.resolve_voucher(reg, "RET 637-9")
    assert r["level"] == "concept" and r["concept"] == a, r
    v = next(x for x in reg["vouchers"] if x["id"] == "RET 637-9")
    assert [d["concept"] for d in v["determinations"]] == ["TC-0004", a]
    # the new parts inherit the complex
    assert a in C.members(reg, "TC-0001") and b in C.members(reg, "TC-0001")


@case
def merge_is_followed():
    # Real case: the 2026 study unites lineages jack5 and jack6.
    reg = C.add_collection(REG, "TEST-jack5-1", "TC-0009", "TEST", "2014-01-01", "nrITS",
                           "doi:10.1016/j.ympev.2026.108575")
    r = C.resolve_voucher(reg, "TEST-jack5-1")
    assert r["concept"] == "TC-0008" and r["trail"] == ["TC-0009", "TC-0008"], r


# --------------------------------------------------------------------------- scenario 3: unresolved collection
@case
def unresolved_collection_stays_at_the_complex():
    # A bicoloured Caesar from Hawn St. Pk., field notes only: sp-T31 and (former)
    # sp-S10, now A. jacksonii on iNaturalist, are both recorded from that park.
    reg = C.add_collection(REG, "TEST-HAWN-1", "TC-0001", "TEST", "2026-08-01",
                           "field characters only", SRC, "Missouri, Hawn St. Pk.")
    valid(reg)
    r = C.resolve_voucher(reg, "TEST-HAWN-1")
    assert r["level"] == "complex", r
    assert r["reason"].startswith("Narrower identification unavailable"), r
    assert r["to_go_further"], r
    assert "TC-0004" in r["candidates"] and "TC-0005" not in r["candidates"], r


@case
def s10_merge_into_jacksonii_is_recorded():
    # Real case (iNaturalist): sp-S10 is now a synonym of A. jacksonii (taxon 204589).
    for vid in ("RET 477-1", "RET 797-7", "RET 343-6"):
        r = C.resolve_voucher(REG, vid)
        assert r["concept"] == "TC-0012" and r["trail"] == ["TC-0005", "TC-0012"], r
    # both spellings of the old code still find the old concept, and nothing else
    assert C.concepts_for_name(REG, "Amanita sp-S10") == ["TC-0005"]
    assert C.concepts_for_name(REG, "Amanita sp. 'S10'") == ["TC-0005", "TC-0012"]
    # iNaturalist's A. jacksonii is not silently equated with the key's row
    assert C.concept_for_taxon(REG, "amanita_jacksonii") == "TC-0002"
    assert not [r for r in REG["relationships"]
                if {r["subject"], r["object"]} == {"TC-0002", "TC-0012"}]


# --------------------------------------------------------------------------- the key
@case
def key_reports_the_complex_not_a_member():
    groups, plain = C.key_result(REG, ["amanita_jacksonii", "amanita_caesarea"])
    assert plain == ["amanita_caesarea"], plain
    assert len(groups) == 1 and groups[0]["complex"] == "TC-0001", groups
    g = groups[0]
    assert g["candidates"] == ["amanita_jacksonii"]
    assert "TC-0004" in g["uncoded"] and "TC-0005" not in g["uncoded"], g   # S10 merged away
    assert "TC-0006" not in g["members"]                   # unverified, not used


@case
def every_key_taxon_link_points_at_a_real_row():
    for c in REG["concepts"]:
        if c.get("key_taxon"):
            assert c["key_taxon"] in TAXA, c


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
