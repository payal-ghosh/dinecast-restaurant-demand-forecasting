# Handoff

**What it is:** a local seven-day portion forecaster. Python, pandas, scikit-learn, Streamlit. The app is live at https://payal-dinecast.streamlit.app.

**Layout:** `run.py` (commands), `app.py` (dashboard), `src/dinecast/` with `data.py` (validation, eligibility), `model.py` (methods, backtest), `store.py` (versioned storage, export), `fixtures.py` (synthetic data), `cli.py`.

**Look:** neutral surfaces, thin borders and tinted status labels, modelled on the ReUI component library (reui.io). None of its code is used. Light and dark follow the system setting.

**Run and test:** see the README.

**Decisions**
- Run and dataset IDs are derived from their inputs. Training twice recomputes the output and fails if it differs.
- Closures affect predictions only through the calendar, so an unplanned closure cannot leak into the backtest.
- Tests use the standard library's `unittest`.

**Public version:** `cloud_app.py`. `.streamlit/config.toml` must not set a port, because Streamlit's service expects its own; `tests/test_cloud.py` checks this. Use `run.py view` locally: plain `streamlit run` listens on every network interface.

**Demo page:** `docs/index.html`, `demo.mp4` and `demo.jpg`. It stands alone and belongs to this project only. GitHub Pages can serve it from the `docs` folder of `work/initial-build`; after that, every push to the branch updates it.

**Done:** F01 to F10. **Open:** the list at the end of [REQUIREMENTS.md](REQUIREMENTS.md).

**Latest interface checks:** [Desktop, phone and dark mode](UI_VERIFICATION.md), with updated screenshots.
