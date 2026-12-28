import itertools
import random
import sqlite3
import tempfile
import unittest
from pathlib import Path

from examples.registration import report as app


class RegistrationTest(unittest.TestCase):
    def setUp(self):
        self.directory, self.feed = app.fixture()

    def run_case(self, choices=(), feed=None):
        return app.reconcile(self.directory, self.feed if feed is None else feed, choices)

    def test_every_subset_against_independent_set_oracle(self):
        for mask in itertools.product((0, 1), repeat=5):
            selected = [f"V{i}" for i, value in enumerate(mask, 1) if value]
            with self.subTest(selected=selected):
                report = self.run_case(selected)
                a = {"P01", "P02", "P04", "P05"}
                b = {"P01", "P03", "P05", "P06"}
                if mask[0]:
                    a.add("P06")
                if mask[1]:
                    b.add("P07")
                if mask[2]:
                    a.add("P08")
                if mask[3]:
                    b.add("P02")
                if mask[4]:
                    b.update(("P08", "P09"))
                held = 6 - sum(mask) - mask[4]
                self.assertEqual(report["counts"], dict(
                    rows=16, accepted=15-held, replay=1, held=held, a=len(a),
                    b=len(b), both=len(a & b), total=len(a | b)))
                self.assertEqual([r["pid"] for r in report["people"]], sorted(a | b))
                for channel, ids in (("in_a", a), ("in_b", b)):
                    self.assertEqual({p["pid"] for p in report["people"] if p[channel]}, ids)
                self.assertEqual({r["evidence"] for r in report["audit"] if r["evidence"]},
                                 set(selected))
                self.assertEqual([x["line"] for x in report["audit"]], list(range(1, 17)))

    def test_provenance_survives_two_channels_and_two_refs(self):
        rows = self.run_case()["audit"]
        self.assertEqual([r["ref"] for r in rows if r["pid"] == "P01" and r["verdict"] == "ok"],
                         ["E01", "E02", "E13"])
        self.assertEqual(rows[2]["verdict"], "replay")
        self.assertEqual(rows[2]["raw_ref"], "E02")

    def test_distinct_people_same_alias_and_unit(self):
        people = self.run_case()["people"]
        self.assertEqual([r["pid"] for r in people if r["alias"] == "Mint"], ["P03", "P04"])

    def test_review_never_infers_identity(self):
        rows = self.run_case()["audit"]
        self.assertEqual([r["verdict"] for r in rows[9:13]],
                         ["mismatch", "no_id", "unknown", "incomplete"])
        self.assertEqual([r["verdict"] for r in rows[-2:]], ["collision", "collision"])

    def test_confirmation_can_change_channel_totals_without_changing_people(self):
        c = self.run_case(["V1"])["counts"]
        self.assertEqual((c["a"], c["b"], c["both"], c["total"]), (5, 4, 3, 6))

    def test_approvals_are_idempotent_and_reversible(self):
        old = self.run_case()
        a = self.run_case(["V2", "V2"])
        self.assertEqual(a, self.run_case(["V2"]))
        self.assertEqual(self.run_case(), old)
        self.assertEqual(a["audit"][10]["raw_pid"], "")
        self.assertEqual(a["audit"][10]["pid"], "P07")
        self.assertEqual(a["audit"][11], old["audit"][11])

    def test_reissue_is_atomic_and_checks_original(self):
        with self.assertRaisesRegex(ValueError, "Record changed"):
            self.run_case(["V5"], self.feed[:-1])
        bad = self.feed[:]
        bad[14] = (*bad[14][:3], "P08", "Petal", "FN")
        with self.assertRaisesRegex(ValueError, "Record changed"):
            self.run_case(["V5"], bad)
        self.assertEqual(self.run_case()["counts"]["held"], 6)

    def test_unknown_action_rejected(self):
        with self.assertRaises(ValueError):
            self.run_case(["V6"])

    def test_replay_of_disputed_ref_and_unknown_channel(self):
        base = (1, "X", "A", "P01", "Cedar", "LA")
        feed = [base, (2, *base[1:]), (3, "X", "B", "P02", "Sable", "RE"),
                (4, "Y", "C", "P02", "Sable", "RE"), (5, "", "B", "P02", "Sable", "RE")]
        result = self.run_case(feed=feed)
        self.assertEqual([r["verdict"] for r in result["audit"]],
                         ["collision", "replay", "collision", "channel", "no_ref"])
        self.assertEqual(result["counts"]["total"], 0)

    def test_one_good_source_survives_a_disputed_second_source(self):
        p = {r["pid"]: r for r in self.run_case()["people"]}["P06"]
        self.assertEqual((p["in_a"], p["in_b"]), (0, 1))

    def test_empty_input(self):
        self.assertEqual(set(app.reconcile([], [])["counts"].values()), {0})

    def test_duplicate_keys_fail_closed(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.run_case(feed=self.feed * 2)
        with self.assertRaises(sqlite3.IntegrityError):
            app.reconcile(self.directory * 2, self.feed)

    def test_results_do_not_depend_on_import_order(self):
        rng = random.Random(701)
        expected = self.run_case(["V1", "V2", "V5"])
        for _ in range(10):
            rng.shuffle(self.feed)
            self.assertEqual(expected, self.run_case(["V1", "V2", "V5"]))

    def test_input_checks_preserve_opaque_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test.csv"
            for raw in ("wrong\n", "line,ref,via,pid,alias,unit\nX,R,A,a,b,c\n",
                        "line,ref,via,pid,alias,unit\n1,R,A,a,b\n"):
                p.write_text(raw, encoding="utf-8")
                with self.assertRaises(ValueError):
                    app.read_csv(p, app.FIELDS)
            p.write_text("line,ref,via,pid,alias,unit\n1, E,A,p01,Cedar,LA\n", encoding="utf-8-sig")
            sample = app.read_csv(p, app.FIELDS)
            self.assertEqual(sample[0][1], "E")
            self.assertEqual(self.run_case(feed=sample)["audit"][0]["verdict"], "unknown")

    def test_checked_in_view_matches_all_sql_snapshots(self):
        self.assertEqual(app.render(), (app.HERE / "view.html").read_text(encoding="utf-8"))
