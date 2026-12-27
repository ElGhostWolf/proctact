"""Offline comparison of explicitly matched PresentMon frame-time CSVs."""
from __future__ import annotations
import csv
import math
import statistics
from pathlib import Path

COLUMNS = ('MsBetweenPresents', 'MsBetweenDisplayChange')


def summarize(path, column=COLUMNS[0], application=None):
    if column not in COLUMNS:
        raise ValueError('Unsupported frame-time column')
    values = []
    groups = set()
    skipped = 0
    with Path(path).open('r', encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or column not in reader.fieldnames:
            raise ValueError(f'CSV must contain {column}; choose matching measurement columns.')
        if application and 'Application' not in reader.fieldnames:
            raise ValueError('Cannot filter by application: Application column missing.')
        for row in reader:
            if application and (row.get('Application') or '').casefold() != application.casefold():
                continue
            try:
                value = float(row[column])
                if not math.isfinite(value) or value <= 0:
                    raise ValueError('invalid duration')
            except (ValueError, TypeError, KeyError):
                skipped += 1
                continue
            groups.add(tuple((row.get(k) or '').casefold() for k in ('Application','ProcessID','SwapChainAddress')))
            values.append(value)
    if len(groups) > 1:
        raise ValueError('Multiple application/process/swap-chain groups in CSV. Export a single group per run.')
    if not values or len(values) < 100:
        raise ValueError('At least 100 valid frame-time samples required per run.')
    ordered = sorted(values)
    slow_count = max(1, math.ceil(len(values) * .01))
    mean = statistics.fmean(values)
    group = next(iter(groups))
    return {'file': Path(path).name, 'application': group[0] or None,
            'valid_frames': len(values), 'skipped_rows': skipped, 'measured_seconds': round(sum(values)/1000, 2),
            'average_fps': round(1000/mean, 2), 'one_percent_low_fps': round(1000/statistics.fmean(ordered[-slow_count:]), 2),
            'p99_ms': round(ordered[math.ceil(len(values)*.99)-1], 2), 'frames_over_50ms': sum(v > 50 for v in values),
            'over_50ms_percent': round(100*sum(v > 50 for v in values)/len(values), 2)}


def compare(before, after, column=COLUMNS[0], application=None):
    a = summarize(before, column, application)
    b = summarize(after, column, application)
    if a['application'] != b['application']:
        raise ValueError('Applications differ. Use captures of the same executable.')
    metrics = ('average_fps', 'one_percent_low_fps', 'p99_ms', 'over_50ms_percent')
    delta = {k: round(b[k] - a[k], 2) for k in metrics}
    warnings = ['One A/B pair is descriptive, not proof of causation. Repeat matched runs with identical scene, settings, frame generation and power state.',
                'FPS is derived from the selected PresentMon timing column; it is not guaranteed to be native/rendered FPS.']
    if abs(a['measured_seconds']-b['measured_seconds']) > max(a['measured_seconds'],b['measured_seconds'])*.1:
        warnings.append('Capture durations differ by more than 10%; use matching durations.')
    if min(a['measured_seconds'],b['measured_seconds']) < 30:
        warnings.append('Runs are short: use at least 30 seconds of comparable gameplay for useful observations.')
    if a['skipped_rows'] or b['skipped_rows']:
        warnings.append('Invalid or unavailable timing rows were omitted; inspect the skipped counts.')
    return {'frame_time_column': column, 'before': a, 'after': b, 'delta_after_minus_before': delta,
            'unchanged_at_report_precision': all(v==0 for v in delta.values()), 'warnings': warnings}


def format_comparison(report):
    from .i18n import L
    lines = [L('ProcTact | Comparación A/B','ProcTact | A/B benchmark'), f"{L('Tiempo entre cuadros','Timing')}: {report['frame_time_column']}", '', L('Métrica                   Antes      Después        Delta','Metric                    Before        After        Delta')]
    for k,label in [('average_fps',L('FPS promedio','Average FPS')),('one_percent_low_fps','1% low FPS'),('p99_ms',L('P99 cuadro ms','P99 frame ms')),('over_50ms_percent',L('Cuadros >50 ms (%)','Frames >50 ms (%)'))]:
        lines.append(f'{label:24} {report["before"][k]:10.2f} {report["after"][k]:12.2f} {report["delta_after_minus_before"][k]:+12.2f}')
    lines.extend(['',f"{L('Cuadros','Frames')}: {report['before']['valid_frames']} / {report['after']['valid_frames']}", f"{L('Duración (s)','Duration (s)')}: {report['before']['measured_seconds']} / {report['after']['measured_seconds']}"])
    if report['unchanged_at_report_precision']:lines.append(L('Sin diferencia a la precisión del informe.','No difference at report precision.'))
    translations={
      'One A/B pair is descriptive, not proof of causation. Repeat matched runs with identical scene, settings, frame generation and power state.':'Una pareja A/B es descriptiva, no demuestra causalidad. Repite con la misma escena, ajustes, generación de cuadros y estado de energía.',
      'FPS is derived from the selected PresentMon timing column; it is not guaranteed to be native/rendered FPS.':'Los FPS se derivan de la columna de tiempos seleccionada de PresentMon; no necesariamente son FPS nativos/renderizados.',
      'Capture durations differ by more than 10%; use matching durations.':'Las duraciones difieren más de 10%; usa duraciones comparables.',
      'Runs are short: use at least 30 seconds of comparable gameplay for useful observations.':'Las capturas son cortas: usa al menos 30 segundos de juego comparable.',
      'Invalid or unavailable timing rows were omitted; inspect the skipped counts.':'Se omitieron filas de tiempos inválidos o ausentes; revisa cuántas se omitieron.'}
    return '\n'.join(lines+['']+[L(translations.get(w,w),w) for w in report['warnings']])


def localized_error(error):
    from .i18n import L
    message=str(error)
    if message.startswith('CSV must contain '):return L('Los CSV deben contener la columna de tiempo seleccionada y usar la misma medición.',message)
    mapping={
      'Unsupported frame-time column':'Columna de tiempo de cuadro no admitida.',
      'Cannot filter by application: Application column missing.':'No se puede filtrar: falta la columna Application.',
      'Multiple application/process/swap-chain groups in CSV. Export a single group per run.':'Hay varios grupos de aplicación/proceso/swap chain. Exporta un solo grupo por captura.',
      'At least 100 valid frame-time samples required per run.':'Se necesitan al menos 100 muestras válidas por captura.',
      'Applications differ. Use captures of the same executable.':'Las aplicaciones son distintas. Usa capturas del mismo ejecutable.'}
    return L(mapping.get(message,message),message)
