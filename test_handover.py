"""A synthetic ledger and isolated Atuan proposals. No personal configuration."""
import random
import tempfile
import unittest
from pathlib import Path

from examples.handover import report as h


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        self.rows = h.fixture()
        self.view = h.snapshot(self.rows, "15:00")
        self.entry = {t["ticket"]: t for t in self.view["tickets"]}

    def test_fifteen(self):
        self.assertEqual(self.view["counts"],
                         dict(check=2, overdue=3, active=1, late=1, on_time=2))
        self.assertEqual((self.view["received"], self.view["repeats"]), (18, 1))
        self.assertEqual(len(self.entry), 9)
        self.assertNotIn("W110", self.entry)
        self.assertEqual(sum(len(t["rows"]) for t in self.entry.values()), 18)

    def test_late_report_does_not_rewrite_history(self):
        w = self.entry["W102"]
        self.assertEqual(w["bucket"], "overdue")
        self.assertEqual([r["event"] for r in w["rows"]], ["E03"])
        later = h.snapshot(self.rows, "15:18")
        w = next(t for t in later["tickets"] if t["ticket"] == "W102")
        self.assertEqual((w["bucket"], w["changed"]), ("on_time", "14:55"))
        self.assertNotIn("W102", h.proposals(later))
        self.assertEqual(h.snapshot(self.rows, "15:00"), self.view)

    def test_inclusive_deadline_and_reopen(self):
        self.assertEqual(self.entry["W109"]["bucket"], "on_time")
        self.assertEqual(self.entry["W103"]["state"], "REOPEN")
        self.assertEqual(self.entry["W103"]["bucket"], "overdue")
        self.assertEqual(self.entry["W107"]["bucket"], "late")
        self.assertEqual(self.entry["W107"]["rows"][-1]["state"], "OPEN")

    def test_replay_is_traceable_not_a_second_ticket(self):
        self.assertEqual(self.entry["W101"]["repeats"], 1)
        again = h.snapshot(self.rows * 2, "15:00")
        self.assertEqual(again["counts"], self.view["counts"])
        self.assertEqual(again["repeats"], 19)
        self.assertEqual(len(again["tickets"]), 9)

    def test_conflict_not_an_arbitrary_winner(self):
        self.assertEqual(self.entry["W104"]["issue"], "missing")
        self.assertEqual(self.entry["W105"]["issue"], "conflict")
        self.assertIsNone(self.entry["W105"]["state"])
        earlier = h.snapshot(self.rows, "14:49")
        t = next(r for r in earlier["tickets"] if r["ticket"] == "W105")
        self.assertEqual(t["bucket"], "on_time")

    def test_parallel_last_events_and_inconsistent_due(self):
        r = self.rows[0]
        for change, expected in (({"state": "CLOSED"}, "tie"),
                                 ({"due": "13:20"}, "mismatch")):
            new = dict(r, event="E100", **change)
            t = h.snapshot([r, new], "15:00")["tickets"][0]
            self.assertEqual((t["bucket"], t["issue"]), ("check", expected))

    def test_input_order_and_empty_shift(self):
        random.Random(101).shuffle(self.rows)
        self.assertEqual(h.snapshot(self.rows, "15:00"), self.view)
        empty = h.snapshot(self.rows, "00:00")
        self.assertEqual(sum(empty["counts"].values()), 0)
        self.assertEqual(h.proposals(empty), {})

    def test_validation(self):
        for changes in (dict(received="11:00"), dict(happened="12:61"),
                        dict(ticket=""), dict(state="OK"), dict(source="<script>"),
                        dict(due="3:15"), dict(event=None)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                h.snapshot([dict(self.rows[0], **changes)], "15:00")
        with self.assertRaises(ValueError):
            h.snapshot(self.rows, "24:00")

    def test_reproducible_offline_page(self):
        content = h.render(self.rows)
        self.assertNotIn("__SNAPSHOTS__", content)
        self.assertNotIn("https://", content)
        self.assertNotIn("fetch(", content)
        self.assertEqual(content, h.render(self.rows[::-1]))

    def test_selected_only_and_repeat(self):
        selected = h.simulate(self.view, ["W102", "W104", "W102"])
        self.assertEqual([t[:4] for t in selected], ["W102", "W104"])
        self.assertEqual(h.simulate(self.view, []), [])
        with self.assertRaises(ValueError):
            h.simulate(self.view, ["W101"])

    def test_reject_and_replay(self):
        with tempfile.TemporaryDirectory() as root:
            db = h.scratch_store(Path(root))
            choices = h.proposals(self.view)
            token = h.offer(db, choices)
            db.resolve(token, False)
            self.assertEqual(db.items(), [])
            with self.assertRaises(ValueError):
                db.resolve(token, True, [0])
            token = h.offer(db, choices)
            db.resolve(token, True, [0, 0])
            self.assertEqual(len(db.items()), 1)
            with self.assertRaises(ValueError):
                db.resolve(token, True, [1])
            self.assertEqual(len(db.items()), 1)

    def test_actual_rollback_when_second_action_fails(self):
        with tempfile.TemporaryDirectory() as root:
            db = h.scratch_store(Path(root))
            actions = h.proposals(self.view)
            actions["W103"]["title"] = ""
            token = h.offer(db, actions)
            with self.assertRaises(ValueError):
                db.resolve(token, True, [0, 1])
            self.assertEqual(db.items(), [])
            with db.connection() as con:
                state = con.execute("SELECT status FROM turns WHERE id=?", (token,)).fetchone()
            self.assertEqual(state[0], "pending")
            db.resolve(token, True, [0])
            self.assertEqual(len(db.items()), 1)
