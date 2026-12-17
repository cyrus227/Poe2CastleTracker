import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tracker

FIXTURE = json.loads((Path(__file__).parent / "fixture.json").read_text(encoding="utf-8"))


class ParseTest(unittest.TestCase):
    def test_parse_fixture(self):
        castles = tracker.parse_castles(FIXTURE)
        self.assertEqual(len(castles), 6)
        for c in castles:
            self.assertIn("faction", c)
            self.assertIn("flags", c)

    def test_parse_rejects_missing_data(self):
        with self.assertRaises(ValueError):
            tracker.parse_castles({"meta": {}})

    def test_parse_rejects_missing_field(self):
        bad = copy.deepcopy(FIXTURE)
        del bad["data"][0]["faction"]
        with self.assertRaises(ValueError):
            tracker.parse_castles(bad)


class StatsTest(unittest.TestCase):
    def setUp(self):
        self.castles = tracker.parse_castles(FIXTURE)

    def test_faction_stats_sums_to_total(self):
        stats = tracker.faction_stats(self.castles)
        self.assertEqual(sum(s["castles"] for s in stats), 6)
        self.assertAlmostEqual(sum(s["percent"] for s in stats), 100.0, delta=0.2)

    def test_flagged(self):
        self.assertEqual([c["index"] for c in tracker.flagged(self.castles, "underattack")],
                         [self.castles[1]["index"]])
        self.assertEqual([c["index"] for c in tracker.flagged(self.castles, "blood")],
                         [self.castles[2]["index"]])

    def test_recent_captures_sorted_desc(self):
        recent = tracker.recent_captures(self.castles)
        times = [r["captured"] for r in recent]
        self.assertEqual(times, sorted(times, reverse=True))


class DiffTest(unittest.TestCase):
    def test_ownership_change_detected(self):
        old = tracker.parse_castles(FIXTURE)
        new = copy.deepcopy(old)
        new[0]["faction"] = "Karui" if old[0]["faction"] != "Karui" else "Ezomyte"
        new[0]["captured"] = "2026-12-17T12:00:00Z"
        events = tracker.diff_snapshots(old, new)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["castle"], old[0]["index"])
        self.assertEqual(events[0]["from_faction"], old[0]["faction"])
        self.assertEqual(events[0]["to_faction"], new[0]["faction"])

    def test_no_change_no_events(self):
        castles = tracker.parse_castles(FIXTURE)
        self.assertEqual(tracker.diff_snapshots(castles, copy.deepcopy(castles)), [])


if __name__ == "__main__":
    unittest.main()


class HistoryTest(unittest.TestCase):
    def test_cumulative_changes_and_history(self):
        old = tracker.parse_castles(FIXTURE)
        mid = copy.deepcopy(old)
        new = copy.deepcopy(old)
        new[0]["faction"] = "Karui" if old[0]["faction"] != "Karui" else "Ezomyte"
        new[0]["captured"] = "2026-12-17T12:00:00Z"
        events = tracker.cumulative_changes([old, mid, new, copy.deepcopy(new)])
        self.assertEqual(len(events), 1)
        records = [{"meta": {"last_update": "2026-12-17T10:00:00Z"}, "data": old},
                   {"meta": {"last_update": "2026-12-17T11:00:00Z"}, "data": new}]
        history = tracker.faction_history(records)
        self.assertEqual([h["total"] for h in history], [6, 6])
        self.assertEqual(sum(history[1]["counts"].values()), 6)


class SnapshotAgeTest(unittest.TestCase):
    def test_stamp_age_ignores_mtime(self):
        from datetime import datetime, timezone
        now = datetime(2026, 12, 17, 11, 0, tzinfo=timezone.utc).timestamp()
        age = tracker.snapshot_stamp_age_seconds(
            "snapshot-20261217T103000Z.json", now=now)
        self.assertEqual(age, 1800)
        self.assertIsNone(tracker.snapshot_stamp_age_seconds("other.json", now=now))
