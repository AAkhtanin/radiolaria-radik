"""Closed fixed-point local measurements and finite diagnostic policy."""
import hashlib
import json

DOMAIN = 'LANDSLIDE_SENTINEL'
POLICY = dict(version='sentinel.policy.v01', calibration='calibration:sentinel:v01',
              rain_fast_mm_x1000=30000, normal_cadence_seconds=60, fast_cadence_seconds=15,
              critical_displacement_um=5000, critical_reserve_um=5000, max_local_age_seconds=10)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else canonical(value)).hexdigest()


def identity(kind, value):
    return 'sentinel:'+kind+':'+digest(value)


def measurement(value):
    require(type(value) is dict and set(value)=={'sensor', 'value', 'unit', 'scenario_tick', 'healthy', 'calibration'}, 'measurement_shape')
    require(value['sensor'] in ('rainfall', 'displacement', 'reserve','channel_level','vibration'), 'measurement_sensor')
    require(type(value['value']) is int and 0 <= value['value'] <= 10000000, 'measurement_missing_or_range')
    require(value['unit']=={'rainfall':'mm_x1000','channel_level':'synthetic_level_mm','vibration':'synthetic_intensity_milli'}.get(value['sensor'],'um'), 'measurement_units')
    require(type(value['scenario_tick']) is int and value['scenario_tick'] >= 0 and type(value['healthy']) is bool, 'measurement_time_health')
    require(type(value['calibration']) is str and value['calibration'].startswith('calibration:sentinel:'), 'measurement_calibration')
    return dict(value)


def observability(material):
    from .events_v01 import validate
    require(set(material)=={'records','tick','site','policy','purpose'},'observability_shape')
    require(material['purpose'] in ('local','channel'),'observability_purpose')
    policy=material['policy'];validate_policy(policy)
    channels=('displacement','reserve') if material['purpose']=='local' else ('channel_level','vibration')
    records=material['records'];[validate(v) for v in records]
    current=[v for v in records if v['channel'] in channels and v['status']=='HEALTHY' and v['site']==material['site']
        and v['calibration']==policy['calibration'] and 0<=material['tick']-v['observed_end']<=policy['max_local_age_seconds']]
    independent=len(current)==2 and len({v['channel'] for v in current})==2 and len({v['lineage'] for v in current})==2
    coincident=independent and max(v['observed_start'] for v in current)<=min(v['observed_end'] for v in current)
    limits=(policy['critical_displacement_um'],policy['critical_reserve_um']) if material['purpose']=='local' else (500,700)
    floor=coincident and all(next(v['value'] for v in current if v['channel']==ch)>=lim for ch,lim in zip(channels,limits))
    return dict(observability='ADEQUATE' if coincident else 'LIMITED' if current else 'INSUFFICIENT',hard_critical=bool(floor),
        source_ids=[v['observation_id'] for v in current],input_sha256=digest(material),policy=policy,purpose=material['purpose'])


def validate_policy(policy):
    require(type(policy) is dict and set(policy)==set(POLICY),'policy_closed_shape')
    require(type(policy['version']) is str and policy['version'].startswith('sentinel.policy.'),'policy_revision')
    require(type(policy['calibration']) is str and policy['calibration'].startswith('calibration:sentinel:'),'policy_calibration')
    require(all(type(policy[k]) is int and policy[k]>0 for k in POLICY if k not in ('version','calibration')),'policy_integer')
    require((policy['normal_cadence_seconds'],policy['fast_cadence_seconds'])==(60,15),'unsupported_cadence_policy')
    return policy
