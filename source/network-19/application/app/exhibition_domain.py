"""Finite informational operations on observed station evidence. No grants or I/O."""
from .contracts import digest, require

TOPIC = 'station_shift_investigation_v02'
MODE = 'STATION_SHIFT_INVESTIGATION_V02'
RESULT = 'radik.station.shift_result.v02'
CHECKS = ('balance', 'pressure', 'temperature', 'vibration', 'reference')
CHANNELS = {
    'balance': ('flowIn', 'flowOut', 'inventory'),
    'outlet_check': ('checkFlow',),
    'outlet_measurement': ('flowOut', 'outletSpot'),
    'pressure': ('discharge', 'endPressure'),
    'temperature': ('fluidTemp', 'bearingTemp'),
    'vibration': ('vibA', 'vibB'),
    'p1_reference': ('vibA', 'vibCheck'),
    'reference': ('p2Flow', 'p2Vib'),
}


def selected(row, name):
    require(name in CHANNELS, 'station_shift_operation')
    values = {v['channel']: v for v in row['observations']}
    return [dict(values[ch], value_milli=int(values[ch]['value'] * 1000)) for ch in CHANNELS[name]]


def basis(window, name):
    last = window['rows'][-1]
    readings = selected(last, name)
    if name == 'balance':
        prior = next(v for v in window['rows'][-2]['observations'] if v['channel'] == 'inventory')
        readings.append(dict(prior, value_milli=int(prior['value'] * 1000)))
        if last['operational_context'].get('coverage_gap'):
            readings[-1]['quality']='previous'
    if name == 'balance' and window['schema'] == 'radik.station.observed_window.v02':
        readings.extend(selected(last, 'outlet_check'))
    return [dict(channel=v['channel'], unit=v['unit'], milli=v['value_milli'], quality=v['quality'],
                 origin=v['origin'], acquired_at=v['acquired_at'], sequence=v['sequence']) for v in readings]


def measure(name, readings):
    names = CHANNELS[name] + (('inventory',) if name == 'balance' else ())
    exhibition_balance = name == 'balance' and len(readings) == 5
    if exhibition_balance:
        names += ('checkFlow',)
    require(tuple(r['channel'] for r in readings) == names, 'station_scoped_readings')
    fresh = all(v['quality'] == 'current' for v in readings)
    result = dict(check=name, readings=readings, source_digest=digest(readings), status='INSUFFICIENT_COVERAGE',
                  value_milli=None, unit=None, scope='P2' if name == 'reference' else 'P1')
    if not fresh:
        return result
    vals = [r['milli'] for r in readings]
    if name == 'balance':
        result.update(status='INTERVAL_RESIDUAL', value_milli=10*(vals[0]-vals[1])-(vals[2]-vals[3]), unit='g per 10 s')
        if exhibition_balance and readings[1]['origin'] == readings[-1]['origin']:
            result.update(scope='Liquid section / outlet', status='SHARED_OUTLET_ORIGIN')
    elif name == 'outlet_measurement':
        require(readings[0]['origin'] != readings[1]['origin'], 'station_outlet_independent_source_required')
        result.update(scope='Outlet',status='INDEPENDENT_OUTLET_COMPARISON',
                      value_milli=vals[1]-vals[0],unit='0.001 kg/s')
    elif name in ('vibration', 'p1_reference'):
        independent = readings[0]['origin'] != readings[1]['origin']
        result.update(status='DISTINCT_P1_ORIGINS' if independent else 'SHARED_PHYSICAL_ORIGIN',
                      value_milli=abs(vals[0]-vals[1]), unit='0.001 mm/s')
    elif name == 'reference':
        result['status'] = 'P2_REFERENCE_ONLY'
    else:
        result.update(status='OBSERVED_DIFFERENCE', value_milli=vals[0]-vals[1],
                      unit='0.001 bar' if name == 'pressure' else '0.001 °C')
    return result


def followup(name, value):
    if name == 'vibration' and value['status'] == 'SHARED_PHYSICAL_ORIGIN':
        return 'p1_reference'
    if name == 'balance' and value['status'] == 'SHARED_OUTLET_ORIGIN':
        return 'outlet_measurement'
    return None


def plan(orchestrator, architect):
    requested = orchestrator['station_needs']
    checks = architect['station_checks']
    require(type(requested) is list and type(checks) is list
            and len(set(requested)) == len(requested) and len(set(checks)) == len(checks)
            and set(checks) <= set(requested) <= set(CHECKS), 'station_unrequested_investigation')
    return tuple(checks)


def summary(rows):
    return dict(checks=[dict(check=r['check'], status=r['status'], scope=r['scope'],
                             value_milli=r['value_milli'], unit=r['unit'], source_digest=r['source_digest']) for r in rows],
                conclusion='OPEN_FOR_DUTY_ENGINEER' if any(r['status'] in ('INSUFFICIENT_COVERAGE','SHARED_PHYSICAL_ORIGIN','SHARED_OUTLET_ORIGIN') for r in rows)
                else 'SCOPED_OBSERVATIONS_ONLY', limitations='Observations alone do not certify pump health or a fault location.')
