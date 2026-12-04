# Gustafson weak-scaling practice lab

Python standard library only. Run from this directory on the target machine.
Each task appends one JSON object per completed trial to its `logs/taskN.jsonl`
file and flushes it to disk. Keep those files intact and commit each task's log
after the task finishes when working in a writable Git checkout.

## Run sequence

1. Calibrate `task1_mc.py --samples` so the one-worker trial takes 180–210 s.
   Then run all required trials: `python3 task1_mc.py --workers 1 2 4 8 --trials 3 --samples N`.
2. Calibrate `task2_membw.py --elements` for the specified per-worker working
   set. Run `python3 task2_membw.py --workers 1 2 4 8 --trials 2`.
3. Calibrate `task3_serial_dom.py --records` to about 150 s of parallel work.
   Run `python3 task3_serial_dom.py --workers 1 2 4 8 --trials 2`.
4. Run `python3 task4_nbody_weak.py --workers 1 2 4 8 --trials 1` and retain
   both IPC variant hashes in the log.
5. After the cumulative measured trial time is at least 5,700 seconds, run
   `python3 verify_gustafson.py | tee RESULTS.txt`.

Calibration trials are real work too; retain their logs. Do not edit timestamps
or synthesize records to meet the runtime gate. `--help` lists workload knobs
for adapting calibration to the host. Process-based tasks can be memory hungry;
reduce workload sizes if they exceed available RAM, then recalibrate against the
stated target durations.

## Scope and limits

The scripts record wall-clock timings, process resource usage, digests, and
task-specific measurements. The lab requires a real local execution history;
this source tree contains no benchmark results. The supplied environment also
mounted `.git` read-only, so Git initialization and commits must be done in a
writable checkout. The N-body comparison is a compact teaching implementation;
its SharedMemory mode publishes the coordinate state into a shared block before
computing and should be reviewed on the target platform if strict zero-copy
worker attachment and an explicit process barrier are required.
