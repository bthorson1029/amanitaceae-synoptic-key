#!/usr/bin/env python3
"""Tests for the independent voucher collection tooling (benchmark/, Phase 2 v0.4 item 3).

    python3 tests/test_vouchers.py

Covers the frozen feasibility tranche, blind packet ids, ingest of packet-keyed sheets
with DNA confirmations, and the validation report's separation of confirmed, provisional
and held-out results. Every trait value and result used here is SYNTHETIC, built inside
a temporary folder and never written to the repository.
"""
import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BENCH = os.path.join(ROOT, "benchmark")
VDIR = os.path.join(BENCH, "vouchers")
sys.path.insert(0, BENCH)
sys.path.insert(0, os.path.join(VDIR, "scripts"))
from stats import distribution, proportion, wilson  # noqa: E402
import make_packets  # noqa: E402

PY = sys.executable


def run(*args):
    return subprocess.run([PY, *args], capture_output=True, text=True, cwd=ROOT)


class Stats(unittest.TestCase):
    def test_wilson_reference_values(self):
        lo, hi = wilson(5, 10)
        self.assertAlmostEqual(lo, 0.2366, places=3)
        self.assertAlmostEqual(hi, 0.7634, places=3)
        lo, hi = wilson(0, 10)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, 0.2775, places=3)
        self.assertIsNone(wilson(0, 0))

    def test_empty_groups_stay_empty(self):
        self.assertIsNone(proportion([])["p"])
        self.assertIsNone(distribution([])["median"])
        self.assertEqual(distribution([3, None, 5])["n"], 2)


class FeasibilityTranche(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = json.load(open(os.path.join(VDIR, "feasibility_v1.json"), encoding="utf-8"))
        cls.split = json.load(open(os.path.join(BENCH, "split.json"), encoding="utf-8"))
        cls.cands = list(csv.DictReader(open(os.path.join(VDIR, "voucher_candidates.csv"), encoding="utf-8")))

    def test_regenerates_identically(self):
        r = run(os.path.join(VDIR, "scripts", "select_feasibility.py"), "--check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_fifty_distinct_collections_with_frozen_splits(self):
        cols = self.m["collections"]
        self.assertEqual(len(cols), 50)
        self.assertEqual(len({c["collection_group"] for c in cols}), 50)
        for c in cols:
            self.assertEqual(c["split"], self.split[c["collection_group"]])
            self.assertIn(c["primary_case_id"], c["case_ids"])

    def test_every_observation_of_a_collection_is_included(self):
        by_group = {}
        for r in self.cands:
            by_group.setdefault(r["collection_group"], set()).add(r["case_id"])
        for c in self.m["collections"]:
            self.assertEqual(set(c["case_ids"]), by_group[c["collection_group"]])

    def test_every_key_taxon_with_a_candidate_is_represented(self):
        have = {r["key_taxon_id"] for r in self.cands if r["record_class"] == "in_key"}
        prim = {r["case_id"]: r for r in self.cands}
        got = {prim[c["primary_case_id"]]["key_taxon_id"] for c in self.m["collections"] if c["stratum"] == "in_key"}
        self.assertEqual(have, got)

    def test_confirmation_sheet_has_no_decisions_yet(self):
        rows = [r for r in csv.DictReader(open(os.path.join(VDIR, "dna_confirmation_v1.csv"), encoding="utf-8"))
                if not r["case_id"].startswith("#")]
        self.assertEqual(len(rows), 50)
        for r in rows:
            for k in ("decision", "confirmed_reference", "confirmed_by", "confirmed_on"):
                self.assertEqual(r[k], "", f"{r['case_id']} {k} must stay blank until a person confirms it")

    def test_manifest_names_no_taxon(self):
        txt = open(os.path.join(VDIR, "feasibility_v1.json"), encoding="utf-8").read().lower()
        self.assertNotIn("amanita_", txt)
        self.assertNotIn("amanita ", txt)


class Packets(unittest.TestCase):
    def test_packet_ids_depend_on_the_secret_key(self):
        a = make_packets.packet_id(b"k" * 32, "G0001")
        self.assertEqual(a, make_packets.packet_id(b"k" * 32, "G0001"))
        self.assertNotEqual(a, make_packets.packet_id(b"j" * 32, "G0001"))
        self.assertNotIn("G0001", a)

    def test_each_scorer_gets_a_different_order(self):
        ids = [make_packets.packet_id(b"k" * 32, f"G{i:04d}") for i in range(30)]
        self.assertNotEqual(make_packets.scorer_order(b"k" * 32, "AB", ids),
                            make_packets.scorer_order(b"k" * 32, "CD", ids))

    def test_key_inside_repository_is_refused(self):
        with tempfile.NamedTemporaryFile("w", dir=ROOT, suffix=".key", delete=False) as f:
            f.write("x" * 64)
        try:
            r = run(os.path.join(VDIR, "scripts", "make_packets.py"), "--key-file", f.name, "--scorers", "AB")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("outside the repository", r.stdout + r.stderr)
        finally:
            os.unlink(f.name)


class IngestAndReport(unittest.TestCase):
    """Synthetic two-packet round trip: packet sheet -> cases -> (fake run) -> report."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.split_before = open(os.path.join(BENCH, "split.json"), encoding="utf-8").read()
        m = json.load(open(os.path.join(VDIR, "feasibility_v1.json"), encoding="utf-8"))
        cols = {c["stratum"]: c for c in m["collections"]}
        self.a, self.b = cols["in_key"], cols["lookalike_out_of_key"]
        self.pm = os.path.join(self.tmp, "packet_map.csv")
        with open(self.pm, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["packet_id", "collection_group", "primary_case_id"])
            w.writerow(["P-TEST-0001", self.a["collection_group"], self.a["primary_case_id"]])
            w.writerow(["P-TEST-0002", self.b["collection_group"], self.b["primary_case_id"]])
        tpl = list(csv.reader(open(os.path.join(BENCH, "reviewer_template.csv"), encoding="utf-8")))
        hdr = tpl[0]
        self.sheet = os.path.join(self.tmp, "AB.csv")
        with open(self.sheet, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(hdr)
            w.writerow(tpl[1])
            for pid, vol in (("P-TEST-0001", "saccate membranous"), ("P-TEST-0002", "?")):
                row = dict.fromkeys(hdr, "")
                row.update(case_id=pid, volva_form=vol, pileus_diameter="40-80", condition="mature",
                           reviewer="SYNTH", notes="synthetic test row")
                w.writerow([row[h] for h in hdr])
        self.conf = os.path.join(self.tmp, "conf.csv")
        src = list(csv.DictReader(open(os.path.join(VDIR, "dna_confirmation_v1.csv"), encoding="utf-8")))
        with open(self.conf, "w", newline="") as f:
            w = csv.DictWriter(f, list(src[0]))
            w.writeheader()
            for r in src:
                if r["case_id"] == self.a["primary_case_id"]:
                    r.update(decision="confirm", confirmed_finest_rank="species", confirmed_by="SYNTH")
                w.writerow(r)
        self.cases = os.path.join(self.tmp, "cases.json")

    def tearDown(self):
        with open(os.path.join(BENCH, "split.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), self.split_before, "ingest must never move a frozen split")

    def ingest(self, *extra):
        return run(os.path.join(BENCH, "ingest_reviews.py"), os.path.join(VDIR, "voucher_refs.csv"), self.sheet,
                   "--dataset", "synthetic_test", "--out", self.cases, "--packet-map", self.pm, *extra)

    def test_packet_ids_map_back_and_confirmation_is_recorded(self):
        r = self.ingest("--confirmations", self.conf)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        doc = json.load(open(self.cases))
        by = {c["case_id"]: c for c in doc["cases"]}
        self.assertEqual(set(by), {self.a["primary_case_id"], self.b["primary_case_id"]})
        ca, cb = by[self.a["primary_case_id"]], by[self.b["primary_case_id"]]
        self.assertTrue(ca["reference"]["confirmed"])
        self.assertFalse(cb["reference"]["confirmed"])
        self.assertEqual(ca["split"], self.a["split"])
        self.assertEqual(cb["observation_status"]["volva_form"], "not_observable")

    def test_unknown_packet_is_rejected(self):
        with open(self.pm, "w", newline="") as f:
            f.write("packet_id,collection_group,primary_case_id\n")
        r = self.ingest()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not in the packet map", r.stdout + r.stderr)

    def test_report_separates_confirmed_provisional_and_heldout(self):
        self.assertEqual(self.ingest("--confirmations", self.conf).returncode, 0)
        doc = json.load(open(self.cases))
        # A fake run result: the shape run_benchmark.py writes, with synthetic outcomes.
        def run_for(case):
            oos = not case["reference"]["in_key"]
            r = {"section_scored": not oos, "species_scored": not oos, "oos": oos, "n_candidates": 0 if oos else 2,
                 "failures": [] if oos else [["ranking logic", "synthetic"]]}
            if not oos:
                r.update(top1=False, top1_tie=True, top3=True, top3_tie=False,
                         retained=True, eliminated=False, zero_support=False)
            return r
        res = {"dataset_version": "synthetic_test", "build_sha256_12": "x", "git_commit": None, "run_date": "test",
               "cases": [{"case_id": c["case_id"], "condition": c["condition"], "efficiency": 3,
                          "runs": {i: run_for(c) for i in ("field", "full", "field_base_masked",
                                                           "field_annulus_masked")}} for c in doc["cases"]]}
        rp = os.path.join(self.tmp, "res.json")
        json.dump(res, open(rp, "w"))
        out = os.path.join(self.tmp, "V.md")
        r = run(os.path.join(BENCH, "report_vouchers.py"), rp, "--cases", self.cases, "--out", out,
                "--include-heldout")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rep = json.load(open(os.path.join(self.tmp, "V.json")))
        sp_a, sp_b = self.a["split"], self.b["split"]
        self.assertEqual(rep["tables"][f"confirmed/{sp_a}"]["field"]["n_cases"], 1)
        self.assertEqual(rep["tables"][f"confirmed/{sp_a}"]["field"]["top1_tied"]["k"], 1)
        self.assertEqual(rep["tables"][f"confirmed/{sp_a}"]["field"]["top1"]["k"], 0)
        self.assertEqual(rep["tables"][f"provisional/{sp_b}"]["field"]["oos_no_candidate"]["k"], 1)
        self.assertEqual(rep["failures_unreviewed"], 4)
        md = open(out).read()
        self.assertIn("**sparse**", md)
        # without the flag, held-out cases are withheld entirely
        r = run(os.path.join(BENCH, "report_vouchers.py"), rp, "--cases", self.cases, "--out", out)
        rep = json.load(open(os.path.join(self.tmp, "V.json")))
        n_held = sum(1 for c in doc["cases"] if c["split"] == "heldout")
        self.assertEqual(rep["heldout_withheld"], n_held)
        self.assertFalse(any(k.split("/")[1] == "heldout" for k in rep["tables"]))
        # a reviewed failure is counted as reviewed
        run(os.path.join(BENCH, "report_vouchers.py"), rp, "--cases", self.cases, "--out", out, "--include-heldout")
        fr = os.path.join(self.tmp, "V_failure_reviews.csv")
        rows = list(csv.DictReader(open(fr)))
        for row in rows:
            row.update(review_class="ranking issue", review_note="synthetic", reviewer="SYNTH")
        with open(fr, "w", newline="") as f:
            self.assertEqual(len(rows), 4)
            w = csv.DictWriter(f, list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        r = run(os.path.join(BENCH, "report_vouchers.py"), rp, "--cases", self.cases, "--out", out,
                "--include-heldout", "--failure-reviews", fr)
        self.assertEqual(json.load(open(os.path.join(self.tmp, "V.json")))["failures_unreviewed"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
