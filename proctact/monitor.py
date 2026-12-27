"""Read-only per-process telemetry. No process handles are opened for modification."""
from __future__ import annotations
import os
import ntpath
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional
import psutil


def executable_key(path: str) -> str:
    """Compare Windows paths without requiring that the file exist."""
    if not path:
        return ''
    if os.name == 'nt' or ntpath.splitdrive(path)[0] or '\\' in path:
        return ntpath.normcase(ntpath.normpath(path))
    return os.path.normpath(path)


@dataclass(frozen=True)
class ProcessInfo:
    pid: int
    started: float
    name: str
    path: str
    cpu_seconds: float
    rss: int
    io_bytes: Optional[int]


class Sampler:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.previous = {}
        self.previous_time = None
        self.cores = psutil.cpu_count(logical=True) or 1
        psutil.cpu_percent(interval=None)

    @staticmethod
    def processes():
        records = []
        inaccessible = 0
        attrs = ['pid', 'create_time', 'name', 'exe', 'cpu_times', 'memory_info', 'io_counters']
        for proc in psutil.process_iter(attrs, ad_value=None):
            try:
                p = proc.info
                if p['create_time'] is None or not p['cpu_times'] or not p['memory_info']:
                    inaccessible += 1
                    continue
                io = p['io_counters']
                records.append(ProcessInfo(p['pid'], p['create_time'], p['name'] or 'unknown', p['exe'] or '',
                    p['cpu_times'].user + p['cpu_times'].system, p['memory_info'].rss,
                    io.read_bytes + io.write_bytes if io else None))
            except (psutil.Error, OSError, KeyError, AttributeError):
                inaccessible += 1
        return records, inaccessible

    def sample(self, target='', watched=()):
        records, inaccessible = self.processes()
        now = self.clock()
        elapsed = now - self.previous_time if self.previous_time is not None else 0
        watched_keys = {executable_key(p) for p in watched if p}
        key = executable_key(target)
        rows = []
        for proc in records:
            prior = self.previous.get((proc.pid, proc.started))
            cpu = io = None
            if prior and elapsed > 0:
                cpu = round(max(0, proc.cpu_seconds - prior.cpu_seconds) / elapsed / self.cores * 100, 2)
                if proc.io_bytes is not None and prior.io_bytes is not None and proc.io_bytes >= prior.io_bytes:
                    io = round((proc.io_bytes - prior.io_bytes) / elapsed / 1024, 1)
            path_key = executable_key(proc.path)
            rows.append({'pid': proc.pid, 'name': proc.name, 'path': proc.path,
                         'cpu_percent': cpu, 'rss_mib': round(proc.rss / 1048576, 1), 'io_kib_s': io,
                         'target': bool(key and path_key == key), 'watched': bool(path_key and path_key in watched_keys)})
        self.previous = {(p.pid, p.started): p for p in records}
        self.previous_time = now
        mem = psutil.virtual_memory()
        rows.sort(key=lambda r: (r['cpu_percent'] if r['cpu_percent'] is not None else -1, r['rss_mib']), reverse=True)
        return {'timestamp': datetime.now(timezone.utc).isoformat(), 'cpu_percent': psutil.cpu_percent(interval=None),
                'memory_available_mib': round(mem.available / 1048576, 1), 'memory_total_mib': round(mem.total / 1048576, 1),
                'target_running': any(r['target'] for r in rows), 'target_selected': bool(key),
                'skipped_processes': inaccessible, 'processes': rows}


def public_sample(sample, *, top=12):
    """Exclude full paths and PID values; preserve target and selected rows."""
    rows = sample['processes']
    keep = [r for i, r in enumerate(rows) if i < top or r['target'] or r['watched']]
    result = {k: v for k,v in sample.items() if k != 'processes'}
    result['processes'] = [{k:v for k,v in r.items() if k not in ('path','pid')} for r in keep]
    return result
