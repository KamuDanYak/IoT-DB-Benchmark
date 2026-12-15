import math
import random
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from backends import AVAILABLE, get_backend
from simulator import generate_readings


def percentile(values, p):
    if not values:
        return 0.0
    s = sorted(values)
    idx = max(0, math.ceil(p / 100 * len(s)) - 1)
    return s[idx]


def avg(values):
    return sum(values) / len(values) if values else 0.0


def run_benchmark(key, total_records=1000, batch_size=100, read_queries=50, workers=5):
    backend = get_backend(key)
    errors = 0
    try:
        backend.setup()
        backend.clear()

        # 1) Uji tulis (satu koneksi, per batch)
        data = generate_readings(total_records)
        write_ms = []
        t0 = time.perf_counter()
        for i in range(0, len(data), batch_size):
            batch = data[i:i + batch_size]
            s = time.perf_counter()
            try:
                backend.insert_batch(batch)
            except Exception:
                errors += 1
            write_ms.append((time.perf_counter() - s) * 1000)
        write_elapsed = time.perf_counter() - t0
        write_rps = total_records / write_elapsed if write_elapsed else 0

        # 2) Uji baca dan agregasi
        devices = list({d["device_id"] for d in data})
        read_ms, agg_ms = [], []
        for _ in range(read_queries):
            dev = random.choice(devices)
            s = time.perf_counter()
            try:
                backend.read_latest(dev)
            except Exception:
                errors += 1
            read_ms.append((time.perf_counter() - s) * 1000)
            s = time.perf_counter()
            try:
                backend.aggregate_avg(dev)
            except Exception:
                errors += 1
            agg_ms.append((time.perf_counter() - s) * 1000)
    finally:
        backend.close()

    # 3) Uji concurrent: banyak "device" menulis bersamaan
    per_worker = max(batch_size, total_records // workers)

    def worker_task(_):
        local_errors = 0
        lat = []
        b = get_backend(key)
        try:
            rows = generate_readings(per_worker)
            for i in range(0, len(rows), batch_size):
                s = time.perf_counter()
                try:
                    b.insert_batch(rows[i:i + batch_size])
                except Exception:
                    local_errors += 1
                lat.append((time.perf_counter() - s) * 1000)
        finally:
            b.close()
        return lat, local_errors

    c0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        outputs = list(pool.map(worker_task, range(workers)))
    c_elapsed = time.perf_counter() - c0
    conc_lat = [x for lat, _ in outputs for x in lat]
    errors += sum(e for _, e in outputs)
    conc_rps = (per_worker * workers) / c_elapsed if c_elapsed else 0

    return {
        "Waktu": datetime.now().strftime("%H:%M:%S"),
        "Platform": AVAILABLE[key],
        "Record": total_records,
        "Tulis (record/detik)": round(write_rps, 1),
        "Latency tulis per batch (ms)": round(avg(write_ms), 2),
        "Latency baca rata-rata (ms)": round(avg(read_ms), 2),
        "Latency baca p95 (ms)": round(percentile(read_ms, 95), 2),
        "Latency agregasi rata-rata (ms)": round(avg(agg_ms), 2),
        "Concurrent (record/detik)": round(conc_rps, 1),
        "Concurrent p95 per batch (ms)": round(percentile(conc_lat, 95), 2),
        "Error": errors,
    }
