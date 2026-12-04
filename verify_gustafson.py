"""Validate recorded telemetry and print a compact weak-scaling summary."""
import json
import os
from pathlib import Path

FILES=[Path('logs')/f'task{i}.jsonl' for i in range(1,5)]
REQUIRED={'timestamp_ns','pid','worker_pids','workers','trial','setup_s','parallel_s',
          'reduce_s','wall_s','alpha','scaled_speedup','sha256','usage'}


def main():
    rows=[]
    for path in FILES:
        if not path.exists(): raise SystemExit(f'Missing telemetry: {path}')
        with path.open(encoding='utf-8') as f:
            for lineno,line in enumerate(f,1):
                try: row=json.loads(line)
                except json.JSONDecodeError as e: raise SystemExit(f'{path}:{lineno}: invalid JSON: {e}')
                missing=REQUIRED-row.keys()
                if missing: raise SystemExit(f'{path}:{lineno}: missing {sorted(missing)}')
                if len(row['sha256'])!=64: raise SystemExit(f'{path}:{lineno}: invalid SHA-256')
                rows.append(row)
    total=sum(r['wall_s'] for r in rows)
    if total<5700: raise SystemExit(f'Recorded runtime {total:.1f}s is below required 5700s (95 min).')
    task4=[r for r in rows if r.get('task')=='task4']
    if not task4 or any(not r.get('hashes_match') for r in task4):
        raise SystemExit('Task 4 IPC/SharedMemory hash mismatch or missing Task 4 entries.')
    print('p workers  task  wall_s  alpha  weak_E  scaled_S')
    for r in rows:
        eff=r.get('weak_efficiency')
        print(f"{r['workers']:>1} {r['task']:>7} {r['wall_s']:>7.2f} {r['alpha']:>6.3f} "
              f"{eff if eff is not None else float('nan'):>6.3f} {r['scaled_speedup']:>8.3f}")
    print(f'Total recorded execution: {total:.1f}s ({total/60:.1f} min)')


if __name__=='__main__': main()
