"""Typed, finite evidence for a synthetic transfer-station mass balance."""

from dataclasses import asdict, dataclass
from .fractal_conditional_v01 import digest, require

PROFILE = "pipeline_station_balance_v01"
SECONDS_PER_SAMPLE = 10
MAX_MILLI_VALUE = 10**9

# The observed alias alone is not an independence claim. This finite registry
# belongs to the synthetic instrument provider, outside a visitor's question.
FLOW_ORIGINS = {
    "bench-flowIn": "inlet-primary",
    "bench-flowOut": "outlet-primary",
    "bench-checkFlow": "outlet-check",
}
QUALITIES = ("current", "stale", "previous", "awaiting")
CHANNELS = {
    "flowIn": ("kg/s", ("bench-flowIn",)),
    "flowOut": ("kg/s", ("bench-flowOut",)),
    "checkFlow": ("kg/s", ("bench-flowOut", "bench-checkFlow")),
    "inventory": ("kg", ("bench-inventory",)),
    "portableOutlet": ("kg/s", ("lab-portable-outlet",)),
}


@dataclass(frozen=True)
class Reading:
    channel: str
    tick: int
    sequence: int
    acquired_at: int
    origin: str
    quality: str
    unit: str
    milli: int


@dataclass(frozen=True)
class Window:
    shift_id: str
    tick: int
    acquired_at: int
    previous_inventory: Reading
    inventory: Reading
    inlet: Reading
    outlet: Reading
    check: Reading
    amendment: str | None = None
    predecessor: str | None = None


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def validate_reading(reading, channel, tick, acquired_at):
    require(type(reading) is Reading and reading.channel == channel and reading.tick == tick
        and _integer(reading.tick, 1, 2**53-1) and _integer(reading.sequence, 0, tick)
        and reading.quality in QUALITIES and _integer(reading.acquired_at, 1, acquired_at)
        and _integer(reading.milli, 0, MAX_MILLI_VALUE), "station_reading")
    unit, origins = CHANNELS[channel]
    require(reading.unit == unit and reading.origin in origins, "station_instrument_identity")
    require((reading.sequence == tick) == (reading.quality == "current")
        and (reading.sequence == 0) == (reading.quality == "awaiting"), "station_sample_identity")


def validate_window(window):
    require(type(window) is Window and type(window.shift_id) is str and 0 < len(window.shift_id) <= 80
        and _integer(window.tick, 2, 2**53-1) and _integer(window.acquired_at, 1, 2**53-1), "station_window")
    require((window.amendment is None) == (window.predecessor is None), "station_lineage")
    if window.amendment is not None:
        require(type(window.amendment) is str and 0 < len(window.amendment) <= 80
            and type(window.predecessor) is str and len(window.predecessor) == 64
            and all(c in "0123456789abcdef" for c in window.predecessor), "station_lineage")
    for reading,channel,tick in (
        (window.previous_inventory, "inventory", window.tick-1),
        (window.inventory, "inventory", window.tick),
        (window.inlet, "flowIn", window.tick),
        (window.outlet, "flowOut", window.tick),
        (window.check, "checkFlow", window.tick),
    ):
        validate_reading(reading, channel, tick, window.acquired_at)
    require(window.previous_inventory.acquired_at <= window.inventory.acquired_at, "station_acquisition_order")


def window_digest(window):
    validate_window(window)
    return digest([PROFILE, asdict(window)])


def reading_current(reading):
    return reading.quality == "current" and reading.sequence == reading.tick


def independent_outlet_check(primary, check):
    return reading_current(primary) and reading_current(check) and (
        FLOW_ORIGINS[primary.origin], FLOW_ORIGINS[check.origin]) == (
        "outlet-primary", "outlet-check")


def storage_numerator(window):
    """Millikilograms over the model interval; do not round the derivative."""
    require(reading_current(window.previous_inventory) and reading_current(window.inventory), "station_inventory_held")
    return window.inventory.milli - window.previous_inventory.milli


def flow_numerator(window):
    """Millikilograms over the model interval, signed into the section."""
    require(reading_current(window.inlet) and reading_current(window.outlet), "station_flow_held")
    return SECONDS_PER_SAMPLE * (window.inlet.milli - window.outlet.milli)


def need_corroboration(window):
    if independent_outlet_check(window.outlet, window.check):
        return None
    return ("OUTLET_CHECK_HELD" if not reading_current(window.check)
        else "OUTLET_CHECK_SAME_UPSTREAM")


def conclusion(residual, corroborated):
    if abs(residual) <= 300 * SECONDS_PER_SAMPLE:
        return "WITHIN_SYNTHETIC_BALANCE_BAND"
    return "CORROBORATED_INTERVAL_IMBALANCE" if corroborated else "UNRESOLVED_INTERVAL_IMBALANCE"


def amendment(previous, following):
    """Authorize nothing. Check the exact observation-level predecessor relation."""
    validate_window(previous)
    validate_window(following)
    require(following.predecessor == window_digest(previous)
        and previous.amendment != following.amendment
        and (previous.shift_id, previous.tick) == (following.shift_id, following.tick)
        and previous.acquired_at < following.acquired_at, "station_amendment_predecessor")
    require((previous.previous_inventory, previous.inventory, previous.inlet) ==
        (following.previous_inventory, following.inventory, following.inlet), "station_unstable_contribution")
    before,after = previous.outlet,following.outlet
    require(before.milli != after.milli and
        (before.channel,before.tick,before.sequence,before.origin,before.unit,before.quality,
         before.acquired_at) == (after.channel,after.tick,after.sequence,after.origin,after.unit,after.quality,
         after.acquired_at), "station_invalid_calibration")
    if FLOW_ORIGINS[previous.check.origin] == FLOW_ORIGINS[before.origin]:
        require(FLOW_ORIGINS[following.check.origin] == FLOW_ORIGINS[after.origin]
            and following.check.milli-previous.check.milli == after.milli-before.milli
            and asdict(following.check) | {"milli": previous.check.milli} == asdict(previous.check),
            "station_shared_channel_calibration")
    else:
        require(previous.check == following.check, "station_unrelated_measurement_changed")


def validate_supplement(window, reading, *, at):
    """Only the independent bench instrument can satisfy this bounded request."""
    validate_reading(reading, "portableOutlet", window.tick, at)
    require(reading_current(reading) and reading.acquired_at > window.outlet.acquired_at,
        "station_supplement_not_subsequent")


def proposed_probe(window, observed_ref, observed):
    require(observed == dict(primary=asdict(window.outlet), check=asdict(window.check),
        unresolved=need_corroboration(window)) and observed["unresolved"] is not None,
        "station_probe_has_no_obligation")
    return dict(operation="independent_outlet_comparison", tick=window.tick,
        channel="portableOutlet", observes=observed_ref, need=observed["unresolved"])


def check_probe(window, observed_ref, observed, proposal):
    require(proposal == proposed_probe(window, observed_ref, observed),
        "station_probe_foreign_proposal")
