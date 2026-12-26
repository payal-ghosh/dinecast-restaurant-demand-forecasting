"""F07 to F09, C01 and the dashboard, on the synthetic demo."""
import csv
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from dinecast.cli import SYNTHETIC
from dinecast.store import Store, export_csv

ROOT = Path(__file__).resolve().parents[1]


class RunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.store = Store(Path(folder.name) / "store")
        cls.load(cls.store)
        cls.identity = cls.store.train()

    @staticmethod
    def load(store, orders="daily_orders.csv", calendar="calendar.csv"):
        return store.import_dataset(ROOT / "fixtures" / orders,
                                    ROOT / "fixtures" / calendar if calendar else None, SYNTHETIC)

    def app(self, store=None):
        with patch.dict(os.environ, {"DINECAST_STORE": str((store or self.store).root)}):
            return AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

    def test_C01_second_load_and_run_are_identical(self):
        before = self.store.dataset()[0]["dataset_id"]
        self.assertEqual(self.load(self.store), before)
        self.assertEqual(self.store.train(), self.identity)  # raises if any output byte differs

    def test_F08_manifest_is_complete(self):
        manifest = self.store.run()[0]
        for key in ("run_id", "cutoff", "selected_model", "parameters", "seed", "input_sha256",
                    "versions", "validation_by_block", "holdout_overall", "source"):
            self.assertTrue(manifest[key], key)
        self.assertEqual(manifest["cutoff"], "2026-05-20")

    def test_F08_interrupted_run_leaves_the_previous_version(self):
        for call in ("os.rename", "os.replace"):
            with self.subTest(call), patch(f"dinecast.store.{call}", side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    self.store.train(seed=7 if call == "os.rename" else 42)
            self.assertEqual(self.store.run()[0]["run_id"], self.identity)
        self.assertEqual(list(self.store.root.glob("runs/.staging-*")), [])

    def test_F09_export_matches_the_view(self):
        manifest, forecast, _ = self.store.run()
        rows = list(csv.DictReader(io.StringIO(export_csv(manifest, forecast, "OUT-A", "biryani"))))
        self.assertEqual([r["date"] for r in rows], [f"2026-05-{n}" for n in range(21, 28)])
        self.assertEqual({r["run_id"] for r in rows}, {self.identity})
        self.assertEqual({r["source"] for r in rows}, {SYNTHETIC})
        shown = self.app().table[0].value["Portions to plan"].tolist()
        self.assertEqual([int(r["planning_units"]) for r in rows], shown)

    def test_F07_known_future_closure_is_zero(self):
        _, forecast, _ = self.store.run()
        closed = forecast[(forecast["outlet_id"] == "OUT-A") & (forecast["date"] == "2026-05-23")]
        self.assertEqual(closed["forecast"].tolist(), [0, 0, 0])

    def test_dashboard_states(self):
        app = self.app()
        self.assertFalse(app.exception)
        self.assertIn(self.identity, app.markdown[0].value)
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / "store").open()
            self.assertIn("No forecast", self.app(store).info[0].value)
            self.load(store, "constant_orders.csv", None)
            store.train()
            self.assertIn("assumed open", self.app(store).info[0].value)
            (store.root / "latest_run.json").write_text("{broken")
            self.assertIn("could not be read", self.app(store).error[0].value)


if __name__ == "__main__":
    unittest.main()
