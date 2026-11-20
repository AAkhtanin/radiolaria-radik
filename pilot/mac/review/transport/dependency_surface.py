"""Pure pinned-wheel/venv surfaces shared by legacy and portable entrypoints.

No owner PROJECT, profile selection, APP import, setup or network at import.
The exact standalone predicates retain their existing reasons and defaults.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import zipfile


def require(value,code):
    if not value:raise ValueError(code)


def digest(value):
    raw=value if type(value) is bytes else json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def site_directory(environment):
    return Path(environment) / ('lib/python' + str(sys.version_info.major) + '.' + str(sys.version_info.minor)) / 'site-packages'

def parse_venv_config(raw):
    value={}
    for line in raw.splitlines():
        require(' = ' in line,'owner_dependency_venv_configuration_changed')
        key,text=line.split(' = ',1)
        require(key not in value and key in ('home','include-system-site-packages','version','executable','command','prompt'),
                'owner_dependency_venv_configuration_changed')
        value[key]=text
    return value

def verify_wheel_surface(environment, rows, *, complete=True, ignore_inert_pycache=False):
    """No unlisted importable file may shadow a pinned wheel module."""
    site=site_directory(environment);expected={};roots=set()
    for node in (site,*site.parents):
        require(not node.is_symlink(),'owner_dependency_site_ancestor_symlink')
        if node==Path(environment):break
    require(site.is_dir(),'owner_dependency_site_missing')
    for row in rows:
        require(digest(Path(row['path']).read_bytes())==row['sha256'],'owner_dependency_wheel_changed')
        with zipfile.ZipFile(row['path']) as archive:
            for info in archive.infolist():
                if info.is_dir():continue
                relative=info.filename
                require(not Path(relative).is_absolute() and '..' not in Path(relative).parts
                        and not stat.S_ISLNK(info.external_attr>>16),'owner_dependency_wheel_path')
                roots.add(Path(relative).parts[0])
                if relative.endswith('.dist-info/RECORD'):continue
                target=site/relative
                for node in (target,*target.parents):
                    require(not node.is_symlink(),'owner_dependency_installed_symlink')
                    if node==site:break
                expected[relative]=digest(archive.read(info))
                require(target.is_file() and digest(target.read_bytes())==expected[relative],
                        'owner_dependency_installed_file_mismatch')
    for node in site.rglob('*'):
        relative=str(node.relative_to(site));root=Path(relative).parts[0]
        if not complete and root not in roots:continue
        require(not node.is_symlink(),'owner_dependency_installed_symlink')
        if node.is_dir():continue
        parts=Path(relative).parts
        if ignore_inert_pycache and '__pycache__' in parts and node.suffix=='.pyc':
            require(sys.dont_write_bytecode and sys.pycache_prefix is not None
                    and not Path(sys.pycache_prefix).exists(),'owner_dependency_fixture_cache_isolation')
            continue
        generated=('.dist-info' in parts[-2] if len(parts)>1 else False) and node.name in ('RECORD','INSTALLER','REQUESTED','direct_url.json')
        require(relative in expected or generated,'owner_dependency_unlisted_import_surface')
    require(not list(site.glob('*.pth')) and not (site/'sitecustomize.py').exists()
            and not (site/'usercustomize.py').exists(),'owner_dependency_startup_hook_refused')
    return expected
