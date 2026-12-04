"""Shared telemetry helpers for the Gustafson weak-scaling lab."""
import hashlib
import json
import os
import platform
import resource
import time
import socket


def machine_seed(worker_id):
    try:
        login = os.getlogin()
    except OSError:
        login = os.environ.get("USER", "unknown")
    identity = f"{platform.node()}:{login}:{worker_id}"
    return int(hashlib.sha256(identity.encode()).hexdigest()[:16], 16)


def usage_snapshot():
    u = resource.getrusage(resource.RUSAGE_SELF)
    return {"user_s": u.ru_utime, "system_s": u.ru_stime,
            "maxrss": u.ru_maxrss, "inblock": u.ru_inblock,
            "oublock": u.ru_oublock, "nvcsw": u.ru_nvcsw,
            "nivcsw": u.ru_nivcsw}


def append_record(path, record):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())


def make_record(task, workers, trial, setup_s, parallel_s, reduce_s, digest, **extra):
    total = setup_s + parallel_s + reduce_s
    serial_fraction = (setup_s + reduce_s) / total if total else 0.0
    return {"task": task, "timestamp_ns": time.time_ns(), "hostname": socket.gethostname(),
            "pid": os.getpid(),
            "worker_pids": extra.pop("worker_pids", []), "workers": workers,
            "trial": trial, "setup_s": setup_s, "parallel_s": parallel_s,
            "reduce_s": reduce_s, "wall_s": total,
            "alpha": serial_fraction, "weak_efficiency": None,
            "scaled_speedup": workers - serial_fraction * (workers - 1),
            "sha256": digest, "usage": usage_snapshot(), **extra}
