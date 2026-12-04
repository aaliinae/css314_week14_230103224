"""Embarrassingly parallel Monte Carlo integration weak-scaling kernel."""
import argparse
import hashlib
import math
import os
import random
import time
import os
import resource
from concurrent.futures import ProcessPoolExecutor
from common import machine_seed, append_record, make_record


def integrate(args):
    worker_id, samples = args
    rng = random.Random(machine_seed(worker_id))
    inside = sum((x := rng.random()) * x + (y := rng.random()) * y <= 1.0
                 for _ in range(samples))
    u = resource.getrusage(resource.RUSAGE_SELF)
    return worker_id, inside, samples, os.getpid(), {
        "user_s": u.ru_utime, "system_s": u.ru_stime, "maxrss": u.ru_maxrss,
        "nvcsw": u.ru_nvcsw, "nivcsw": u.ru_nivcsw}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4, 8])
    ap.add_argument("--trials", type=int, default=3)
    ap.add_argument("--samples", type=int, default=2_000_000,
                    help="samples per worker; calibrate single-worker runtime to 180–210 s")
    ap.add_argument("--log", default="logs/task1.jsonl")
    a = ap.parse_args()
    base_s = None
    for p in a.workers:
        for trial in range(a.trials):
            t0 = time.perf_counter_ns()
            with ProcessPoolExecutor(max_workers=p) as pool:
                results = list(pool.map(integrate, [(i, a.samples) for i in range(p)]))
            elapsed = (time.perf_counter_ns() - t0) / 1e9
            digest = hashlib.sha256(repr(sorted(results)).encode()).hexdigest()
            base_s = base_s or elapsed
            rec = make_record("task1", p, trial, 0, elapsed, 0, digest,
                              worker_pids=[x[3] for x in results], worker_usage=[x[4] for x in results],
                              samples_per_worker=a.samples,
                              estimate=4 * sum(x[1] for x in results) / (p * a.samples),
                              baseline_s=base_s)
            rec["weak_efficiency"] = base_s / elapsed if elapsed else None
            append_record(a.log, rec)
            print(f"p={p} trial={trial} T={elapsed:.3f}s sha256={digest}", flush=True)


if __name__ == "__main__":
    main()
