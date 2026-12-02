"""Independent owner entry: local identity, public exchange, mTLS Green menu.

No command reads another owner's state or process table. Public exports carry
no private keys, local paths, PIDs or operator control files. No account/model.
"""
import argparse,fcntl,hashlib,json,os
from pathlib import Path
import runpy,socket,sys,time,traceback,uuid
ROOT=Path(__file__).absolute().parent.parent

def serve(build,folder,controlled):
 from app import portable_identity as identity
 if (folder/'public_export.json').exists():raise ValueError('portable_session_one_use_no_restart')
 setup=identity.load_setup(folder,build.identity)
 from app.portable_boundary import Network,fence
 from config import menu_cli
 network=Network(setup['role'],setup['bind']);fence(folder,{0,1,2},network);menu_cli.install_native(build)
 from app import portable_menu as m,portable_transport as t,portable_services as services
 c=m.c;role=setup['role'];lock=os.open(folder/'service_owner.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);listener=None;context=None
 try:
  # The retained installation TLS key is not this fresh native signer/capability.
  cap=c.crypto.generate_root_signer_capability_v01(root_id=identity.ROOTS[role])
  keys=c.crypto.build_trusted_root_key_set_v01(capabilities=(cap,));public=c.crypto.trusted_root_key_set_to_plain_dict_v01(keys)
  address=None
  if role!='customer':
   listener=socket.socket(socket.AF_INET,socket.SOCK_STREAM);listener.bind((setup['bind']['host'],setup['bind']['port']));listener.listen(8)
   address=dict(host=setup['bind']['host'],port=listener.getsockname()[1])
  own=dict(version='green.portable_peer.v01',role=role,root=identity.ROOTS[role],installation_id=setup['installation_id'],instance='instance:'+uuid.uuid4().hex,
   run_id=setup['run_id'],source_build=build.identity,public_keys=public,endpoint=address,
   tls_certificate_pem=identity.read(folder/'tls_certificate.pem').decode(),tls_sha256=setup['tls_sha256'])
  identity.public(own,build.identity);identity.save(folder/'public_export.json',own)
  identity.save(folder/'local_process.json',dict(process_id=os.getpid(),instance=own['instance'],role=role))
  print(json.dumps(dict(status='PUBLIC_EXPORT_READY_WAITING_OWNER_TRUST',role=role,
   export_sha256=c.sha(own),tls_sha256=own['tls_sha256'],run_id=own['run_id'],endpoint=address)),flush=True)
  # Owner public import has no deadline. It precedes finite current Root grants.
  while not all((folder/'trusted'/(r+'.json')).exists() for r in identity.ROLES if r!=role):
   if (folder/'owner_stop.json').exists():
    c.require(json.loads(identity.read(folder/'owner_stop.json'))==dict(instance=own['instance'],op='STOP'),'portable_owner_stop_binding')
    identity.save(folder/'closure.json',dict(status='CLOSED_BEFORE_TRUST',process_id=os.getpid(),native_work=0));return 0
   time.sleep(.1)
  config=identity.roster(folder,own,build.identity);identity.save(folder/'public_peers.json',config)
  outbound=dict(customer=('drs','pizzeria'),pizzeria=('drs',),drs=())[role]
  network.connects={t.endpoint(config['peers'][r]['endpoint']) for r in outbound}
  policy=m.policies(config['peers']['pizzeria']['public_keys'],transport_binding=c.sha(config))
  now=int(time.time());grant=dict(version='green.portable_menu_scope.v01',root=identity.ROOTS[role],process_id=os.getpid(),run_id=own['run_id'],
   policy=policy,contexts=m.contexts(),key_id=cap.key_id,source_build=build.identity,menu_work_source_sha256=json.loads(build.manifest_bytes)['pins']['app/game_menu_work.py'],
   public_config_sha256=c.sha(config),transport_scope='owner:portable_menu06:mtls',issued_at=now,valid_until=now+300,provider_calls_allowed=0,orders_allowed=0,payments_allowed=0)
  m._save(folder/'grant.json',grant);material=identity.CheckedTransportMaterial.acquire(folder,config,own,build.identity,expected_setup=setup)
  m.bind_owner_scope(folder,grant,transport_material=material);context=t.Context(folder,config,own,cap,keys)
  if role=='drs':
   m._save(folder/'ready.json',dict(role=role,endpoint=address,instance=own['instance']));result=services.discovery(listener,context,cap,keys)
  elif role=='pizzeria':
   scenario=dict(revisions=[dict(item='margherita',revision=n,currency='GAME_EUR',unit_price_minor=price,bank_root='root:radik:game_bank') for n,price in ((1,1200),(2,1500))])
   m._save(folder/'scenario.json',scenario)
   def event(label,value):
    m._save(folder/'events'/(str(time.monotonic_ns())+'_'+label+'.json'),dict(label=label,value=value))
    if label=='source_published':m._save(folder/('source_published_'+str(value['revision'])+'.json'),value)
   owner=m.Producer(folder,cap,keys,scenario,event);owner.discovery=t.DiscoveryClient(context,cap,keys,'pizzeria')
   try:owner.serve(t.GateServer(listener,context),dict(own_policy=policy['producer'],requester_policy=policy['recipient'],peer_keys=config['peers']['customer']['public_keys'],contexts=m.contexts()),1)
   except t.OwnerStopped:pass
   result=dict(status='CLOSED_BY_PUBLISHER_OWNER',source_revisions=list(owner.sources),native_work=len(owner.sources),provider_calls=0,orders=0,payments=0)
   m._save(folder/'result.json',result)
  else:
   owner=services.Customer(build,folder,cap,keys,context)
   if controlled:
    stopped=False
    for index in (1,2):
     while not(folder/('fetch_'+str(index)+'.json')).exists():
      if (folder/'owner_stop.json').exists():stopped=True;break
      time.sleep(.1)
     if stopped:break
     owner.fetch();m._save(folder/('draft_ready_'+str(index)+'.json'),dict(ready=True))
    result=dict(status='CLOSED_CONTROLLED_GREEN_OWNER')
   else:owner.browser();result=dict(status='CLOSED_GREEN_OWNER')
  if listener:listener.close();listener=None
  m._save(folder/'closure.json',dict(status=result['status'],process_id=os.getpid(),instance=own['instance'],listener_closed=True,
   provider_calls=0,orders=0,payments=0,independently_stopped=True,reporting_failures=context.secondary_reporting))
  return 2 if context.secondary_reporting else 0
 except BaseException as error:
  value=dict(status='FAILED_NO_AUTOMATIC_RETRY',error_class=type(error).__name__,code=error.args[0] if type(error) is ValueError else None,
   stack=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name) for f in traceback.extract_tb(error.__traceback__)])
  identity.save(folder/'first_failure.json',value)
  raise
 finally:
  if listener:listener.close()
  os.close(lock)

def main():
 p=argparse.ArgumentParser();p.add_argument('action',choices=('init','start','export','trust','stop','publish-next','read'))
 p.add_argument('--store',type=Path,required=True);p.add_argument('--role',choices=('drs','pizzeria','customer'))
 p.add_argument('--session');p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=0)
 p.add_argument('--file',type=Path);p.add_argument('--sha256');p.add_argument('--controlled',action='store_true')
 a=p.parse_args();entry=runpy.run_path(str(ROOT/'config/pilot_cli.py'),run_name='portable_source_entry');build=entry['admit_sources']();entry['enter_environment'](build)
 from app import portable_identity as identity
 folder=a.store.absolute()
 if a.action=='init':
  if a.role is None or a.session is None:p.error('init requires --role and agreed --session portable:<32hex>')
  print(json.dumps(identity.initialize(folder,a.role,a.session,a.host,a.port,build)));return 0
 if folder.resolve()!=folder or not folder.is_dir() or folder.is_relative_to(ROOT):raise ValueError('portable_owned_store')
 if a.action=='start':return serve(build,folder,a.controlled)
 if a.action=='read':
  from app.portable_readback import run
  print(json.dumps(run(build,folder),sort_keys=True));return 0
 from config import menu_cli
 menu_cli.install_native(build)
 if a.action=='trust':
  if a.file is None or a.sha256 is None:p.error('trust requires independently confirmed --file and --sha256')
  print(json.dumps(identity.trust(folder,a.file.absolute(),a.sha256,build.identity)));return 0
 if a.action=='export':
  raw=identity.read(folder/'public_export.json');value=identity.public(json.loads(raw),build.identity)
  if a.file is None:p.error('export requires --file destination')
  target=a.file.absolute();identity.save(target,raw,raw=True)
  print(json.dumps(dict(status='PUBLIC_ONLY_EXPORT_COPIED',export_sha256=identity.sha(raw),tls_sha256=value['tls_sha256'])));return 0
 setup=identity.load_setup(folder,build.identity);own=identity.public(json.loads(identity.read(folder/'public_export.json')),build.identity)
 if a.action=='publish-next' and setup['role']!='pizzeria':raise ValueError('portable_publisher_owner_only')
 op='STOP' if a.action=='stop' else 'PUBLISH_REVISION_2'
 identity.save(folder/('owner_stop.json' if op=='STOP' else 'owner_publish_next.json'),dict(instance=own['instance'],op=op))
 print(json.dumps(dict(status='LOCAL_OWNER_CONTROL_RECORDED',role=own['role'],operation=op)));return 0
if __name__=='__main__':
 try:raise SystemExit(main())
 except Exception as e:
  print(json.dumps(dict(status='FAILED_NO_AUTOMATIC_RETRY',error_class=type(e).__name__,code=e.args[0] if type(e) is ValueError and e.args else None,
   errno=getattr(e,'errno',None),stack=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name) for f in traceback.extract_tb(e.__traceback__)])),file=sys.stderr)
  raise SystemExit(1)
