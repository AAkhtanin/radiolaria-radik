"""Private instructor schedule; only the plant's subsequent measurements enter investigations."""
import hashlib

PROFILE = 'radik.exhibition.8h.v01'
SLOT_WINDOWS = 180  # Ten seconds per sample at 1x.
EPISODES = (
    ('low_supply','pressure_rise'), ('held_inlet',), ('pump_condition',), ('drive_unavailable',),
    ('section_fill','outlet_restriction'), ('mass_deficit',), ('stale_outlet',),
    ('outlet_demand','liquid_warming'), ('outlet_bias','shared_meter'), ('pressure_rise',),
    ('shared_vibration',), ('site_alarm',), ('liquid_warming',), ('mass_deficit','spot_unavailable'),
    ('shared_vibration','pump_condition'), ('shared_meter','stale_outlet','held_inlet'),
)


def _digest(seed, purpose):
    return hashlib.sha256(f'{PROFILE}/{seed}/{purpose}'.encode()).digest()


def scheduled(state, tick):
    """Advance exactly one acquired, enabled window. State commits with its observation."""
    elapsed = state.get('eight_hour_elapsed', 0)
    if elapsed >= SLOT_WINDOWS * len(EPISODES):
        return None
    state['eight_hour_elapsed'] = elapsed + 1
    slot, within = divmod(elapsed, SLOT_WINDOWS)
    seed = state['seed']
    timing = _digest(seed, f'slot/{slot}')
    # Reserve a normal interval on both sides, including the very first observation baseline.
    if within != 18 + int.from_bytes(timing[:2], 'big') % 100:
        return None
    order = sorted(range(len(EPISODES)), key=lambda i: (_digest(seed, f'order/{i}'), i))
    controls = EPISODES[order[slot]]
    duration = 12 + timing[2] % 18
    end = tick + duration - 1
    for name in controls:
        state['until'][name] = max(end, state['until'].get(name, 0))
    return dict(profile=PROFILE, slot=slot+1, controls=controls, first_window=tick,
                last_window=end, acquired_profile_windows=elapsed+1)
