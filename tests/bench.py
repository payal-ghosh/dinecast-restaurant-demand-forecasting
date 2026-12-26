"""C07: 30 warm reads of everything the dashboard loads. Run after `python run.py demo`."""
import os
import platform
import time

from tests import sys  # noqa: F401  (adds src to the path)
from dinecast.cli import default_store
from dinecast.store import Store, export_csv

store, times = Store(default_store()), []
for _ in range(31):
    start = time.perf_counter()
    manifest, forecast, _ = store.run()
    store.dataset(manifest["dataset_id"])
    export_csv(manifest, forecast, "OUT-A", "biryani")
    times.append(time.perf_counter() - start)
warm = sorted(times[1:])
print(f"{platform.processor()}, {os.cpu_count()} logical cores")
print(f"{len(warm)} warm reads, p95 {warm[28] * 1000:.0f} ms, max {warm[-1] * 1000:.0f} ms")
