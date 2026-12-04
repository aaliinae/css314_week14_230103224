"""Parallel deterministic record generation with centralized serial aggregation."""
import argparse
import hashlib
import random
import struct
import time
import os
import resource
from concurrent.futures import ProcessPoolExecutor
from common import machine_seed, append_record, make_record


def generate(args):
    wid, count = args
    rng = random.Random(machine_seed(wid))
    rows=[]
    for _ in range(count):
        key=rng.getrandbits(64); value=rng.getrandbits(32)
        digest=hashlib.sha256(struct.pack('QI',key,value)).digest()
        if digest[0] == 0:
            rows.append((key,value))
    u=resource.getrusage(resource.RUSAGE_SELF)
    return rows, os.getpid(), {"maxrss":u.ru_maxrss,"user_s":u.ru_utime,
        "system_s":u.ru_stime,"nvcsw":u.ru_nvcsw,"nivcsw":u.ru_nivcsw}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4, 8])
    ap.add_argument("--trials", type=int, default=2)
    ap.add_argument("--records", type=int, default=500_000,
                    help="records per worker; calibrate generation to about 150 s")
    ap.add_argument("--log", default="logs/task3.jsonl")
    a = ap.parse_args()
    for p in a.workers:
        for trial in range(a.trials):
            t0 = time.perf_counter_ns()
            with ProcessPoolExecutor(max_workers=p) as pool:
                generated = list(pool.map(generate, [(i, a.records) for i in range(p)]))
            t1 = time.perf_counter_ns()
            batches=[item[0] for item in generated]
            merged = sorted(row for batch in batches for row in batch)
            t2 = time.perf_counter_ns()
            hasher=hashlib.sha256()
            for key,value in merged:
                hasher.update(struct.pack('QI',key,value))
            digest=hasher.hexdigest()
            setup = 0.0; parallel = (t1-t0)/1e9; reduce = (t2-t1)/1e9
            append_record(a.log, make_record("task3", p, trial, setup, parallel,
                reduce, digest, records_per_worker=a.records,
                worker_pids=[item[1] for item in generated],worker_usage=[item[2] for item in generated]))
            print(f"p={p} trial={trial} parallel={parallel:.3f}s reduce={reduce:.3f}s sha256={digest}", flush=True)


if __name__ == "__main__": main()
