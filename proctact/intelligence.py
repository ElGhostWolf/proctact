"""Conservative adaptive policy, profile choice, and descriptive session summaries."""
from __future__ import annotations
from statistics import fmean
from .monitor import executable_key

class PressurePolicy:
    """Two consecutive samples of meaningful CPU contention before adjusting.
    Keep a qualified app until session end to avoid repeatedly changing priority.
    Thresholds are deliberately conservative and are not performance guarantees.
    """
    def __init__(self,min_app_cpu=2.0,system_threshold=60.0,target_threshold=1.0):
        self.min_app_cpu=min_app_cpu;self.system_threshold=system_threshold;self.target_threshold=target_threshold
        self.streaks={};self.qualified=set()
    def reset(self):self.streaks.clear();self.qualified.clear()
    def select(self,sample,paths):
        eligible={executable_key(p) for p in paths};self.qualified.intersection_update(eligible)
        if not sample.get('target_running'):
            self.reset();return []
        rows=sample.get('processes',[])
        target_cpu=sum(r.get('cpu_percent') or 0 for r in rows if r.get('target'))
        pressure=sample.get('cpu_percent',0)>=self.system_threshold or target_cpu>=self.target_threshold
        totals={}
        for r in rows:
            path=executable_key(r.get('path',''));cpu=r.get('cpu_percent')
            if path in eligible and cpu is not None:totals[path]=totals.get(path,0)+cpu
        for path in eligible:
            meets=pressure and totals.get(path,0)>=self.min_app_cpu
            self.streaks[path]=self.streaks.get(path,0)+1 if meets else 0
            if self.streaks[path]>=2:self.qualified.add(path)
        self.streaks={p:n for p,n in self.streaks.items() if p in eligible}
        return [p for p in paths if executable_key(p) in self.qualified]


def select_profile(current,profiles,running_paths):
    running={executable_key(p) for p in running_paths if p}
    if executable_key(current) in running:return current
    return next((p for p in profiles if executable_key(p) in running),current)


def session_summary(target,samples,events,elapsed,baseline=()):
    data=list(samples);count=len(data)
    avg=lambda key:round(fmean([s[key] for s in data if isinstance(s.get(key),(int,float))]),2) if any(isinstance(s.get(key),(int,float)) for s in data) else None
    names=sorted({name for s in data for name in s.get('verified_names',[])})
    before=list(baseline)
    baseline_cpu=[s['cpu_percent'] for s in before if isinstance(s.get('cpu_percent'),(int,float))]
    baseline_ram=[s['memory_available_mib'] for s in before if isinstance(s.get('memory_available_mib'),(int,float))]
    return {'target':target,'baseline_samples':len(before),'baseline_mean_cpu_percent':round(fmean(baseline_cpu),2) if baseline_cpu else None,'baseline_mean_available_ram_mib':round(fmean(baseline_ram),2) if baseline_ram else None,'duration_seconds':round(max(0,elapsed),1),'samples':count,'mean_system_cpu_percent':avg('cpu_percent'),
            'mean_available_ram_mib':avg('memory_available_mib'),'peak_verified_processes':max((s.get('verified_count',0) for s in data),default=0),
            'verified_app_names':names,'events':list(events),'note':'Descriptive session telemetry. This is not proof of increased FPS; compare matched PresentMon captures.'}
