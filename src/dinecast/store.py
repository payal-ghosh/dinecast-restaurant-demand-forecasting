"""Versioned local storage. A small pointer file, replaced atomically, names what is live."""
import csv
import hashlib
import io
import json
import os
import shutil
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import __version__, data, model

MARKER = ".dinecast-store"


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256(path):
    with open(path, "rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:12]


class Store:
    def __init__(self, root):
        self.root = Path(root)

    def open(self):
        """Create the store folder. Refuse to adopt a folder that holds anything else."""
        if self.root.exists() and any(self.root.iterdir()) and not (self.root / MARKER).exists():
            raise RuntimeError(f"{self.root} is not empty and is not a DineCast store")
        for name in ("datasets", "runs"):
            (self.root / name).mkdir(parents=True, exist_ok=True)
        (self.root / MARKER).touch()
        return self

    def reset(self):
        if self.root.exists():
            if not (self.root / MARKER).exists():
                raise RuntimeError(f"refusing to delete {self.root}: it is not a DineCast store")
            shutil.rmtree(self.root)

    def log(self, operation, result, actor, correlation_id, **detail):
        event = {"time": utc_now(), "operation": operation, "result": result, "actor": actor,
                 "correlation_id": correlation_id, **detail}
        with open(self.root / "events.log", "a", encoding="utf-8") as handle:
            handle.write(json.dumps(event) + "\n")

    @contextmanager
    def operation(self, name, actor):
        """Log the outcome of one command without copying row contents into the log."""
        correlation_id, detail = uuid.uuid4().hex[:12], {}
        try:
            yield detail
        except Exception as exc:
            try:
                self.log(name, "failed", actor, correlation_id, error=type(exc).__name__)
            except OSError:
                pass  # storage is down: the original error matters more
            raise
        self.log(name, "ok", actor, correlation_id, **detail)

    def _publish(self, kind, identity, pointer, write):
        """Build in a staging folder, rename it into place, then move the pointer."""
        target = self.root / kind / identity
        staging = self.root / kind / f".staging-{uuid.uuid4().hex}"
        staging.mkdir()
        try:
            write(staging)
            if target.exists():
                for new in staging.iterdir():
                    if new.suffix == ".csv" and new.read_bytes() != (target / new.name).read_bytes():
                        raise RuntimeError(f"{identity} was not reproducible: {new.name} differs")
            else:
                os.rename(staging, target)
            temporary = self.root / f".{pointer}-{uuid.uuid4().hex}"
            temporary.write_text(json.dumps({"id": identity}), encoding="utf-8")
            os.replace(temporary, self.root / pointer)
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    def _current(self, pointer):
        path = self.root / pointer
        return json.loads(path.read_text(encoding="utf-8"))["id"] if path.exists() else None

    def import_dataset(self, orders_path, calendar_path, source, actor="local-analyst"):
        self.open()
        with self.operation("import", actor) as detail:
            orders = data.read_orders(orders_path)
            calendar = data.read_calendar(calendar_path) if calendar_path else {}
            _, quality = data.assess(orders, calendar)
            hashes = {"daily_orders.csv": sha256(orders_path)}
            if calendar_path:
                hashes["calendar.csv"] = sha256(calendar_path)
            identity = "data_" + digest([hashes, source])

            def write(folder):
                shutil.copyfile(orders_path, folder / "daily_orders.csv")
                if calendar_path:
                    shutil.copyfile(calendar_path, folder / "calendar.csv")
                if any(sha256(folder / name) != value for name, value in hashes.items()):
                    raise RuntimeError("an input file changed while it was being imported")
                (folder / "dataset.json").write_text(json.dumps(
                    {"dataset_id": identity, "source": source, "sha256": hashes,
                     "imported_at": utc_now(), "quality": quality}, indent=2), encoding="utf-8")

            self._publish("datasets", identity, "active_dataset.json", write)
            detail.update(dataset_id=identity, rows=quality["rows"])
        return identity

    def dataset(self, identity=None):
        identity = identity or self._current("active_dataset.json")
        if not identity:
            return None
        folder = self.root / "datasets" / identity
        orders = data.read_orders(folder / "daily_orders.csv")
        path = folder / "calendar.csv"
        calendar = data.read_calendar(path) if path.exists() else {}
        return json.loads((folder / "dataset.json").read_text(encoding="utf-8")), orders, calendar

    def train(self, seed=model.SEED, actor="local-analyst"):
        self.open()
        with self.operation("train", actor) as detail:
            active = self.dataset()
            if active is None:
                raise RuntimeError("import a dataset before training")
            info, orders, calendar = active
            series, _ = data.assess(orders, calendar)
            summary, forecast, predictions = model.train(series, calendar, seed)
            # The ID is derived from everything that decides the output, so a rerun is a check.
            identity = "run_" + digest([info["dataset_id"], seed, summary["parameters"],
                                        summary["versions"], __version__, summary["candidate"]])
            manifest = {"run_id": identity, "created_at": utc_now(), "app_version": __version__,
                        "dataset_id": info["dataset_id"], "source": info["source"],
                        "input_sha256": info["sha256"], **summary}

            def write(folder):
                forecast.to_csv(folder / "forecast.csv", index=False, lineterminator="\n")
                predictions.to_csv(folder / "backtest.csv", index=False, lineterminator="\n")
                (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

            self._publish("runs", identity, "latest_run.json", write)
            detail.update(run_id=identity, selected=summary["selected_model"],
                          candidate=summary["candidate"]["status"])
        return identity

    def run(self):
        identity = self._current("latest_run.json")
        if not identity:
            return None
        folder = self.root / "runs" / identity
        text = {"outlet_id": str, "item_id": str}
        return (json.loads((folder / "manifest.json").read_text(encoding="utf-8")),
                pd.read_csv(folder / "forecast.csv", dtype=text, keep_default_na=False),
                pd.read_csv(folder / "backtest.csv", dtype=text, keep_default_na=False))


def export_csv(manifest, forecast, outlet=None, item=None):
    """CSV for the selected scope, ordered by outlet, item and date."""
    rows = forecast[(forecast["outlet_id"].eq(outlet) if outlet else True)
                    & (forecast["item_id"].eq(item) if item else True)] if outlet or item else forecast
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(["date", "outlet_id", "item_id", "forecast_units", "planning_units", "run_id", "source"])
    for r in rows.sort_values(["outlet_id", "item_id", "date"]).itertuples():
        writer.writerow([r.date, data.safe_text(r.outlet_id), data.safe_text(r.item_id), r.forecast,
                         r.planning_units, manifest["run_id"], data.safe_text(manifest["source"])])
    return out.getvalue()
