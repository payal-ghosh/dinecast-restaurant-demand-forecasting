"""CSV validation, series eligibility and safe CSV text."""
import csv
import re
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np

MIN_DAYS = 84
MAX_REPORTED_ERRORS = 100
ORDER_COLUMNS = ["service_date", "outlet_id", "item_id", "units"]
CALENDAR_COLUMNS = ["date", "outlet_id", "is_open"]


class ImportRejected(ValueError):
    """The file broke the schema. `errors` holds (line, field, message)."""

    def __init__(self, errors):
        self.errors = errors
        super().__init__("\n".join(f"line {n}, {field}: {msg}" for n, field, msg in errors))


def parse_date(text):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        raise ValueError("expected an ISO date, YYYY-MM-DD")
    return date.fromisoformat(text)


def parse_id(text):
    if not text.strip() or text != text.strip() or len(text) > 64 or not text.isprintable():
        raise ValueError("expected 1-64 printable characters without surrounding spaces")
    return text


def parse_units(text):
    if not re.fullmatch(r"[0-9]{1,9}", text):
        raise ValueError("expected a whole number from 0 to 999999999")
    return int(text)


def parse_bool(text):
    if text.lower() not in ("true", "false"):
        raise ValueError("expected true or false")
    return text.lower() == "true"


def _read(path, required, optional, parsers, key):
    """Stream a CSV so long histories never sit in memory as raw text."""
    rows, errors, seen = [], [], {}
    try:
        with open(path, encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, strict=True)
            header = next(reader, [])
            missing = [c for c in required if c not in header]
            unknown = [c for c in header if c not in required + optional]
            if missing or unknown or len(set(header)) != len(header):
                raise ImportRejected([(1, "header", f"missing {missing}, unexpected {unknown}, "
                                                    "column names must be unique")])
            for values in reader:
                line = reader.line_num
                if len(errors) >= MAX_REPORTED_ERRORS:
                    break
                if len(values) != len(header):
                    errors.append((line, "row", f"expected {len(header)} fields, found {len(values)}"))
                    continue
                raw, row, bad = dict(zip(header, values)), {}, False
                for column in header:
                    if column in optional and raw[column] == "":
                        continue
                    try:
                        row[column] = parsers[column](raw[column])
                    except ValueError as exc:
                        errors.append((line, column, str(exc)))
                        bad = True
                if bad:
                    continue
                identity = tuple(row[c] for c in key)
                if identity in seen:
                    errors.append((line, "+".join(key), f"duplicate of line {seen[identity]}"))
                    continue
                seen[identity] = line
                row["_line"] = line
                rows.append(row)
    except UnicodeDecodeError:
        raise ImportRejected([(0, "file", "not valid UTF-8")]) from None
    except csv.Error as exc:
        raise ImportRejected([(0, "file", f"malformed CSV: {exc}")]) from None
    if not rows and not errors:
        errors.append((1, "file", "no data rows"))
    if errors:
        raise ImportRejected(errors)
    return rows


def read_orders(path):
    rows = _read(path, ORDER_COLUMNS, ["is_open"],
                 {"service_date": parse_date, "outlet_id": parse_id, "item_id": parse_id,
                  "units": parse_units, "is_open": parse_bool},
                 ("service_date", "outlet_id", "item_id"))
    errors = [(r["_line"], "units", "closed days must have zero units")
              for r in rows if not r.setdefault("is_open", True) and r["units"]]
    if errors:
        raise ImportRejected(errors[:MAX_REPORTED_ERRORS])
    return sorted(rows, key=lambda r: (r["outlet_id"], r["item_id"], r["service_date"]))


def read_calendar(path):
    """Return {(date, outlet_id): is_open}, holding only what was known in advance."""
    rows = _read(path, CALENDAR_COLUMNS, [],
                 {"date": parse_date, "outlet_id": parse_id, "is_open": parse_bool},
                 ("date", "outlet_id"))
    return {(r["date"], r["outlet_id"]): r["is_open"] for r in rows}


@dataclass(frozen=True)
class Series:
    """An unbroken run of daily units. units[i] belongs to start + i days."""
    outlet: str
    item: str
    start: date
    units: np.ndarray

    @property
    def end(self):
        return self.start + timedelta(days=len(self.units) - 1)

    def index(self, day):
        return (day - self.start).days


def assess(orders, calendar=None):
    """Split orders into eligible series and a quality report. Gaps are never filled."""
    end = max(r["service_date"] for r in orders)
    grouped = {}
    for row in orders:
        grouped.setdefault((row["outlet_id"], row["item_id"]), []).append(row)
    eligible, coverage = [], []
    for (outlet, item), rows in grouped.items():
        days = [r["service_date"] for r in rows]
        present = set(days)
        span = (days[-1] - days[0]).days + 1
        missing = [d for d in (days[0] + timedelta(days=i) for i in range(span)) if d not in present]
        tail = len(rows) if not missing else sum(d > missing[-1] for d in days)
        if days[-1] != end:
            status, reason = "stale", f"last row {days[-1]}, dataset ends {end}"
        elif tail < MIN_DAYS and missing and span >= MIN_DAYS:
            status, reason = "gap", f"missing day inside the final {MIN_DAYS} days"
        elif tail < MIN_DAYS:
            status, reason = "insufficient_data", f"{tail} contiguous days, {MIN_DAYS} required"
        else:
            status, reason = "eligible", f"{tail} contiguous days used"
            eligible.append(Series(outlet, item, days[-tail],
                                   np.array([r["units"] for r in rows[-tail:]], dtype=float)))
        coverage.append({"outlet_id": outlet, "item_id": item, "rows": len(rows),
                         "first_date": str(days[0]), "last_date": str(days[-1]),
                         "missing_days": len(missing),
                         "missing_examples": [str(d) for d in missing[:10]],
                         "status": status, "reason": reason})
    conflicts = sorted({f"{r['service_date']} {r['outlet_id']}" for r in orders if r["units"]
                        and (calendar or {}).get((r["service_date"], r["outlet_id"])) is False})
    return eligible, {"rows": len(orders), "series": len(grouped), "eligible_series": len(eligible),
                      "end_date": str(end), "calendar_conflicts": conflicts, "coverage": coverage}


def safe_text(value):
    """Stop spreadsheets from executing text cells. Only for text, never for numbers."""
    return "'" + value if value.lstrip()[:1] in ("=", "+", "-", "@") else value
