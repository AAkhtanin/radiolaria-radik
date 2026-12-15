"""Bank-side exhaustive examination within the closed integer PURE profile."""

from dataclasses import dataclass
import hashlib
import importlib.metadata
import json

from hedgehog import wasm_pure_worker_v01 as kernel_worker

PROFILE = 'radik.bank.merchant_fee_i32.v01'
TERMS = 'radik.bank.training_merchant_fee.v01'
MIN_GROSS = 1
MAX_GROSS = 8000
FUEL_PER_INVOCATION = 1024
SOURCE_LIMIT = 4096
EXAMPLES = (6700, 1675)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def contract(rate_bps=200):
    """Produce the closed execution and tariff contract from reviewed settings."""
    return dict(profile=PROFILE, terms=TERMS, effect_kind='PURE', currency='GAME_EUR',
                export='transform', parameter='gross_minor:i32', result='fee_minor:i32',
                gross_limits=[MIN_GROSS, MAX_GROSS], fee_rate_bps=rate_bps, rounding='HALF_UP',
                minimum_fee_minor=10, maximum_fee_minor=50, fee_cannot_exceed_gross=True,
                source_limit_bytes=SOURCE_LIMIT, fuel_per_invocation=FUEL_PER_INVOCATION,
                exam_invocations=MAX_GROSS, native_wall_limit_seconds=kernel_worker.MAX_WALL,
                engine=kernel_worker.pure_engine_configuration_v01())


def gross(value):
    require(type(value) is int and MIN_GROSS <= value <= MAX_GROSS, 'bank_tariff_gross_domain')
    return value


def oracle(gross_minor,rate_bps=200):
    """Examiner-only integer specification. Never included in author material."""
    minor = gross(gross_minor)
    quotient, remainder = divmod(minor * rate_bps, 10_000)
    rounded = quotient + (remainder >= 5000)
    return min(minor, min(50, max(10, rounded)))


@dataclass(frozen=True)
class ExamResult:
    source_sha256: str
    contract_sha256: str
    wasm: bytes
    cases: int
    outputs_sha256: str
    mismatches: int
    first_mismatch: tuple | None
    named_trials: tuple
    measured_fuel: int
    peak_call_fuel: int
    tool: str

    @property
    def admitted(self):
        return self.cases == MAX_GROSS and not self.mismatches

    def receipt(self):
        return dict(profile=PROFILE, terms=TERMS, source_sha256=self.source_sha256,
                    contract_sha256=self.contract_sha256, module_sha256=sha(self.wasm), cases=self.cases,
                    outputs_sha256=self.outputs_sha256, mismatches=self.mismatches,
                    first_mismatch=self.first_mismatch, named_trials=self.named_trials,
                    measured_fuel=self.measured_fuel, peak_call_fuel=self.peak_call_fuel,
                    tool=self.tool, status='EXAM_PASSED' if self.admitted else 'EXAM_REFUSED',
                    failure=None if self.admitted else 'bank_tariff_oracle_mismatch',
                    business_effects=0)


@dataclass(frozen=True, init=False)
class ClosedIntegerModule:
    """The pinned engine and native closed-Wasm validator also govern this profile."""

    wasm: bytes
    tool: str
    _engine: object
    _module: object
    _limits: tuple
    _wasmtime: object

    def __init__(self, raw, *, source_format):
        require(type(raw) is bytes and 0 < len(raw) <= SOURCE_LIMIT, 'bank_tariff_source_bytes')
        require(source_format in ('wat', 'wasm'), 'bank_tariff_source_format')
        import wasmtime

        config = kernel_worker.pure_engine_configuration_v01()
        tool_version = importlib.metadata.version('wasmtime')
        require(tool_version == config['engine'], 'bank_tariff_engine_pin')
        try:
            wasm = bytes(wasmtime.wat2wasm(raw.decode('ascii'))) if source_format == 'wat' else raw
        except (UnicodeError, wasmtime.WasmtimeError) as error:
            raise ValueError('bank_tariff_wat_compile_refused') from error
        kernel_worker.validate_closed_pure_wasm_v01(wasm)
        engine_config = wasmtime.Config()
        for feature in config['disabled_features']:
            setattr(engine_config, feature, False)
        engine_config.consume_fuel = True
        engine = wasmtime.Engine(engine_config)
        module = wasmtime.Module(engine, wasm)
        require(not module.imports, 'bank_tariff_module_import')
        for key, value in dict(wasm=wasm, tool='wasmtime '+tool_version, _engine=engine,
                               _module=module, _limits=tuple(sorted(config['limits'].items())),
                               _wasmtime=wasmtime).items():
            object.__setattr__(self, key, value)

    def invoke(self, gross_minor):
        value = gross(gross_minor)
        with self._wasmtime.Store(self._engine) as store:
            store.set_limits(**dict(self._limits))
            store.set_fuel(FUEL_PER_INVOCATION)
            instance = self._wasmtime.Instance(store, self._module, [])
            try:
                output = instance.exports(store)['transform'](store, value)
            except self._wasmtime.Trap as error:
                raise ValueError('bank_tariff_guest_trap') from error
            require(type(output) is int and 0 <= output <= value, 'bank_tariff_guest_fee_domain')
            return output, FUEL_PER_INVOCATION - store.get_fuel()


def examine(raw):
    guest = ClosedIntegerModule(raw, source_format='wat')
    digest = hashlib.sha256()
    total_fuel, peak_fuel, mismatches, first = 0, 0, 0, None
    named = []
    cases = (1, 9, 10, 11, 524, 525, 1674, 1675, 1676, 2474, 2475, 6700, 8000)
    for value in range(MIN_GROSS, MAX_GROSS + 1):
        actual, fuel = guest.invoke(value)
        expected = oracle(value)
        digest.update(canonical([value, actual, fuel]) + b'\n')
        total_fuel += fuel
        peak_fuel = max(peak_fuel, fuel)
        if actual != expected:
            mismatches += 1
            if first is None:
                first = (value, actual, expected)
        if value in cases:
            named.append((value, actual, expected))
    return ExamResult(sha(raw), sha(canonical(contract())), guest.wasm, MAX_GROSS,
                      digest.hexdigest(), mismatches, first, tuple(named), total_fuel, peak_fuel, guest.tool)
