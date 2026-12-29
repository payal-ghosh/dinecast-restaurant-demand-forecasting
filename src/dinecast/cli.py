"""Analyst commands. The dashboard never imports or trains."""
import argparse
import os
import subprocess
import sys
from pathlib import Path

from . import fixtures
from .data import ImportRejected
from .model import NoEligibleSeries
from .store import Store, export_csv

ROOT = Path(__file__).resolve().parents[2]
SYNTHETIC = "SYNTHETIC demo data, seed 42"


def default_store():
    return Path(os.environ.get("DINECAST_STORE", ROOT / "var"))


def print_summary(manifest):
    print(f"run {manifest['run_id']} | cutoff {manifest['cutoff']} | {manifest['source']}")
    print(f"candidate {manifest['candidate']['status']} | selected {manifest['selected_model']}")
    for name in ("validation_overall", "validation_by_series", "holdout_overall"):
        print(name)
        for m in manifest[name]:
            wape = "unavailable" if m["wape_percent"] is None else f"{m['wape_percent']:.2f}%"
            scope = "/".join(m[k] for k in ("model", "outlet_id", "item_id") if k in m)
            print(f"  {scope:<38} rows {m['rows']:>4}  MAE {m['mae']:.3f}  RMSE {m['rmse']:.3f}  WAPE {wape}")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="run.py", description="DineCast local forecasting")
    parser.add_argument("--store", type=Path, default=default_store())
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("view", help="open the read-only page on this computer only")
    commands.add_parser("demo", help="import the synthetic fixture and train")
    commands.add_parser("fixtures", help="regenerate the synthetic fixture files")
    commands.add_parser("train", help="train on the active dataset")
    commands.add_parser("reset", help="delete the local store only")
    load = commands.add_parser("import", help="validate and activate a dataset")
    load.add_argument("orders", type=Path)
    load.add_argument("--calendar", type=Path)
    load.add_argument("--source", required=True, help="where the data came from and its permission")
    export = commands.add_parser("export", help="write the latest forecast as CSV")
    export.add_argument("output", type=Path)
    export.add_argument("--outlet")
    export.add_argument("--item")
    args = parser.parse_args(argv)
    if args.command == "view":
        return subprocess.call([sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
                                "--server.address", "127.0.0.1", "--server.port", "8601"])
    store = Store(args.store)
    try:
        if args.command == "fixtures":
            fixtures.generate(ROOT / "fixtures")
        elif args.command == "reset":
            store.reset()
        elif args.command == "import":
            print(store.import_dataset(args.orders, args.calendar, args.source))
            quality = store.dataset()[0]["quality"]
            print(f"{quality['rows']} rows, {quality['eligible_series']} of {quality['series']} series eligible")
            for c in quality["coverage"]:
                if c["status"] != "eligible":
                    print(f"  excluded {c['outlet_id']}/{c['item_id']}: {c['status']}, {c['reason']}")
        elif args.command == "export":
            run = store.run()
            if run is None:
                raise RuntimeError("train before exporting")
            args.output.write_text(export_csv(*run[:2], args.outlet, args.item),
                                   encoding="utf-8-sig", newline="")
        else:
            if args.command == "demo":
                store.import_dataset(ROOT / "fixtures/daily_orders.csv", ROOT / "fixtures/calendar.csv", SYNTHETIC)
            store.train()
            print_summary(store.run()[0])
    except (ImportRejected, NoEligibleSeries, RuntimeError, OSError) as exc:
        print(f"Failed, previous results are unchanged.\n{exc}", file=sys.stderr)
        return 1
    return 0
