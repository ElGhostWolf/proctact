"""Read-only RAM/CPU pressure and bounded Smart presets."""
from dataclasses import dataclass
import math

PRESETS = {
    'conservative': {'min_app_cpu':4., 'system_threshold':75., 'target_threshold':2., 'ram_alert':90.},
    'balanced': {'min_app_cpu':2., 'system_threshold':60., 'target_threshold':1., 'ram_alert':85.},
    'aggressive': {'min_app_cpu':1., 'system_threshold':45., 'target_threshold':0.5, 'ram_alert':80.},
}
BOUNDS={'min_app_cpu':(0.1,100.), 'system_threshold':(10.,100.),'target_threshold':(0.1,100.),'ram_alert':(50.,99.)}

def thresholds(preset='balanced', custom=None):
    base=dict(PRESETS.get(preset,PRESETS['balanced']))
    if preset=='custom':
        for key,value in (custom if isinstance(custom,dict) else {}).items():
            if key not in BOUNDS:continue
            try:v=float(value)
            except (ValueError,TypeError):continue
            lo,hi=BOUNDS[key]
            if math.isfinite(v) and lo<=v<=hi:base[key]=v
    return base

def memory_fields(available_bytes,total_bytes):
    a=max(0,int(available_bytes));t=max(0,int(total_bytes));a=min(a,t)
    return {'memory_available_mib': round(a/1048576,1), 'memory_total_mib': round(t/1048576,1),
            'memory_used_percent': round((t-a)*100/t,1) if t else None}

@dataclass(frozen=True)
class Pressure:
    available_mib: float
    used_percent: float|None
    cpu_percent: float
    high_ram: bool
    top_ram: tuple
    top_cpu: tuple

def pressure(sample, limit=8, ram_alert=85.):
    pct=sample.get('memory_used_percent')
    available=sample.get('memory_available_mib',0)
    total=sample.get('memory_total_mib',0)
    if pct is None and total:pct=round(max(0,min(100,(total-available)*100/total)),1)
    rows=tuple(sample.get('processes',()))
    ram=tuple(sorted(rows,key=lambda r:r.get('rss_mib') or 0,reverse=True)[:limit])
    cpu=tuple(sorted((r for r in rows if r.get('cpu_percent') is not None),key=lambda r:r['cpu_percent'],reverse=True)[:limit])
    return Pressure(available,pct,sample.get('cpu_percent',0),pct is not None and pct>=ram_alert,ram,cpu)
