"""F01, F02, F10 and shared import rules."""
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from dinecast import data, fixtures
from dinecast.store import Store, sha256

ROOT = Path(__file__).resolve().parents[1]
HEADER = "service_date,outlet_id,item_id,units,is_open\n"


def days(count, outlet="A", item="x", start=date(2026, 1, 1), skip=()):
    return [f"{start + timedelta(days=n)},{outlet},{item},{n % 7 + 1},true"
            for n in range(count) if n + 1 not in skip]


class ImportTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.store = Store(self.dir / "store")

    def write(self, lines, name="orders.csv"):
        path = self.dir / name
        path.write_text(HEADER + "\n".join(lines) + "\n", encoding="utf-8")
        return path

    def test_F01_duplicate_names_both_lines_and_keeps_active_dataset(self):
        good = self.store.import_dataset(self.write(days(84)), None, "test")
        rows = days(84)
        with self.assertRaises(data.ImportRejected) as caught:
            self.store.import_dataset(self.write(rows + [rows[4]]), None, "test")
        self.assertEqual(caught.exception.errors[0][0], 86)
        self.assertIn("duplicate of line 6", str(caught.exception))
        self.assertEqual(self.store.dataset()[0]["dataset_id"], good)

    def test_F01_checksum_and_counts_recorded(self):
        path = self.write(days(84))
        self.store.import_dataset(path, None, "test")
        info = self.store.dataset()[0]
        self.assertEqual(info["sha256"]["daily_orders.csv"], sha256(path))
        self.assertEqual(info["quality"]["coverage"][0]["rows"], 84)

    def test_F02_missing_day_is_excluded_not_filled(self):
        series, quality = data.assess(data.read_orders(self.write(days(84, skip=(60,)))))
        self.assertEqual(series, [])
        self.assertEqual(quality["coverage"][0]["status"], "gap")
        self.assertEqual(quality["coverage"][0]["missing_examples"], ["2026-03-01"])

    def test_F02_short_history_and_old_gap(self):
        rows = days(83, item="short", start=date(2026, 1, 18)) + days(100, item="old-gap", skip=(5,))
        series, quality = data.assess(data.read_orders(self.write(rows)))
        self.assertEqual([(s.item, len(s.units)) for s in series], [("old-gap", 95)])
        self.assertEqual({c["item_id"]: c["status"] for c in quality["coverage"]},
                         {"short": "insufficient_data", "old-gap": "eligible"})

    def test_F10_series_ending_early_is_stale(self):
        rows = days(100) + days(93, outlet="B")
        series, quality = data.assess(data.read_orders(self.write(rows)))
        self.assertEqual([s.outlet for s in series], ["A"])
        self.assertEqual(quality["coverage"][1]["status"], "stale")

    def test_C03_bad_values_report_line_and_field(self):
        cases = {"2026-02-30,A,x,1,true": "service_date", "01/02/2026,A,x,1,true": "service_date",
                 "2026-02-01,A,x,nan,true": "units", "2026-02-01,A,x,-1,true": "units",
                 "2026-02-01,A,x,1.5,true": "units", "2026-02-01,A,x,²,true": "units",
                 "2026-02-01,,x,1,true": "outlet_id", "2026-02-01,A,x,3,false": "units",
                 "2026-02-01,A,x,1,maybe": "is_open", "2026-02-01,A,x": "row"}
        for line, field in cases.items():
            with self.subTest(line), self.assertRaises(data.ImportRejected) as caught:
                data.read_orders(self.write([line]))
            self.assertEqual(caught.exception.errors[0][:2], (2, field))

    def test_C03_wrong_encoding_header_and_empty_file(self):
        path = self.dir / "bad.csv"
        for content in (HEADER.encode() + b"2026-01-01,\xff,x,1,true\n", b"day,units\n1,2\n", b"", HEADER.encode()):
            path.write_bytes(content)
            with self.subTest(content), self.assertRaises(data.ImportRejected):
                data.read_orders(path)

    def test_C04_unicode_round_trip_and_formula_text(self):
        rows = data.read_orders(self.write(["2026-02-28,कोलकाता,মাছ,1,true"]))
        self.assertEqual((rows[0]["outlet_id"], rows[0]["item_id"]), ("कोलकाता", "মাছ"))
        self.assertEqual(data.safe_text("=1+1"), "'=1+1")
        self.assertEqual(data.safe_text("biryani"), "biryani")

    def test_C06_storage_failure_keeps_previous_dataset_and_logs(self):
        good = self.store.import_dataset(self.write(days(84)), None, "test")
        with patch("dinecast.store.os.replace", side_effect=OSError("disk unavailable")):
            with self.assertRaises(OSError):
                self.store.import_dataset(self.write(days(90)), None, "test")
        self.assertEqual(self.store.dataset()[0]["dataset_id"], good)
        self.assertIn('"result": "failed"', (self.store.root / "events.log").read_text())
        self.assertNotEqual(self.store.import_dataset(self.write(days(90)), None, "test"), good)

    def test_C01_reset_only_deletes_a_dinecast_store(self):
        (self.dir / "keep.txt").write_text("mine")
        for action in (Store(self.dir).reset, Store(self.dir).open):
            with self.assertRaises(RuntimeError):
                action()
        self.store.open().reset()
        self.assertFalse(self.store.root.exists())
        self.assertTrue((self.dir / "keep.txt").exists())

    def test_C08_committed_fixtures_match_the_generator(self):
        fixtures.generate(self.dir / "again")
        for path in (self.dir / "again").iterdir():
            self.assertEqual(path.read_bytes(), (ROOT / "fixtures" / path.name).read_bytes(), path.name)


if __name__ == "__main__":
    unittest.main()
