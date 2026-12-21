"""Owner-local TLS key custody; explicitly imported public session identities.

TLS installation identity is separate from ephemeral native signer capability.
No native private capability is serialized. Public records restore no authority.
"""
import datetime,hashlib,ipaddress,json,os,re,stat,uuid
from pathlib import Path
from cryptography import x509
from cryptography.x509.oid import NameOID,ExtendedKeyUsageOID
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa,padding

ROLES=('customer','drs','pizzeria','bank','kitchen')
ROOTS=dict(customer='root:radik:customer',pizzeria='root:radik:pizzeria',drs='root:green:portable_discovery',bank='root:radik:game_bank',kitchen='root:radik:pizzeria')
def require(v,c):
 if not v:raise ValueError(c)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def sha(v):return hashlib.sha256(v).hexdigest()
def read(path,*,private=False):
 path=Path(path).absolute();require(path.resolve()==path,'portable_owned_regular_path')
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,'rb') as f:
  before=os.fstat(f.fileno());raw=f.read(1024*1024+1);after=os.fstat(f.fileno())
 require(stat.S_ISREG(before.st_mode) and before.st_uid==os.getuid() and before.st_nlink==1
  and (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
      (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
  and len(raw)==before.st_size<=1024*1024,'portable_regular_snapshot')
 if private:require(stat.S_IMODE(before.st_mode)==0o600,'portable_private_key_mode')
 return raw
def save(path,value,*,private=False,raw=False):
 path=Path(path);require(path.parent.resolve()==path.parent and not path.is_symlink(),'portable_owned_destination')
 body=value if raw else canonical(value)
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600 if private else 0o644)
 with os.fdopen(fd,'wb') as f:f.write(body);f.flush();os.fsync(f.fileno())
 d=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:os.fsync(d)
 finally:os.close(d)
 return sha(body)
def endpoint(value):
 require(type(value) is dict and set(value)=={'host','port'},'portable_endpoint_shape')
 ip=ipaddress.IPv4Address(value['host'])
 require(str(ip)==value['host'] and any(ip in n for n in map(ipaddress.IPv4Network,('127.0.0.0/8','10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')))
  and type(value['port']) is int and 1<=value['port']<=65535,'portable_private_numeric_endpoint')
 return value['host'],value['port']
def certificate(pem):
 require(type(pem) is str and len(pem)<16384,'portable_certificate_bound')
 cert=x509.load_pem_x509_certificate(pem.encode('ascii'))
 require(cert.issuer==cert.subject and isinstance(cert.public_key(),rsa.RSAPublicKey) and cert.public_key().key_size>=2048,'portable_certificate_profile')
 cert.public_key().verify(cert.signature,cert.tbs_certificate_bytes,padding.PKCS1v15(),cert.signature_hash_algorithm)
 eku=cert.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
 require(ExtendedKeyUsageOID.CLIENT_AUTH in eku and ExtendedKeyUsageOID.SERVER_AUTH in eku,'portable_tls_roles')
 return cert,sha(cert.public_bytes(serialization.Encoding.DER))
def public(value,build):
 if isinstance(value,dict) and value.get('version')=='green.hosted_menu_directory.v01':
  from . import hosted_drs
  return hosted_drs.identity(value)
 require(type(value) is dict and set(value)=={'version','role','root','installation_id','instance','run_id','source_build','public_keys','endpoint','tls_certificate_pem','tls_sha256'},'portable_public_export_shape')
 require(value['version']=='green.network08_peer.v01' and value['role'] in ROLES and value['root']==ROOTS[value['role']]
  and value['source_build']==build,'portable_peer_role_source')
 for field,prefix in (('installation_id','installation:'),('instance','instance:'),('run_id','portable:')):
  require(type(value[field]) is str and value[field].startswith(prefix) and len(value[field])==len(prefix)+32,'portable_identity_domain')
  require(all(ch in '0123456789abcdef' for ch in value[field][len(prefix):]),'portable_identity_hex')
 cert,fingerprint=certificate(value['tls_certificate_pem']);require(fingerprint==value['tls_sha256'],'portable_tls_anchor_hash')
 require(cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value==value['installation_id'],'portable_certificate_installation')
 if value['role']=='customer':require(value['endpoint'] is None,'portable_customer_outbound_only')
 else:endpoint(value['endpoint'])
 from hedgehog.external_drs import gate5_contracts_v01 as c
 require(c.keyset(value['public_keys']).root_ids==(value['root'],),'portable_native_session_key_root')
 return value
def initialize(store,role,session,host,port,build):
 store=Path(store).absolute();require(role in ROLES and not store.exists() and store.resolve(strict=False)==store and not store.is_relative_to(build.code_root),'portable_fresh_local_store')
 require(session.startswith('portable:') and len(session)==41 and all(x in '0123456789abcdef' for x in session[9:]),'portable_session_identity')
 if role!='customer':
  require(type(port) is int and 0<=port<=65535,'portable_bind_port');endpoint(dict(host=host,port=port or 1))
 store.mkdir(parents=True,mode=0o700);require(store.resolve()==store,'portable_store_after_create')
 private=store/'private';private.mkdir(mode=0o700);(store/'trusted').mkdir()
 identity='installation:'+uuid.uuid4().hex;key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
 now=datetime.datetime.now(datetime.timezone.utc);name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,identity)])
 cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number())
  .not_valid_before(now-datetime.timedelta(minutes=1)).not_valid_after(now+datetime.timedelta(days=7))
  .add_extension(x509.BasicConstraints(ca=True,path_length=0),critical=True)
  .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH,ExtendedKeyUsageOID.SERVER_AUTH]),critical=False)
  .sign(key,hashes.SHA256()))
 pem=cert.public_bytes(serialization.Encoding.PEM)
 save(private/'tls_key.pem',key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()),private=True,raw=True)
 save(store/'tls_certificate.pem',pem,raw=True)
 setup=dict(version='green.network08_owner_setup.v01',installation_id=identity,role=role,run_id=session,source_build=build.identity,
  bind=None if role=='customer' else dict(host=host,port=port),tls_sha256=sha(cert.public_bytes(serialization.Encoding.DER)))
 save(store/'owner_setup.json',setup)
 return dict(status='LOCAL_TLS_IDENTITY_CREATED_NO_ACTION_AUTHORITY',role=role,run_id=session,installation_id=identity,tls_sha256=setup['tls_sha256'])
def load_setup(store,build):
 value=json.loads(read(store/'owner_setup.json'));require(type(value) is dict and set(value)=={'version','installation_id','role','run_id','source_build','bind','tls_sha256'},'portable_setup_shape')
 require(value['role'] in ROLES,'portable_setup_role')
 require(value['version']=='green.network08_owner_setup.v01' and value['source_build']==build,'portable_setup_build')
 cert_raw=read(store/'tls_certificate.pem');_,fp=certificate(cert_raw.decode());require(fp==value['tls_sha256'],'portable_local_certificate_changed')
 private=read(store/'private/tls_key.pem',private=True)
 key=serialization.load_pem_private_key(private,password=None);cert=x509.load_pem_x509_certificate(cert_raw)
 require(key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)==cert.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo),'portable_local_key_certificate_join')
 return value
def trust(store,path,expected,build):
 own=load_setup(store,build);path=Path(path)
 parts=path.parts
 room=store.parent.parent
 # macOS resolves a visitor's temporary extraction to /private/tmp.
 # Only the exact cross-seat public export in this owned room gets that prefix.
 if (parts[:3]==('/','private','tmp') and room.name=='ROOM'
     and re.fullmatch(r'CONTROL_[a-f0-9]{32}',room.parent.name)
     and path in {room/role/'PUBLIC.json' for role in ROLES if role!=own['role']}):
  parts=parts[3:]
 require(path.suffix=='.json' and not any(part in ('private','.ssh','.codex','.aws') or part.startswith('.') for part in parts),'portable_public_import_path')
 held=read(path);require(sha(held)==expected,'portable_owner_fingerprint_not_confirmed')
 peer=public(json.loads(held),build)
 require(peer['run_id']==own['run_id'] and peer['role']!=own['role'] and peer['installation_id']!=own['installation_id'],'portable_import_foreign_session_or_own_role')
 target=store/'trusted'/(peer['role']+'.json');save(target,peer)
 return dict(status='PUBLIC_PEER_EXPLICITLY_TRUSTED',role=peer['role'],public_export_sha256=expected,tls_sha256=peer['tls_sha256'])
def roster(store,own,build,*,private=False):
 roles=('customer','drs','pizzeria') if private else ROLES
 peers={own['role']:own}
 for role in roles:
  if role!=own['role']:peers[role]=public(json.loads(read(store/'trusted'/(role+'.json'))),build)
 require(all(p['run_id']==own['run_id'] for p in peers.values()) and len({p['installation_id'] for p in peers.values()})==len(roles),'portable_roster_unique_session')
 return dict(version='green.private_menu_roster.v01' if private else 'green.network08_roster.v01',run_id=own['run_id'],source_build=build,peers=peers)

from dataclasses import dataclass
@dataclass(frozen=True)
class CheckedTransportMaterial:
    """Exact owned trust bytes, not a cached permission or caller verdict."""
    folder:Path
    config_sha256:str
    root:str
    key_id:str
    process_id:int
    held:tuple
    config_object:object
    identity_object:object
    config_bytes:bytes
    identity_bytes:bytes
    @classmethod
    def acquire(cls,folder,config,own,build,*,expected_setup,private=False,advertised=None,field_role=None):
        folder=Path(folder);public(own,build)
        require(config==roster(folder,own,build,private=private),'portable_transport_material_roster_join')
        setup=load_setup(folder,build)
        require(setup==expected_setup,'portable_setup_acquisition_changed')
        require(all(setup[name]==own[name] for name in ('role','run_id','source_build','installation_id','tls_sha256')),'portable_setup_export_derivation_join')
        if setup['role']=='customer':require(setup['bind'] is None and own['endpoint'] is None,'portable_customer_setup_join')
        elif field_role is not None:
            logical={'pizzeria':29444,'bank':29445,'kitchen':29446}
            require(not private and field_role==setup['role'] and field_role in logical and
                    own['endpoint']==dict(host='127.0.0.1',port=logical[field_role]) and
                    setup['bind']['host']=='127.0.0.1' and 1024<=setup['bind']['port']<=65535,'field_owner_endpoint_join')
        elif private:
            require(setup['bind']['host']=='127.0.0.1' and own['endpoint']==advertised
                    and advertised['host']=='127.0.0.1','private_listener_and_advertised_route')
        else:require(setup['bind']['host']==own['endpoint']['host'] and setup['bind']['port'] in (0,own['endpoint']['port']),'portable_bound_listener_export_join')
        require(setup['installation_id']==own['installation_id'] and setup['tls_sha256']==own['tls_sha256'],'portable_transport_material_own_identity')
        values=[('public_export.json',canonical(own)),('public_peers.json',canonical(config)),
          ('tls_certificate.pem',own['tls_certificate_pem'].encode()),('owner_setup.json',canonical(setup))]
        values.extend(('trusted/'+role+'.json',canonical(peer)) for role,peer in config['peers'].items() if role!=own['role'])
        values.append(('private/tls_key.pem',read(folder/'private/tls_key.pem',private=True)))
        held=[]
        for name,expected in values:
            raw=read(folder/name,private=name=='private/tls_key.pem');require(raw==expected,'portable_transport_material_acquisition_changed');held.append((name,raw))
        result=cls(folder,sha(canonical(config)),own['root'],own['public_keys']['key_ids'][0],os.getpid(),tuple(held),config,own,canonical(config),canonical(own));result.check();return result
    def check(self):
        require(os.getpid()==self.process_id,'portable_transport_guard_process')
        require(canonical(self.config_object)==self.config_bytes and canonical(self.identity_object)==self.identity_bytes,'portable_current_transport_object_changed')
        for name,held in self.held:require(read(self.folder/name,private=name=='private/tls_key.pem')==held,'portable_current_transport_material_changed')
        return self.config_sha256
