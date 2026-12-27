"""CLI and graphical entry points."""
import argparse
import json
import time
from pathlib import Path
from . import __version__
from .monitor import Sampler, public_sample
from .benchmark import COLUMNS, compare, format_comparison


def main():
    parser=argparse.ArgumentParser(prog='proctact',description='Read-only local Windows process monitor and A/B comparison')
    parser.add_argument('--version',action='version',version=__version__)
    sub=parser.add_subparsers(dest='command')
    sub.add_parser('gui',help='Open desktop interface')
    m=sub.add_parser('monitor');m.add_argument('--target',required=True,help='Exact executable path');m.add_argument('--watch',action='append',default=[]);m.add_argument('--duration',type=float,default=30);m.add_argument('--interval',type=float,default=1.5);m.add_argument('--out',type=Path)
    c=sub.add_parser('compare');c.add_argument('before');c.add_argument('after');c.add_argument('--column',choices=COLUMNS,default=COLUMNS[0]);c.add_argument('--application');c.add_argument('--out',type=Path)
    args=parser.parse_args()
    if args.command in (None,'gui'):
        from .gui import run
        run();return
    try:
        if args.command=='compare':
            report=compare(args.before,args.after,args.column,args.application);print(format_comparison(report))
        else:
            if not (1<=args.duration<=3600 and .5<=args.interval<=60):parser.error('duration 1–3600 seconds; interval .5–60 seconds')
            sampler=Sampler();data=[];deadline=time.monotonic()+args.duration
            try:
                while True:
                    s=sampler.sample(args.target,args.watch);data.append(public_sample(s));print(f"{'ACTIVE' if s['target_running'] else 'WAITING'} | CPU {s['cpu_percent']:.1f}% | available RAM {s['memory_available_mib']:.0f} MiB",flush=True)
                    remaining=deadline-time.monotonic()
                    if remaining<=0:break
                    time.sleep(min(args.interval,remaining))
            except KeyboardInterrupt:pass
            report={'version':__version__,'mode':'read-only','samples':data}
        if args.out:args.out.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    except (OSError,ValueError) as e:parser.exit(2,f'ProcTact: {e}\n')

if __name__=='__main__':main()
