"""Private working-set stride benchmark for cache and memory contention."""
import argparse
import hashlib
import random
import time
import os
import resource
from array import array
from concurrent.futures import ProcessPoolExecutor
from common import machine_seed, append_record, make_record


def work(args):
    wid, count, passes = args
    rng = random.Random(machine_seed(wid))
    data = array('Q', (rng.getrandbits(32) for _ in range(count)))
    order = array('Q', range(count)); rng.shuffle(order)
    start = time.perf_counter_ns()
    checksum = 0
    for _ in range(passes):
        for i in order:
            data[i] = (data[i] + 1) & 0xffffffffffffffff
            checksum ^= data[i]
    elapsed = (time.perf_counter_ns() - start) / 1e9
    u = resource.getrusage(resource.RUSAGE_SELF)
    return wid, elapsed, checksum, hashlib.sha256(data.tobytes()).hexdigest(), os.getpid(), {
        "maxrss": u.ru_maxrss, "user_s": u.ru_utime, "system_s": u.ru_stime,
        "nvcsw": u.ru_nvcsw, "nivcsw": u.ru_nivcsw}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4, 8])
    ap.add_argument("--trials", type=int, default=2)
    ap.add_argument("--elements", type=int, default=1_000_000)
    ap.add_argument("--passes", type=int, default=40)
    ap.add_argument("--log", default="logs/task2.jsonl")
    a = ap.parse_args()
    for p in a.workers:
        for trial in range(a.trials):
            t0 = time.perf_counter_ns()
            with ProcessPoolExecutor(max_workers=p) as pool:
                result = list(pool.map(work, [(i, a.elements, a.passes) for i in range(p)]))
            elapsed = (time.perf_counter_ns() - t0) / 1e9
            digest = hashlib.sha256("".join(x[3] for x in result).encode()).hexdigest()
            append_record(a.log, make_record("task2", p, trial, 0, elapsed, 0, digest,
                worker_pids=[x[4] for x in result], worker_usage=[x[5] for x in result],
                elements_per_worker=a.elements, passes=a.passes,
                worker_times=[x[1] for x in result], checksum=sum(x[2] for x in result)))
            print(f"p={p} trial={trial} T={elapsed:.3f}s sha256={digest}", flush=True)


if __name__ == "__main__": main()
