"""One peer per owned installation. The UI exchanges typed public files only."""
import json
import os
from pathlib import Path
import re
import runpy
import secrets
import socket
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parent.parent
ROSTER = 'green.private_menu_roster.v01'
INVITE = 'green.private_menu_invitation.v01'
PURPOSE = 'PRIVATE_MENU_CUSTOMER_INVITATION'


def work(build, folder, start):
    from app import network08_identity as i, hosted_drs as h
    from app.portable_boundary import Network, fence
    from app import network08_menu as m, network08_transport as t
    c = m.c
    role = start['role']
    if role == 'pizzeria':
        directory = h.identity(start['directory'])
        port = start['bind']
        advertised = start['route']
    else:
        merchant = i.public(start['offer']['merchant'],build.identity)
        directory = h.identity(start['offer']['directory'])
        c.require(merchant['role']=='pizzeria' and merchant['run_id']==directory['run_id'],'private_host_offer')
        port = advertised = None
    c.require(directory['source_build']==h.PRIVATE_SERVICE_BUILD and directory['endpoint']['host']=='127.0.0.1','private_directory_loopback')
    if role == 'pizzeria':
        c.require(type(port) is int and 1024 <= port < 65536,'private_merchant_bind_port')
        c.require(i.endpoint(advertised)[0]=='127.0.0.1','private_route_loopback')
    i.initialize(folder,role,directory['run_id'],'127.0.0.1',port,build)
    setup = i.load_setup(folder,build.identity)
    network = Network(role,setup['bind'])
    # All input except the first owner command is consumed from this seat only.
    fence(folder,{0,1,2},network)
    cap = c.crypto.generate_root_signer_capability_v01(root_id=i.ROOTS[role])
    keys = c.crypto.build_trusted_root_key_set_v01(capabilities=(cap,))
    own=dict(version='green.network08_peer.v01',role=role,root=cap.root_id,
             installation_id=setup['installation_id'],instance='instance:'+uuid.uuid4().hex,
             run_id=directory['run_id'],source_build=build.identity,endpoint=advertised,
             tls_certificate_pem=i.read(folder/'tls_certificate.pem').decode(),
             tls_sha256=setup['tls_sha256'],public_keys=c.crypto.trusted_root_key_set_to_plain_dict_v01(keys))
    i.public(own,build.identity)
    i.save(folder/'public_export.json',own)
    view=dict(role=role,world=own['run_id'],identity=own['installation_id'],stage='WAITING',
              verified=None,lookup=None,error=None,preview=None)
    if role=='pizzeria':
        offer=dict(merchant=own,directory=directory)
        view['exchange']=offer
    else:
        offer=start['offer']
        view['exchange']=own
    def show(**fields):
        view.update(fields)
        m._state(folder/'view.json',view)
    show()
    def read(name):
        return c.decode(i.read(folder/name))
    seq=0
    def step(actions,wait=False):
        nonlocal seq
        while not (folder/f'input_{seq+1}.json').is_file():
            if not wait:return
            time.sleep(.1)
        seq+=1
        data=read(f'input_{seq}.json')
        name=data['action']
        if name=='close':raise t.OwnerStopped()
        try:
            c.require(name in actions,'private_role_action_refused')
            actions[name](data['value'])
        except (ValueError,KeyError,TypeError,OSError,EOFError) as error:
            code=str(error) if re.fullmatch(r'[a-z0-9_]{1,100}',str(error)) else 'private_action_failed'
            m._save(folder/f'refusal_{seq}.json',dict(action=name,code=code))
            show(error=code)
        finally:
            show(completed=seq)

    roster = invitation = None
    def issue(guest):
        nonlocal roster,invitation
        c.require(roster is None,'private_invitation_already_issued')
        i.public(guest,build.identity)
        c.require(guest['role']=='customer' and guest['run_id']==own['run_id'] and guest['installation_id']!=own['installation_id']
                  and guest['tls_sha256']!=own['tls_sha256'],'private_guest_identity')
        roster=dict(version=ROSTER,run_id=own['run_id'],source_build=build.identity,peers=dict(pizzeria=own,customer=guest,drs=directory))
        now=int(time.time())
        invite=dict(version=INVITE,world=own['run_id'],role='customer',guest_sha256=c.sha(guest),
                    merchant_sha256=c.sha(own),nonce=secrets.token_hex(32),issued=now,until=now+1200)
        invitation=c.sign(cap,keys,PURPOSE,invite,c.sha(roster))
        exported=dict(invitation=invitation,roster=roster)
        i.save(folder/'admission.json',exported)
        show(stage='INVITATION_ISSUED',exchange=exported,roster=roster,error=None)
    activated=False
    def activate(_):
        nonlocal activated
        c.require(invitation is not None and int(time.time())<invitation['value']['until'],'private_admission_expired_or_missing')
        activated=True
    def join(value):
        nonlocal roster,invitation,activated
        c.shape(value,('invitation','roster'))
        candidate=value['roster']
        expected=dict(version=ROSTER,run_id=own['run_id'],source_build=build.identity,peers=dict(pizzeria=merchant,customer=own,drs=directory))
        if candidate!=expected:raise ValueError('private_invitation_other_identity')
        envelope=value['invitation']
        invite=c.verify(envelope,merchant['public_keys'],PURPOSE,c.sha(candidate))
        c.shape(invite,('version','world','role','guest_sha256','merchant_sha256','nonce','issued','until'))
        c.hash_value(invite['nonce'])
        c.require((invite['version'],invite['world'],invite['role'],invite['guest_sha256'],invite['merchant_sha256'])==
                  (INVITE,own['run_id'],'customer',c.sha(own),c.sha(merchant)),'private_invitation_exact_identity')
        c.require(type(invite['issued'])==type(invite['until'])==int and invite['issued']<=int(time.time())<invite['until']<=invite['issued']+1200,
                  'private_admission_expired_or_missing')
        i.save(folder/'admission.json',value)
        roster,invitation,activated=candidate,envelope,True
    while not activated:
        step(dict(issue=issue,activate=activate) if role=='pizzeria' else dict(join=join),wait=True)
    for peer,data in roster['peers'].items():
        if peer!=role:i.save(folder/'trusted'/(peer+'.json'),data)
    i.save(folder/'public_peers.json',roster)
    material=i.CheckedTransportMaterial.acquire(folder,roster,own,build.identity,
        expected_setup=setup,private=True,advertised=advertised)
    scene=m.QUOTE_ONLY
    policy=m.policies(roster['peers']['pizzeria']['public_keys'],transport_binding=c.sha(roster),scene=scene)
    now=int(time.time());expires=invitation['value']['until']
    c.require(now<expires,'private_admission_expired_or_missing')
    grant=dict(root=cap.root_id,process_id=os.getpid(),run_id=own['run_id'],policy=policy,contexts=m.contexts(scene=scene),
               key_id=cap.key_id,public_config_sha256=c.sha(roster),issued_at=now,valid_until=expires,
               menu_work_source_sha256=json.loads(build.manifest_bytes)['pins']['app/game_menu_work.py'],
               provider_calls_allowed=0,orders_allowed=0,payments_allowed=0)
    m._save(folder/'grant.json',grant)
    m.bind_owner_scope(folder,grant,transport_material=material)
    context=t.Context(folder,roster,own,cap,keys,capture_plaintext=False)
    network.connects={t.peer_endpoint(directory)}
    if role=='customer':network.connects.add(t.peer_endpoint(merchant))
    show(stage='CONNECTED',expires=expires,exchange=None,roster=None,error=None)
    if role=='pizzeria':
        produce(build,folder,context,policy,scene,show,step)
    else:
        receive(folder,context,policy,scene,show,step)


def produce(build,folder,context,policy,scene,show,step):
    from app import network08_menu as m, network08_transport as t, network08_identity as i
    from app.network10_scene import OwnerScene
    from app.free_play_quote import initial_catalogue
    c=m.c
    def event(label,value):
        if label=='source_published':
            m._save(folder/('published_'+str(value['revision'])+'.json'),value)
    owner=m.Producer(folder,context.cap,context.keys,{},event,scene=scene)
    owner.discovery=t.DiscoveryClient(context,context.cap,context.keys,'pizzeria')
    owner_view=OwnerScene(owner,policy['producer'])
    def display():
        value=owner_view.snapshot()
        show(stage='READY',merchant=value,preview=None,error=None)
    pending=None
    def preview(value):
        nonlocal pending
        m.current_owner_scope()
        price=value['minor']
        c.require(type(price) is int and 100<=price<=100000 and owner_view.snapshot()['revision']==2,'private_menu_preview')
        items=owner_view.snapshot()['items']
        pending=dict(previous_revision=2,items=[dict(row,unit_price_minor=price) if row['item']=='mushroom' else row for row in items])
        m.pure.compute('catalogue_offer',dict(items=pending['items'],revision=3,currency='GAME_EUR',bank_root='root:radik:game_bank'))
        show(preview=dict(mushroom_minor=price,digest=c.sha(pending)),error=None)
    def publish(value):
        m.current_owner_scope()
        c.require(pending is not None and value=={'digest':c.sha(pending)},'private_exact_preview_required')
        owner_view.command('publish',pending)
        display()
    def revoke(_):
        i.save(folder/'revoked.json',dict(world=context.config['run_id'],role='customer'))
        show(stage='REVOKED')
        raise t.OwnerStopped()
    with socket.socket() as listener:
        bind=i.load_setup(folder,build.identity)['bind']
        listener.bind((bind['host'],bind['port']))
        listener.listen(4)
        m._save(folder/'menu_inputs/1.json',dict(item='pepperoni',revision=1,currency='GAME_EUR',unit_price_minor=1350,bank_root='root:radik:game_bank'))
        m._save(folder/'menu_inputs/2.json',initial_catalogue('root:radik:game_bank'))
        owner.build(1,policy['producer'])
        owner.build(2,policy['producer']);display()
        owner.serve(t.GateServer(listener,context,owner_step=lambda:step(dict(preview=preview,publish=publish,revoke=revoke))),
             dict(own_policy=policy['producer'],requester_policy=policy['recipient'],peer_keys=context.config['peers']['customer']['public_keys'],
                  contexts=m.contexts(scene=scene)),1)


def receive(folder,context,policy,scene,show,step):
    from app import network08_menu as m, network08_transport as t
    c=m.c
    m._save(folder/'scenario.json',dict(quantity=1))
    recipient=m.Recipient(folder,context.cap,context.keys,dict(own_policy=policy['recipient']),t.GateClient(context),1,None,scene=scene)
    directory=t.DiscoveryClient(context,context.cap,context.keys,'customer')
    def discover(_):
        m.current_owner_scope()
        show(lookup=None,stage='LOOKING_UP',error=None)
        try:
            directory.send('DISCOVER',dict(revision='CURRENT'))
            found=directory.receive()
        except (OSError,EOFError,ValueError):
            show(stage='DIRECTORY_UNAVAILABLE',error='directory_unavailable')
            return
        c.require(found['kind']=='FOUND','private_current_reference_missing')
        descriptor=found['value']['descriptor']
        pointer=recipient.current_pointer(descriptor);revision=pointer['source_revision']
        decision=m._review(m.ROOT_B,'private_directory_lookup',found['value'],dict(signed_directory=True,signed_pointer=True,pinned_route=True))
        c.require(decision[2].decision=='ACCEPT','private_customer_root_refused')
        show(lookup=dict(revision=revision,body_sha256=pointer['body_sha256']),stage='READING_MERCHANT')
        task=m.MENU_TASKS[revision] if view_revision(folder)!=revision else m.MENU_QUOTE_TASKS[revision]
        try:
            request,status=recipient.status(descriptor,task)
            response=recipient.io(request)
        except (OSError,EOFError):
            show(stage='MERCHANT_UNAVAILABLE',error='merchant_unavailable')
            return
        c.require(response['kind']=='BUNDLE','private_merchant_bundle_required')
        record=dict(descriptor=descriptor,request=request,status=status,bundle=response['value'])
        checked=recipient.check(record);body=record['bundle']['body']
        m.exchange.Budget(folder/'budgets'/(task+'.json'),task).received_body(len(c.canonical(body)))
        proof=c.check_bundle(response['value'],descriptor,request,status,recipient.policy,int(time.time()),
            m._read(recipient.store.path)['highwater'],recipient.store.conflicts(),profile=m.profile())
        recipient.store.import_body(proof,pointer);recipient.remember_current(pointer)
        name=f'read_{time.monotonic_ns()}.json'
        m._save(folder/name,dict(record=record,discovery=found['value'],checked=checked,review=m.native.root_plain(decision)))
        show(stage='VERIFIED',verified=dict(revision=revision,body_sha256=checked['body_sha256'],
             items=body['offer']['items'],publisher=pointer['publisher_root_id'],record=name),error=None)
    while True:step(dict(discover=discover),wait=True)


def view_revision(folder):
    v=json.loads((folder/'view.json').read_bytes()).get('verified')
    return None if v is None else v['revision']


def main():
    folder=Path(sys.argv[1]).absolute()
    start=json.loads(sys.stdin.readline(60000))
    entry=runpy.run_path(str(ROOT/'config/pilot_cli.py'),run_name='private_menu_source_entry')
    build=entry['admit_sources']();entry['enter_environment'](build)
    # Public identity enrollment uses the pinned native public signer API.
    from config import menu_cli
    menu_cli.install_native(build)
    from app import network08_transport as transport, network08_menu as menu
    try:work(build,folder,start)
    except transport.OwnerStopped:
        if (folder/'view.json').exists():
            old=menu._read(folder/'view.json')
            menu._state(folder/'view.json',dict(old,stage='REVOKED' if old['stage']=='REVOKED' else 'CLOSED',
                exchange=None,roster=None))
        menu._save(folder/'closure.json',dict(closed=True,provider_calls=0,orders=0,payments=0,tickets=0))


if __name__=='__main__':main()
