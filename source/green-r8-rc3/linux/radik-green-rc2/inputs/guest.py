"""Debian arm64 profile for the local Green Home and PURE Wasm rehearsal."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import subprocess
import sys
import tarfile
import venv

ARCHIVE_SHA = '71233d18563deaf126b7eaa76222087fe2ceaa9e2a050f8de92b90e8653bac77'
PYTHON = Path('/usr/local/bin/python3.14')
RUNTIME_FILES = {
    PYTHON: 'ec56d1819ec83e81bcf70aa5ada0ae92a2d9e4ad9a39b1813f6e486ac7fc42cd',
    Path('/usr/local/lib/libpython3.14.so.1.0'):
        '34918b921ba43524427304b02beacf8b758141609865ec2bd3e8e3579ed04484',
}
ROOT = Path('/tmp/green-local')
BUNDLE = ROOT / 'Radik Online Pizzeria/Mac_client'
CODE = BUNDLE / 'candidate'
PROJECT = BUNDLE / 'Green Station data'
INPUT = Path('/inputs')


def require(condition, code):
    if not condition:
        raise ValueError(code)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_runtime():
    require(sys.platform == 'linux' and platform.machine() == 'aarch64'
            and sys.version_info[:3] == (3, 14, 7) and os.getuid() != 0
            and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
            'linux_local_runtime_unsupported')
    require(Path('/proc/self/exe').resolve(strict=True) == PYTHON
            and Path(sys.executable) == PYTHON and Path(sys.base_prefix) == Path('/usr/local'),
            'linux_local_process_image')
    for path, pin in RUNTIME_FILES.items():
        require(path.resolve(strict=True) == path and path.stat().st_uid == 0 and sha(path) == pin,
                'linux_local_runtime_bytes_changed')


def verify_wheels(entry, build, root=ROOT):
    from config import pilot_dependencies, pilot_genesis
    from review.transport.dependency_surface import verify_wheel_surface

    manifest, _ = pilot_genesis.build_facts(build)
    source_profile = json.loads(entry['raw']('support/runtime_profile.json'))
    native_wheels = {}
    for line in (INPUT / 'linux-wheels.txt').read_text().splitlines():
        name, version, pin, url = line.split()
        native_wheels[name] = (version, pin, INPUT / 'wheels' / url.rsplit('/', 1)[1])

    locked = pilot_dependencies.locked_packages(build)
    require(set(native_wheels) == {'cffi', 'cryptography', 'rpds-py', 'wasmtime'},
            'linux_local_native_wheel_closure')
    rows = []
    for row in source_profile['wheels']:
        name = row['name']
        require(locked[name] == {field: row[field] for field in ('name', 'version', 'sha256')}
                and manifest['pins'][row['path']] == row['sha256'], 'linux_local_source_wheel_lock')
        if name in native_wheels:
            version, pin, path = native_wheels[name]
            require(row['version'] == version, 'linux_local_native_wheel_version')
        else:
            pin, path = row['sha256'], build.code_root / row['path']
            require(path.name.endswith('-none-any.whl'), 'linux_local_unexpected_wheel_platform')
        require(sha(path) == pin, 'linux_local_wheel_bytes_changed')
        rows.append(dict(path=str(path), sha256=pin))

    environment = root / 'wheel-environment'
    site = environment / 'lib/python3.14/site-packages'
    if not site.exists():
        venv.EnvBuilder(with_pip=False).create(environment)
        requirements = root / 'requirements.txt'
        requirements.write_text(''.join(f"{row['path']} --hash=sha256:{row['sha256']}\n" for row in rows))
        subprocess.run(
            [str(PYTHON), '-I', '-B', '-m', 'pip', '--isolated', '--disable-pip-version-check',
             'install', '--no-index', '--no-deps', '--no-compile', '--no-cache-dir',
             '--only-binary=:all:', '--prefix', str(environment), '--require-hashes', '-r', str(requirements)],
            env={'HOME': '/tmp', 'PATH': '/usr/bin:/bin', 'PIP_CONFIG_FILE': os.devnull},
            stdout=sys.stderr, check=True,
        )
    surface = verify_wheel_surface(environment, rows)
    if str(site) not in sys.path:
        sys.path.insert(0, str(site))
    return {Path(name).name: digest for name, digest in surface.items() if name.endswith('/_libwasmtime.so')}


def run_wasm(entry, build, libraries):
    from config import menu_cli, pilot_genesis
    menu_cli.install_native(build)
    from app import bank_tariff_exam, settlement_tariff
    from wasmtime import _ffi

    path = 'config/live_bank_fee_v02.wasm'
    raw = entry['raw'](path)
    digest = hashlib.sha256(raw).hexdigest()
    manifest, _ = pilot_genesis.build_facts(build)
    require(digest == settlement_tariff.MODULE == manifest['pins'][path], 'linux_local_wasm_source')
    module = bank_tariff_exam.ClosedIntegerModule(raw, source_format='wasm')
    gross = 1675
    returned, fuel = module.invoke(gross)
    expected = bank_tariff_exam.oracle(gross)
    require(returned == expected == 34, 'linux_local_wasm_result')
    library = Path(_ffi.dll._name).resolve(strict=True)
    require(library.parts[-3:] == ('wasmtime', 'linux-aarch64', '_libwasmtime.so')
            and sha(library) == libraries[library.name]
            and any(line.endswith(' ' + str(library)) for line in Path('/proc/self/maps').read_text().splitlines()),
            'linux_local_wasmtime_process_image')
    return dict(archive_sha256=ARCHIVE_SHA, source_build_sha256=build.identity,
                os='Debian ' + Path('/etc/debian_version').read_text().strip(),
                machine=platform.machine(), architecture=subprocess.check_output(
                    ['dpkg', '--print-architecture'], text=True).strip(),
                uid=os.getuid(), python=platform.python_version(), engine=module.tool,
                engine_library=str(library.relative_to(ROOT)), engine_sha256=sha(library),
                source=path, module_sha256=digest, export='transform', gross_minor=gross,
                returned=returned, expected=expected, fuel=fuel)


def offline_action(_value):
    raise ValueError('linux_local_model_session_unavailable')


def prepare_release(root):
    archive_path = INPUT / 'green.tar.gz'
    with archive_path.open('rb') as stream:
        require(hashlib.file_digest(stream, 'sha256').hexdigest() == ARCHIVE_SHA,
                'linux_local_archive_changed')
        stream.seek(0)
        code = root / 'Radik Online Pizzeria/Mac_client/candidate'
        if not code.exists():
            root.mkdir(mode=0o700, exist_ok=True)
            with tarfile.open(fileobj=stream, mode='r:gz') as archive:
                archive.extractall(root, filter='data')
    entry = runpy.run_path(str(code / 'config/pilot_cli.py'))
    build = entry['admit_sources']()
    return entry, build


def browser(entry, build, project, stop_path, setup_workspace=offline_action, start_live=offline_action):
    from app.pilot_airfare_example import SOURCES
    from app.pilot_browser import run_browser
    from config import portable_pizzeria
    names = ('index.html', 'cockpit.css', 'cockpit.js', 'station_plant.js',
             'station_capture.js', 'station_desk.js', 'station_overview.js',
             'station_recording.json', 'exhibition_view.js')
    assets = {name: entry['raw']('support/browser/' + name) for name in names}
    sheets = {name: entry['raw'](name) for name in SOURCES}
    manifest = json.loads(build.manifest_bytes)
    for path, body in {**sheets, **{'support/browser/' + key: value for key, value in assets.items()}}.items():
        require(hashlib.sha256(body).hexdigest() == manifest['pins'][path], 'pilot_browser_asset_pin')
    assets['station_capture.js'] = assets['exhibition_view.js']
    project.mkdir(mode=0o700, exist_ok=True)
    expires = int((datetime.now(timezone.utc) + timedelta(days=14)).timestamp())
    return run_browser(project, [], assets, sheets, expires, 9, setup_workspace, start_live,
                       open_browser=False, exhibition=True, build_id=build.identity,
                       approved_build=build, owner_stop=stop_path,
                       pizzeria=portable_pizzeria.Pizzeria(build, project))


def main():
    os.umask(0o077)
    verify_runtime()
    entry, build = prepare_release(ROOT)
    libraries = verify_wheels(entry, build)
    facts = run_wasm(entry, build, libraries)
    (ROOT / 'wasm.json').write_text(json.dumps(facts, indent=2, sort_keys=True) + '\n')
    return browser(entry, build, PROJECT, ROOT / 'owner-stop')


if __name__ == '__main__':
    raise SystemExit(main())
