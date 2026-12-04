"""Iso-work N-body benchmark comparing Queue IPC and SharedMemory exchange."""
import argparse
import hashlib
import math
import multiprocessing as mp
from multiprocessing import shared_memory
import struct
import os
import time
from common import append_record, make_record


def force_chunk(args):
    start, stop, points = args
    out = []
    for i in range(start, stop):
        x, y, z = points[i]; ax = ay = az = 0.0
        for j, (u, v, w) in enumerate(points):
            if i == j: continue
            dx=u-x; dy=v-y; dz=w-z
            inv=(dx*dx+dy*dy+dz*dz+1e-9) ** -1.5
            ax += dx*inv; ay += dy*inv; az += dz*inv
        out.append((ax, ay, az))
    return start, out, os.getpid()


def shared_worker(start, stop, src_name, dst_name, count, sync):
    source=shared_memory.SharedMemory(name=src_name)
    target=shared_memory.SharedMemory(name=dst_name)
    try:
        sync.wait()
        for i in range(start, stop):
            x,y,z=struct.unpack_from('ddd',source.buf,24*i)
            ax=ay=az=0.0
            for j in range(count):
                if i==j: continue
                u,v,w=struct.unpack_from('ddd',source.buf,24*j)
                dx=u-x; dy=v-y; dz=w-z
                inv=(dx*dx+dy*dy+dz*dz+1e-9)**-1.5
                ax+=dx*inv; ay+=dy*inv; az+=dz*inv
            struct.pack_into('ddd',target.buf,24*i,ax,ay,az)
    finally:
        source.close(); target.close()


def compute(points, p):
    n=len(points); bounds=[(n*i//p,n*(i+1)//p,points) for i in range(p)]
    with mp.Pool(p) as pool: result=pool.map(force_chunk,bounds)
    result.sort(); return [v for _,batch,_ in result for v in batch], [pid for _,_,pid in result]


def shared_compute(points, p):
    """Workers attach to shared coordinates and synchronize before reading."""
    n=len(points); payload=b''.join(struct.pack('ddd',*xyz) for xyz in points)
    src=shared_memory.SharedMemory(create=True,size=len(payload))
    dst=shared_memory.SharedMemory(create=True,size=n*24)
    barrier=mp.Barrier(p)
    try:
        src.buf[:len(payload)]=memoryview(payload)
        procs=[mp.Process(target=shared_worker,args=(n*i//p,n*(i+1)//p,src.name,dst.name,n,barrier))
               for i in range(p)]
        for proc in procs: proc.start()
        for proc in procs: proc.join()
        if any(proc.exitcode for proc in procs): raise RuntimeError('SharedMemory worker failed')
        return [struct.unpack_from('ddd',dst.buf,24*i) for i in range(n)], [p.pid for p in procs]
    finally:
        src.close(); src.unlink(); dst.close(); dst.unlink()


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--workers',type=int,nargs='+',default=[1,2,4,8])
    ap.add_argument('--trials',type=int,default=1)
    ap.add_argument('--particles',type=int,default=128)
    ap.add_argument('--steps',type=int,default=25)
    ap.add_argument('--log',default='logs/task4.jsonl')
    a=ap.parse_args()
    for p in a.workers:
      n=max(2,round(math.sqrt(p)*a.particles))
      for trial in range(a.trials):
        points=[(math.sin(i*1.1),math.cos(i*.7),math.sin(i*.3)) for i in range(n)]
        outputs=[]; timings={}; pids={}; reductions={}
        for mode,fn in [('queue',compute),('shared_memory',shared_compute)]:
          start=time.perf_counter_ns(); state=points; reduction_ns=0
          for _ in range(a.steps):
            accel,mode_pids=fn(state,p)
            pids[mode]=mode_pids
            reduce_start=time.perf_counter_ns()
            state=[(x+ax*1e-4,y+ay*1e-4,z+az*1e-4) for (x,y,z),(ax,ay,az) in zip(state,accel)]
            reduction_ns += time.perf_counter_ns()-reduce_start
          timings[mode]=(time.perf_counter_ns()-start)/1e9
          reductions[mode]=reduction_ns/1e9
          outputs.append(hashlib.sha256(repr(state).encode()).hexdigest())
        total=timings['queue']+timings['shared_memory']
        reduce_time=reductions['queue']+reductions['shared_memory']
        append_record(a.log,make_record('task4',p,trial,0,total-reduce_time,reduce_time,outputs[0],
          particles=n,steps=a.steps,queue_s=timings['queue'],shared_memory_s=timings['shared_memory'],
          worker_pids=sorted(set(pids['queue']+pids['shared_memory'])),
          shared_sha256=outputs[1],hashes_match=outputs[0]==outputs[1]))
        print(f"p={p} trial={trial} N={n} queue={timings['queue']:.3f}s shared={timings['shared_memory']:.3f}s hashes_match={outputs[0]==outputs[1]}",flush=True)


if __name__=='__main__': main()
