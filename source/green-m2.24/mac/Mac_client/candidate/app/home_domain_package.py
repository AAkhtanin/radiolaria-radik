"""Typed package admission. The package supplies data and limited computation, never authority."""
from datetime import date
import hashlib
import io
import re
import tarfile

from . import public_documents as p
from . import supplier_package as relation

FORMAT = 'green.home.domain_package.v01'
RELATION = 'bounded_relation.v01'
DOCUMENT = 'sealed_peer_document.v01'
LEGACY = 'app/home_peer/laboratory.tar'
LAB_FILES = ('manifest.json','handler.py','calibration_inventory.json')
READ = 'public_domain.read'
RESERVE = 'public_domain.reserve'
TYPES = {
    RELATION: ('green.domain.unit_request.v01', 'green.domain.availability.v01', 'green.domain.reservation.v01'),
    DOCUMENT: ('green.domain.day_request.v01', 'green.domain.instrument_document.v01', None),
}


def sha(value):
    return hashlib.sha256(value).hexdigest()


def label(text, maximum=80):
    return p.label(text,maximum)


def integer(n, minimum, maximum):
    p.require(type(n) is int and minimum<=n<=maximum,'public_domain_quantity')
    return n


def domain_name(value):
    p.require(type(value) is str and re.fullmatch(r'[a-z][a-z0-9_]{1,40}',value),'public_domain_name')
    return value


def load(raw, data):
    p.require(0<len(raw)<=4096 and 0<len(data)<=8192,'public_domain_package_size')
    package=relation.json_body(raw)
    value=relation.json_body(data)
    p.shape(package,'format publisher version domain runtime descriptor implementation')
    descriptor=package['descriptor']
    p.shape(descriptor,'query read reserve')
    p.shape(descriptor['query'],'label minimum maximum default')
    p.require(package['format']==FORMAT and package['runtime'] in TYPES,'public_domain_package_format')
    domain_name(package['domain'])
    for name in ('publisher','version'):
        label(package[name],64)
    form=descriptor['query']
    label(form['label'],80)
    minimum=integer(form['minimum'],1,1440)
    maximum=integer(form['maximum'],minimum,1440)
    integer(form['default'],minimum,maximum)
    inp,out,effect=TYPES[package['runtime']]
    p.require(descriptor['read']==dict(input=inp,result=out,right=READ)
            and descriptor['reserve']==(dict(result=effect,right=RESERVE) if effect else None),
            'public_domain_package_rights')
    owner_fields(value)
    source=value['source']
    implementation=package['implementation']
    if package['runtime']==RELATION:
        inventory_fields(source)
        p.shape(implementation,'sql')
        p.require(type(implementation['sql']) is str and 0<len(implementation['sql'])<=2048 and
                  implementation['sql'].isascii() and '\0' not in implementation['sql'],'public_domain_relation')
    else:
        p.shape(implementation,'archive_sha256 manifest_sha256')
        for pin in implementation.values():
            p.digest_format(pin)
        p.shape(source,'reference_date instruments')
        parse_date(source['reference_date'])
        p.require(type(source['instruments']) is list and len(source['instruments'])<=128,'public_domain_instruments')
        ids=set()
        for row in source['instruments']:
            p.shape(row,'inventory_id calibration_expires_on')
            item=row['inventory_id']
            p.require(type(item) is str and re.fullmatch(r'[A-Z][A-Z0-9-]{0,31}',item) and
                      item not in ids,'public_domain_instrument')
            ids.add(item)
            parse_date(row['calibration_expires_on'])
    return package,value


def owner_fields(value):
    p.shape(value,'name terms source')
    label(value['name'])
    p.require(type(value['terms']) is list and 0<len(value['terms'])<=16 and
              all(p.words(label(t,64))==[t] for t in value['terms']) and
              sorted(set(value['terms']))==value['terms'],'public_domain_terms')



def inventory_fields(source):
    p.shape(source,'item label total')
    label(source['label'])
    p.require(type(source['item']) is str and re.fullmatch(r'[a-zA-Z0-9_-]{1,40}',source['item']),
              'public_domain_item')
    integer(source['total'],0,1000)


def owner_inventory(raw):
    p.require(type(raw) is bytes and 0<len(raw)<=8192,'public_domain_source_size')
    value=relation.json_body(raw)
    owner_fields(value)
    inventory_fields(value['source'])
    return value


def parse_date(text):
    p.require(type(text) is str and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',text),
              'public_domain_date')
    return date.fromisoformat(text)


def inspect(raw, data):
    package,value=load(raw,data)
    return {**{k:package[k] for k in ('publisher','version','domain','runtime','descriptor')},
            'name':value['name'],'terms':value['terms'],'package_sha256':sha(raw),'owner_data_sha256':sha(data),
            'implementation_sha256':p.digest(package['implementation'])}


def exam_relation(package, source):
    sql=package['implementation']['sql']
    n=package['descriptor']['query']['default']
    cases=(([],n),([n-1],n),([n],n),([n,1],n),([0,n],n),([source['total']],n))
    return [dict(lots=lots,requested=q,result=relation._guest(sql,lots,q)) for lots,q in cases]


def relation_answer(package, source, available, quantity):
    eligible=relation._guest(package['implementation']['sql'],[available],quantity)
    return dict(item=source['item'],label=source['label'],available=available,eligible=eligible)


def legacy_members(build, package):
    pinned=p.ident.read(build.code_root/LEGACY)
    pin=sha(pinned)
    expected=package['implementation']
    from config import pilot_genesis as g
    p.require(pin==expected['archive_sha256']==g.build_facts(build)[0]['pins'][LEGACY],
              'public_domain_legacy_package_pin')
    with tarfile.open(fileobj=io.BytesIO(pinned),mode='r:') as archive:
        members=archive.getmembers()
        p.require([m.name for m in members]==list(reversed(LAB_FILES[1:]))+[LAB_FILES[0]] and
                  all(m.isfile() and 0<m.size<=65536 for m in members),'public_domain_legacy_members')
        bodies={m.name:archive.extractfile(m).read() for m in members}
    manifest=relation.json_body(bodies['manifest.json'])
    p.require(sha(bodies['manifest.json'])==expected['manifest_sha256'] and
              manifest['files']=={n:sha(bodies[n]) for n in LAB_FILES[1:]} and
              manifest['initial_documents']==[LAB_FILES[2]] and manifest['effect']=='informational',
              'public_domain_legacy_manifest')
    return bodies
