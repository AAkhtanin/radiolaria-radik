"""Portable pinned CPython/wheel verification and user-local offline bootstrap.

No setup, network, APP import or credential access occurs at import. The kit
provides independently admitted source/support and a pinned arm64 CPython.
The wheel environment is built offline at the installation location.
"""
import hashlib
from importlib.machinery import BuiltinImporter
import json
import os
from pathlib import Path
import platform
import stat
import subprocess
import sys
import venv

from config import pilot_genesis as g

PROFILE = 'support/runtime_profile.json'
ENVIRONMENT = '.venv-pilot'
RUNTIME = 'support/cpython'


def profile(build):
    manifest, _review = g.build_facts(build)
    raw = g.read(build.code_root, PROFILE, 2*1024*1024)
    g.require(manifest['pins'].get(PROFILE) == g.digest(raw), 'pilot_runtime_profile_changed')
    value = json.loads(raw)
    g.require(type(value) is dict and set(value) == {'schema','python_version','machine',
        'tested_macos','base_launcher_ref','runtime_files','wheels','ensurepip_ref'}
        and value['schema'] == 'radik.mac_pilot.runtime_profile.v02'
        and value['python_version'] == [3,14,5] and value['machine'] == 'arm64'
        and type(value['runtime_files']) is dict and 1 <= len(value['runtime_files']) <= 4096
        and type(value['wheels']) is list and len(value['wheels']) == 11,
        'pilot_runtime_profile')
    return value


def platform_bytes(root,reference):
    """Finite read-only platform realm, allowing trusted root-owned runtimes."""
    g.require(type(reference) is dict and set(reference) == {'path','sha256','size_bytes'},
        'pilot_platform_reference')
    names=g._parts(reference['path']);root=Path(root)
    g.require(root.is_absolute() and root.resolve(strict=True)==root,'pilot_platform_root')
    fd=os.open(root,os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        root_info=os.fstat(fd);named_root=root.lstat()
        g.require(stat.S_ISDIR(root_info.st_mode) and root_info.st_uid in (0,os.getuid())
            and (root_info.st_dev,root_info.st_ino,root_info.st_uid)==
                (named_root.st_dev,named_root.st_ino,named_root.st_uid),
            'pilot_platform_root_origin')
        for name in names[:-1]:
            child=os.open(name,os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,dir_fd=fd)
            info=os.fstat(child)
            if info.st_uid not in (0,os.getuid()):
                os.close(child);raise ValueError('pilot_platform_directory_owner')
            os.close(fd);fd=child
        target=os.open(names[-1],os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,dir_fd=fd)
        try:
            before=os.fstat(target)
            g.require(stat.S_ISREG(before.st_mode) and before.st_uid in (0,os.getuid())
                and before.st_nlink==1 and type(reference['size_bytes']) is int
                and 0 <= before.st_size == reference['size_bytes'] <= 128*1024*1024,
                'pilot_platform_regular_bound')
            chunks=[];remaining=before.st_size+1
            while remaining:
                chunk=os.read(target,min(remaining,1024*1024))
                if not chunk:break
                chunks.append(chunk);remaining-=len(chunk)
            raw=b''.join(chunks);after=os.fstat(target)
            named=os.stat(names[-1],dir_fd=fd,follow_symlinks=False)
            stamp=lambda row:(row.st_dev,row.st_ino,row.st_size,row.st_mode,row.st_nlink,row.st_mtime_ns,row.st_ctime_ns)
            g.require(stamp(before)==stamp(after)==stamp(named) and len(raw)==before.st_size
                and g.digest(raw)==reference['sha256'],'pilot_platform_bytes_changed')
            return raw
        finally:os.close(target)
    finally:os.close(fd)


def verify_environment_launcher(build, launcher):
    raw = g.read(build.code_root, ENVIRONMENT+'/bin/python', cap=launcher['size_bytes'])
    g.require(len(raw) == launcher['size_bytes'] and g.digest(raw) == launcher['sha256'],
        'pilot_environment_launcher_changed')


def verify_base(build):
    """On-disk prerequisite identity; never an in-memory binary attestation."""
    selected = profile(build)
    g.require(sys.platform == 'darwin' and platform.machine() == selected['machine']
        and list(sys.version_info[:3]) == selected['python_version'], 'pilot_runtime_unsupported')
    base = Path(sys.base_prefix).resolve(strict=True)
    g.require(base == build.code_root/RUNTIME, 'pilot_runtime_bundle_prefix')
    for name, expected in selected['runtime_files'].items():
        g.require(type(expected) is dict and set(expected) == {'sha256','size_bytes'},
            'pilot_runtime_file_reference')
        platform_bytes(base,dict(expected,path=name))
    launcher = selected['base_launcher_ref']
    g.require(launcher == dict(selected['runtime_files'].get('bin/python3.14', {}), path='bin/python3.14'),
        'pilot_runtime_launcher_pin')
    import ctypes
    import _ctypes
    origin = Path(ctypes.__file__).resolve(strict=True)
    g.require(origin == base/'lib/python3.14/ctypes/__init__.py',
        'pilot_runtime_observer_origin')
    expected = selected['runtime_files'].get('lib/python3.14/ctypes/__init__.py')
    g.require(expected is not None, 'pilot_runtime_observer_not_pinned')
    platform_bytes(base, dict(expected, path='lib/python3.14/ctypes/__init__.py'))
    # This upstream standalone executable links the native ctypes module in.
    native = _ctypes.__spec__
    g.require(native is not None and native.name == '_ctypes' and native.origin == 'built-in'
        and native.loader is BuiltinImporter, 'pilot_runtime_native_observer_origin')
    query=ctypes.CDLL(None)._NSGetExecutablePath
    query.argtypes=[ctypes.POINTER(ctypes.c_char),ctypes.POINTER(ctypes.c_uint32)]
    query.restype=ctypes.c_int
    size=ctypes.c_uint32(0)
    g.require(query(None,ctypes.byref(size)) == -1 and 0 < size.value <= 16384,
        'pilot_runtime_process_image_bound')
    capacity=size.value;buffer=ctypes.create_string_buffer(capacity)
    g.require(query(buffer,ctypes.byref(size)) == 0 and 0 < size.value <= capacity,
        'pilot_runtime_process_image_observation')
    observed=Path(os.fsdecode(buffer.value)).resolve(strict=True)
    bundled = base/launcher['path']
    environment = build.code_root/ENVIRONMENT/'bin/python'
    if observed == environment:
        verify_environment_launcher(build, launcher)
    g.require(observed in (bundled,environment) and observed == Path(sys.executable).absolute()
        and not Path(sys.executable).is_symlink(), 'pilot_runtime_process_image_mismatch')
    return selected,dict(base_prefix=str(base),process_image=str(observed),
        python_version=selected['python_version'],machine=selected['machine'],
        macos_observed=platform.mac_ver()[0],live_memory_binary_attestation=False)


def locked_packages(build):
    import re
    manifest,_review=g.build_facts(build)
    result={}
    for name in ('config/requirements-plan-base.txt','config/requirements-plan-auth.txt'):
        raw=g.read(build.code_root,name)
        g.require(g.digest(raw)==manifest['pins'].get(name),'pilot_installer_lock_changed')
        for line in raw.decode('ascii').splitlines():
            if not line.strip() or line.lstrip().startswith('#'):continue
            match=re.fullmatch(r'([A-Za-z0-9_.-]+)==([A-Za-z0-9_.]+) --hash=sha256:([0-9a-f]{64})',line)
            g.require(match is not None,'pilot_installer_lock_format')
            name,version,digest=match.groups();name=re.sub('[-_.]+','-',name).lower()
            value=dict(name=name,version=version,sha256=digest)
            g.require(name not in result or result[name]==value,'pilot_installer_lock_conflict')
            result[name]=value
    g.require(len(result)==11 and result.get('pyjwt',{}).get('version')=='2.14.0',
        'pilot_installer_exact_packages')
    return result


def wheel_rows(build,selected):
    import re
    rows=[];seen=set();expected=locked_packages(build)
    manifest,_review=g.build_facts(build)
    for value in selected['wheels']+[selected['ensurepip_ref']]:
        g.require(type(value) is dict and set(value) == {'path','sha256','size_bytes','name','version'},
            'pilot_wheel_admitted_reference')
        name=re.sub('[-_.]+','-',value['name']).lower()
        g.require(name==value['name'] and name not in seen and value['path'].startswith('support/wheels/')
            and len(Path(value['path']).parts)==3 and value['path'].endswith('.whl')
            and manifest['pins'].get(value['path'])==value['sha256'],'pilot_wheel_admitted_reference')
        if value is selected['ensurepip_ref']:
            g.require(name=='pip' and value['version']=='26.1.1','pilot_installer_exact_pip')
        else:
            g.require(expected.get(name)=={key:value[key] for key in ('name','version','sha256')},
                'pilot_installer_wheel_lock_join')
        seen.add(name)
        g.checked_bytes(build.code_root,{key:value[key] for key in ('path','sha256','size_bytes')})
        rows.append(dict(value,path=str(build.code_root/value['path'])))
    g.require(seen==set(expected)|{'pip'},'pilot_installer_wheel_closure')
    return rows


def verify_environment(build):
    selected,base=verify_base(build)
    environment=build.code_root/ENVIRONMENT
    g.require(Path(sys.prefix).absolute() in (environment, build.code_root/RUNTIME)
        and sys.dont_write_bytecode and sys.flags.isolated and sys.flags.no_site,
        'pilot_dependency_isolated_interpreter')
    if base['process_image'] != str(environment/'bin/python'):
        verify_environment_launcher(build, selected['base_launcher_ref'])
    from review.transport.dependency_surface import parse_venv_config, verify_wheel_surface
    cfg=parse_venv_config(g.read(build.code_root,ENVIRONMENT+'/pyvenv.cfg').decode())
    base_root=Path(base['base_prefix'])
    g.require(cfg.get('include-system-site-packages') == 'false'
        and cfg.get('version') == '3.14.5'
        and Path(cfg.get('home','')).resolve(strict=True) == base_root/'bin'
        and Path(cfg.get('executable','')).resolve(strict=True)
            == base_root/selected['base_launcher_ref']['path'],'pilot_environment_configuration_changed')
    surface=verify_wheel_surface(environment,wheel_rows(build,selected))
    return dict(schema='radik.mac_pilot.verified_dependencies.v01',status='PINNED_RUNTIME_AND_WHEEL_BYTES',
        environment=str(environment),base=base,file_count=len(surface),
        installed_identity_sha256=g.digest(surface),package_count=11,
        setup_performed=False,AUTH_model_execution=False)


def verify_installed(project):
    from config import pilot_layout
    layout=pilot_layout.current(project)
    g.require(layout is not None and layout.mode=='RUNTIME','pilot_dependency_runtime_layout_required')
    g.require(Path(sys.prefix).absolute()==layout.code_root/ENVIRONMENT,
        'pilot_dependency_selected_environment')
    return verify_environment(layout.build)


def install_environment(build, *, output):
    """Explicit one-use offline INSTALL. An incomplete code directory is retained.

    Unpack the same admitted kit into a fresh code directory to retry bootstrap;
    select the same existing data root. No data/identity/budget reset is involved.
    """
    selected,base=verify_base(build)
    g.require(Path(sys.prefix).resolve(strict=True)==Path(sys.base_prefix).resolve(strict=True),
        'pilot_installer_base_interpreter_required')
    rows=wheel_rows(build,selected)
    environment=build.code_root/ENVIRONMENT
    g._parts(output)
    g.require(type(output) is str and output.startswith('install_logs/'),'pilot_install_log_scope')
    claim=dict(schema='radik.mac_pilot.environment_install_claim.v01',build_id=build.identity,
        runtime_profile_sha256=g.digest(g.read(build.code_root,PROFILE)),
        output=output,automatic_retry=False)
    # EEXIST is not suppressed. The permanent exclusive claim excludes another
    # installer before environment/log effects, and never approves current use.
    g.exclusive(build.code_root,'pilot_environment_install.claim',g.canonical(claim))
    with g._parent(build.code_root,ENVIRONMENT) as (parent,leaf):
        os.mkdir(leaf,0o700,dir_fd=parent);os.fsync(parent)
    # EnvBuilder initially copies the executable under several aliases. Only
    # bin/python is used by the offline installer, launcher and child workers.
    venv.EnvBuilder(with_pip=False,symlinks=False).create(environment)
    for name in ('python3', 'python3.14', '\N{MATHEMATICAL ITALIC SMALL PI}thon'):
        (environment/'bin'/name).unlink(missing_ok=True)
    home=environment/'empty_installer_home';temporary=environment/'installer_tmp'
    for directory in (home,temporary):
        with g._parent(build.code_root,str(directory.relative_to(build.code_root))) as (parent,leaf):
            os.mkdir(leaf,0o700,dir_fd=parent);os.fsync(parent)
    clean=dict(PATH='/usr/bin:/bin',HOME=str(home),TMPDIR=str(temporary),PIP_CONFIG_FILE=os.devnull)
    pip=next(row for row in rows if row['name']=='pip')
    site=environment/('lib/python3.14/site-packages')
    bootstrap="import runpy,sys;sys.path.insert(0,sys.argv[1]);del sys.argv[1];runpy.run_module('pip',run_name='__main__')"
    common=['--isolated','--disable-pip-version-check','install','--no-index','--no-cache-dir',
        '--no-deps','--no-compile']
    first=[str(environment/'bin/python'),'-I','-S','-B','-c',bootstrap,pip['path'],*common,pip['path']]
    second=[str(environment/'bin/python'),'-I','-S','-B','-c',bootstrap,str(site),*common,
        '--require-hashes','--find-links',str(build.code_root/'support/wheels')]
    for name in ('config/requirements-plan-base.txt','config/requirements-plan-auth.txt'):
        second.extend(('-r',str(build.code_root/name)))
    with g._parent(build.code_root,output,create=True) as (parent,leaf):
        descriptor=os.open(leaf,os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,0o600,dir_fd=parent)
        with os.fdopen(descriptor,'wb') as stream:
            for stage,command in (('PINNED_PIP_BOOTSTRAP',first),('LOCKED_OFFLINE_PACKAGES',second)):
                g.recheck_build(build);wheel_rows(build,selected)
                completed=subprocess.run(command,stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT,
                    cwd=build.code_root,env=clean,check=False)
                stream.flush();os.fsync(stream.fileno())
                g.require(completed.returncode==0,'pilot_offline_environment_install_failed_preserved')
                if stage=='PINNED_PIP_BOOTSTRAP':
                    from review.transport.dependency_surface import verify_wheel_surface
                    verify_wheel_surface(environment,[pip])
        os.fsync(parent)
    from review.transport.dependency_surface import verify_wheel_surface
    surface=verify_wheel_surface(environment,rows)
    return dict(schema='radik.mac_pilot.environment_install.v01',status='INSTALLED_PINNED_OFFLINE_WHEELS',
        environment=str(environment),base=base,file_count=len(surface),
        installed_identity_sha256=g.digest(surface),AUTH_model_execution=False)
