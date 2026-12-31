"""Read-only planner dashboard: streamlit run app.py"""
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))
from dinecast import data, pictures  # noqa: E402
from dinecast.cli import default_store  # noqa: E402
from dinecast.store import Store, export_csv  # noqa: E402

LABELS = {"seasonal_naive": "Same weekday last week", "random_forest": "Random forest"}

st.set_page_config(page_title="DineCast", layout="wide")
st.html("<style>[data-testid=stTable] table, [data-testid=stMetric] { background: #fff8de; } [data-testid=stTable] th { color: #5a1130; }"
        " [data-testid=stCaptionContainer] * { color: #5a1130 !important; }</style>")
words, plate = st.columns([5, 4], gap="large", vertical_alignment="center")
words.title("How much to cook this week")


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
left, right = words.columns(2)
outlet = left.selectbox("Outlet", sorted({o for o, _ in pairs}))
item = right.selectbox("Item", sorted(i for o, i in pairs if o == outlet))
coverage = next(c for c in quality["coverage"] if (c["outlet_id"], c["item_id"]) == (outlet, item))

words.markdown(f"**Source:** {manifest['source']}  \n"
               f"**Trained through:** {manifest['cutoff']} · **Units:** observed portions ordered per day  \n"
               f"**Method:** {LABELS[manifest['selected_model']]} · **Version:** `{manifest['run_id']}`")

history = pd.DataFrame([{"date": r["service_date"], "Observed": r["units"]} for r in orders
                        if (r["outlet_id"], r["item_id"]) == (outlet, item)]).set_index("date")
if coverage["status"] != "eligible":
    st.warning(f"No forecast for this series: {coverage['reason']}.")
    st.altair_chart(alt.Chart(history.tail(56).reset_index()).mark_line(color="#5a1130").encode(
        x=alt.X("date:T", title=None), y=alt.Y("Observed:Q", title="Portions"),
    ).properties(height=280))
    st.stop()

selected = forecast[(forecast["outlet_id"] == outlet) & (forecast["item_id"] == item)]
ahead = selected.assign(date=[data.parse_date(d) for d in selected["date"]]).set_index("date")
week = [(f"{d:%a}", int(units), calendar.get((d, outlet), True)) for d, units in ahead["planning_units"].items()]
plate.markdown(pictures.thali(week, item), unsafe_allow_html=True)  # st.html drops SVG; the names are escaped
total, peak, closed = words.columns(3)
total.metric("Portions to plan", f"{ahead['planning_units'].sum():,}", border=True)
peak.metric("Busiest day", ahead['planning_units'].idxmax().strftime("%a %d %b"), border=True)
closed.metric("Scheduled closures", sum(not calendar.get((d, outlet), True) for d in ahead.index), border=True)
st.subheader("Forecast")
chart = pd.concat([history.tail(56), ahead[["forecast"]].rename(columns={"forecast": "Forecast"})])
# Keep wheel and touch scrolling with the page; the chart needs hover, not zoom.
points = chart.rename_axis("Date").reset_index().melt("Date", var_name="Series", value_name="Portions")
plot = alt.Chart(points).mark_line(strokeWidth=4).encode(
    x=alt.X("Date:T", title=None), y=alt.Y("Portions:Q", scale=alt.Scale(zero=True)),
    color=alt.Color("Series:N", scale=alt.Scale(domain=["Observed", "Forecast"], range=["#5a1130", "#0b7a55"]),
                    legend=alt.Legend(orient="top")),
    tooltip=[alt.Tooltip("Date:T", format="%d %b %Y"), "Series:N", alt.Tooltip("Portions:Q", format=".2f")],
).properties(height=300, background="#fff8de", padding={"left": 18, "right": 18, "top": 18, "bottom": 18})
st.altair_chart(plot)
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

st.subheader(f"Everything {outlet} cooks this week")
kitchen = forecast[forecast["outlet_id"] == outlet].groupby("item_id")["planning_units"].sum()
st.markdown(pictures.pots([(name, int(units)) for name, units in kitchen.items()]), unsafe_allow_html=True)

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
