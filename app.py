"""Read-only planner dashboard: streamlit run app.py"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))
from dinecast import data  # noqa: E402
from dinecast.cli import default_store  # noqa: E402
from dinecast.store import Store, export_csv  # noqa: E402

LABELS = {"seasonal_naive": "Same weekday last week", "random_forest": "Random forest"}

st.set_page_config(page_title="DineCast", layout="wide")
st.title("DineCast: portions for the next seven days")


def metric_table(rows):
    frame = pd.DataFrame(rows)
    frame["model"] = frame["model"].map(LABELS)
    frame["wape_percent"] = ["Unavailable" if pd.isna(v) else f"{v:.2f}%" for v in frame["wape_percent"]]
    return frame.rename(columns={"model": "Method", "outlet_id": "Outlet", "item_id": "Item", "rows": "Rows",
                                 "mae": "MAE", "rmse": "RMSE", "wape_percent": "WAPE"})


store = Store(default_store())
try:
    run = store.run()
    dataset = store.dataset(run[0]["dataset_id"]) if run else None
    active = store.dataset() if run else None
except (OSError, ValueError, KeyError):
    st.error("The saved forecast could not be read. Check the local store, then reload this page.")
    st.button("Try again")
    st.stop()

if not run:
    st.info("No forecast has been published yet. Run `python run.py demo`, then reload this page.")
    st.stop()

manifest, forecast, _ = run
info, orders, calendar = dataset
quality = info["quality"]

if active[0]["dataset_id"] != manifest["dataset_id"]:
    st.warning("Newer data has been imported. This is still the last completed forecast.")
if manifest["candidate"]["status"] == "failed":
    st.warning(f"The random forest failed ({manifest['candidate']['error']}), so it was not compared.")

pairs = [(c["outlet_id"], c["item_id"]) for c in quality["coverage"]]
left, right = st.columns(2)
outlet = left.selectbox("Outlet", sorted({o for o, _ in pairs}))
item = right.selectbox("Item", sorted(i for o, i in pairs if o == outlet))
coverage = next(c for c in quality["coverage"] if (c["outlet_id"], c["item_id"]) == (outlet, item))

st.markdown(f"**Source:** {manifest['source']}  \n"
            f"**Trained through:** {manifest['cutoff']} · **Units:** observed portions ordered per day  \n"
            f"**Method:** {LABELS[manifest['selected_model']]} · **Version:** `{manifest['run_id']}`")

history = pd.DataFrame([{"date": r["service_date"], "Observed": r["units"]} for r in orders
                        if (r["outlet_id"], r["item_id"]) == (outlet, item)]).set_index("date")
if coverage["status"] != "eligible":
    st.warning(f"No forecast for this series: {coverage['reason']}.")
    st.line_chart(history.tail(56), y_label="Portions")
    st.stop()

selected = forecast[(forecast["outlet_id"] == outlet) & (forecast["item_id"] == item)]
ahead = selected.assign(date=[data.parse_date(d) for d in selected["date"]]).set_index("date")
st.subheader("Forecast")
chart = pd.concat([history.tail(56), ahead[["forecast"]].rename(columns={"forecast": "Forecast"})])
st.container(border=True).line_chart(chart, y_label="Portions", color=["#257de0", "#f47230"])
defaulted = [d.split(" ", 1)[0] for d in manifest["calendar_defaulted_open"] if d.split(" ", 1)[1] == outlet]
if defaulted:
    st.info(f"No opening calendar for {', '.join(defaulted)}. The outlet is assumed open.")
st.table(pd.DataFrame({"Date": [f"{d:%a %d %b %Y}" for d in ahead.index],
                       "Forecast": [f"{v:.2f}" for v in ahead["forecast"]],
                       "Portions to plan": ahead["planning_units"].to_numpy(),
                       "Note": ["" if calendar.get((d, outlet), True) else "Closed" for d in ahead.index],
                       }).set_index("Date"))
st.download_button("Download these seven days (CSV)",
                   export_csv(manifest, forecast, outlet, item).encode("utf-8-sig"),
                   file_name=f"dinecast_{manifest['run_id']}.csv", mime="text/csv")

st.subheader("How the methods compared")
st.write("Average error across three earlier weeks. Lower is better. The simpler method wins a tie.")
st.table(metric_table(manifest["validation_overall"]).set_index("Method"))
with st.expander("Error for this series, and the final test week"):
    st.write("Validation weeks, this series")
    st.table(metric_table([m for m in manifest["validation_by_series"]
                           if (m["outlet_id"], m["item_id"]) == (outlet, item)]).set_index("Method"))
    st.write("Final test week, all series. It was not used to choose the method.")
    st.table(metric_table(manifest["holdout_overall"]).set_index("Method"))

with st.expander("Data quality", expanded=quality["eligible_series"] < quality["series"]):
    st.write(f"{quality['rows']} rows. {quality['eligible_series']} of {quality['series']} series could be forecast.")
    st.table(pd.DataFrame(quality["coverage"])[["outlet_id", "item_id", "first_date", "last_date",
                                               "missing_days", "status", "reason"]])
with st.expander("Observed history as a table"):
    st.table(history.tail(56))
st.caption("Orders are not the same as demand: a stockout hides portions that would have sold.")
