#!/usr/bin/env python3
"""Interleave independent Quartz processes in exact presentation order. No shared drawing state."""
import argparse,csv,subprocess,sys,tempfile,time
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('scale',type=int,choices=[1,2,4])
    p.add_argument('first',type=int)
    p.add_argument('count',type=int)
    p.add_argument('workers',type=int,choices=range(1,15))
    p.add_argument('audit',type=Path)
    p.add_argument('--portrait',action='store_true')
    a=p.parse_args()
    if a.count<1 or a.first<0 or a.first+a.count>11023 or (a.scale==4 and a.portrait):
        p.error('Invalid range or size')
    w,h=(2160,904) if a.portrait else (3840,1608)
    size=w*h*4*a.scale*a.scale
    binary=Path(__file__).resolve().parent/'svg_worker'
    workers=min(a.workers,a.count)
    start=time.monotonic()
    processes=[]
    with tempfile.TemporaryDirectory(dir=a.audit.parent,prefix='drawing-') as scratch:
        tables=[Path(scratch)/f'{k}.csv' for k in range(workers)]
        try:
            for i,table in enumerate(tables):
                count=len(range(i,a.count,workers))
                args=[binary,a.folder,str(a.scale),str(a.first+i),str(count),str(workers),table]
                if a.portrait: args.append('--portrait')
                processes.append(subprocess.Popen(args,stdout=subprocess.PIPE))
            dest=sys.stdout.buffer
            for i in range(a.count):
                stream=processes[i%workers].stdout
                left=size
                while left:
                    buf=stream.read(min(1024*1024,left))
                    if not buf: raise RuntimeError(f'Truncated drawing {a.first+i:05d}')
                    dest.write(buf)
                    left-=len(buf)
                if i==9 or (i+1)%100==0 or i+1==a.count:
                    elapsed=time.monotonic()-start
                    print(f'Rendered {i+1}/{a.count}  {elapsed:.1f}s  {(i+1)/elapsed:.3f} fps',file=sys.stderr,flush=True)
            dest.flush()
            for proc in processes:
                if proc.stdout.read(1) or proc.wait(): raise RuntimeError('Drawing subprocess failed')
            rows=[]
            for table in tables:
                with table.open() as file: rows.extend(csv.DictReader(file))
            rows.sort(key=lambda row:int(row['frame']))
            if [int(row['frame']) for row in rows]!=list(range(a.first,a.first+a.count)):
                raise ValueError('Incorrect output order')
            with a.audit.open('w',newline='') as file:
                writer=csv.DictWriter(file,fieldnames=list(rows[0]),lineterminator='\n')
                writer.writeheader()
                writer.writerows(rows)
        finally:
            for proc in processes:
                proc.stdout.close()
                if proc.poll() is None: proc.terminate()
                proc.wait()

if __name__=='__main__': main()
