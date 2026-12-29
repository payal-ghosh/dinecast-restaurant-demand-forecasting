"""Entry point for Streamlit Community Cloud: load the demo data once, then show the normal app."""
import runpy
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))
from dinecast.cli import main  # noqa: E402


@st.cache_resource(show_spinner="Preparing the demo data")
def prepare():
    if main(["demo"]):
        raise RuntimeError("the demo data could not be prepared; see the log")


prepare()
runpy.run_path(str(ROOT / "app.py"))
