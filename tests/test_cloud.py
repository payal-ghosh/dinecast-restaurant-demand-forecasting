"""The hosted entry point builds its own demo data and then shows the normal page."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


class CloudTests(unittest.TestCase):
    def test_first_visit_needs_no_setup(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"DINECAST_STORE": str(Path(folder) / "store")}):
            app = AppTest.from_file(str(ROOT / "cloud_app.py"), default_timeout=60).run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            self.assertGreater(len(app.selectbox), 1)
            app.selectbox[0].select_index(1).run()
            self.assertFalse(app.exception)

    def test_config_leaves_the_address_to_the_host(self):
        config = (ROOT / ".streamlit/config.toml").read_text(encoding="utf-8")
        self.assertNotRegex(config, r"(?m)^(port|address)\s*=")


if __name__ == "__main__":
    unittest.main()
