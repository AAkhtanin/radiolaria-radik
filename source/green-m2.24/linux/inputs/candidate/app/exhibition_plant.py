"""Local training instruments. The capture contains only acquired readings and operating records."""
import math
from .pilot_station_evidence import EXHIBIT_CHANNELS, EXHIBIT_UNITS

OVERLAYS = ('pressure_rise','liquid_warming','pump_condition','stale_outlet','shared_vibration')
ZONES = ('low_supply','held_inlet','drive_unavailable','section_fill','mass_deficit',
         'outlet_restriction','outlet_demand','outlet_bias','shared_meter','spot_unavailable','site_alarm')
CATALOG = OVERLAYS + ZONES


def sample(state, tick, utc):
    active = {key for key, end in state['until'].items() if tick <= end}
    old = state['previous']
    prior = {v['channel']: v for v in old['observations']} if old else {}
    wave = math.sin(tick / 7)
    idle = state['controller'] == 'WAITING_OPERATOR'
    running = not idle and 'drive_unavailable' not in active
    inlet = (1.9 if 'low_supply' in active else 3.2) if running else 0
    outlet = max(0, inlet - .32 * ('section_fill' in active) - .18 * ('outlet_restriction' in active)
                 + .16 * ('outlet_demand' in active)) if running else 0
    deficit = .48 if 'mass_deficit' in active and running else 0
    inventory = max(0, min(990000,state['inventory'] + 10*(inlet-outlet-deficit)))
    condition = int('pump_condition' in active and running)
    pressure, temperature = (adjustment(state, key, tick) for key in ('pressure','temperature'))
    pressure += .65 * ('pressure_rise' in active)
    temperature += 3.4 * ('liquid_warming' in active)
    values = dict(suction=1.36-.37*('low_supply' in active), discharge=(3.54 if running else 1.42)+pressure,
        endPressure=(3.18 if running else 1.38)+pressure-.36*('outlet_restriction' in active),
        flowIn=inlet, flowOut=outlet+.5*('outlet_bias' in active), checkFlow=outlet, inventory=inventory,
        speed=1460 if running else 0, power=(2.8+.65*condition) if running else 0, bearingTemp=39+3.1*condition,
        vibA=(1.75+1.35*condition) if running else .05, vibB=(1.78+1.35*condition) if running else .05,
        vibCheck=(1.76+1.35*condition) if running else .05, fluidTemp=32+temperature,
        p2Flow=2.65+.01*wave,p2Vib=.88+.01*wave,driveCommand=int(not idle),driveState=int(running),
        siteAlarm=int('site_alarm' in active),outletSpot=outlet)
    observations = []
    for key in EXHIBIT_CHANNELS:
        sample = dict(channel=key,unit=EXHIBIT_UNITS[key],value=round(values[key],3),sequence=tick,
                      origin='bench-'+key,quality='current',acquired_at=utc)
        shared = {'vibB': ('shared_vibration','vibA'), 'checkFlow': ('shared_meter','flowOut')}.get(key)
        if shared and shared[0] in active:
            sample.update(value=round(values[shared[1]],3), origin='bench-'+shared[1])
        held = {'flowIn':'held_inlet','endPressure':'stale_outlet','outletSpot':'spot_unavailable'}.get(key)
        if held in active:
            prior_reading = prior.get(key)
            if prior_reading and prior_reading['sequence']:
                sample = dict(prior_reading, quality='stale')
            else:
                sample.update(sequence=0, acquired_at=None, quality='awaiting')
        observations.append(sample)
    return dict(tick=tick,scenario_seconds=10*tick,acquired_at=utc,
        operational_context=dict(operating_record='scheduled load transition' if 'section_fill' in active else 'steady load requested',
                                 inventory_window_seconds=10), observations=observations)


def adjustment(state, key, tick):
    initial,target,start,steps = state['targets'][key]
    return initial + (target-initial)*max(0,min(1,(tick-start+1)/steps))

