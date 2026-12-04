"""Validate recorded telemetry and print a compact weak-scaling summary."""
import json
from pathlib import Path

FILES=[Path('logs')/f'task{i}.jsonl' for i in range(1,5)]
REQUIRED={'timestamp_ns','pid','worker_pids','workers','trial','setup_s','parallel_s',
          'reduce_s','wall_s','alpha','scaled_speedup','sha256','usage'}
PLAN={'task1':(3,{1,2,4,8}), 'task2':(2,{1,2,4,8}),
      'task3':(2,{1,2,4,8}), 'task4':(1,{1,2,4,8})}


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
                if row['workers'] not in PLAN[row['task']][1]:
                    raise SystemExit(f'{path}:{lineno}: unexpected worker count {row["workers"]}')
                if len(row['worker_pids']) < row['workers']:
                    raise SystemExit(f'{path}:{lineno}: worker PID telemetry is incomplete')
                rows.append(row)
    for task,(trials,worker_set) in PLAN.items():
        task_rows=[r for r in rows if r['task']==task]
        for p in worker_set:
            count=sum(r['workers']==p for r in task_rows)
            if count!=trials:
                raise SystemExit(f'{task}: expected {trials} trials at p={p}; found {count}')
    total=sum(r['wall_s'] for r in rows)
    if total<5700: raise SystemExit(f'Recorded runtime {total:.1f}s is below required 5700s (95 min).')
    task4=[r for r in rows if r.get('task')=='task4']
    if not task4 or any(not r.get('hashes_match') for r in task4):
        raise SystemExit('Task 4 IPC/SharedMemory hash mismatch or missing Task 4 entries.')
    print('Task   p  W(p)/W1    Tp(s)  alpha  Eweak  Sscaled')
    for task in PLAN:
        task_rows=[r for r in rows if r['task']==task]
        baseline=sum(r['wall_s'] for r in task_rows if r['workers']==1)/sum(r['workers']==1 for r in task_rows)
        for r in task_rows:
            p=r['workers']; eff=baseline/r['wall_s'] if r['wall_s'] else 0.0
            print(f"{task:5} {p:>2} {p:>8.2f} {r['wall_s']:>9.2f} {r['alpha']:>6.3f} "
                  f"{eff:>6.3f} {r['scaled_speedup']:>7.3f}")
    print(f'Total recorded execution: {total:.1f}s ({total/60:.1f} min)')


if __name__=='__main__': main()
