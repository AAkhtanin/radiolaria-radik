"""Supervise a private four-owner-process game; distinct confirmations and same-owner kitchen restart."""
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import time
import uuid
import signal
from contextvars import ContextVar

# A supervisor may only shorten its own process lifetime.
cancellation = ContextVar("game_cancellation", default=None)

from .menu_supervisor import save


def run(build,folder,notify=None,wait_control=None,*,controlled=False,run_id=None,historical_probe=None,entry_cli="config/fulfillment_cli.py"):
    from config import pilot_genesis as g
    g.recheck_build(build);folder=Path(folder).absolute()
    if folder.exists() or folder.is_relative_to(build.code_root):raise ValueError('game_fresh_owned_run')
    folder.mkdir(parents=True,mode=0o700);run_id=run_id or 'gameshift:'+uuid.uuid4().hex;start=time.monotonic_ns()
    g.require(type(run_id) is str and run_id.startswith('gameshift:') and len(run_id)==42
        and all(x in '0123456789abcdef' for x in run_id[10:]),'world_run_identity')
    g.require(entry_cli in ('config/fulfillment_cli.py','config/world_cli.py'),'world_finite_entry')
    if historical_probe is not None:
        (folder/'bank').mkdir(mode=0o700)
        save(folder/'bank/historical_request_probe.json',historical_probe)
    processes={};threads=[];fds=set();messages=queue.SimpleQueue();events=[];pending=[];done=set();closures=[];primary=None;cancelled=False
    def emit(label,**body):
        value=dict(sequence=len(events)+1,label=label,monotonic_ns=time.monotonic_ns(),**body);events.append(value)
        with (folder/'events.jsonl').open('a') as stream:stream.write(json.dumps(value,sort_keys=True)+'\n')
        if notify:notify(value)
    def pair():
        ar,bw=os.pipe();br,aw=os.pipe();fds.update((ar,bw,br,aw));return (ar,aw),(br,bw)
    menu_a,menu_b=pair();drs_a,a_drs=pair();drs_b,b_drs=pair();merchant_a,merchant_b=pair()
    bank1,customer1=pair();bank2,customer2=pair();kitchen1,cook1=pair();kitchen2,cook2=pair()
    actors={'pizzeria':(*menu_a,*a_drs,*merchant_a),'customer':(*menu_b,*b_drs,*customer1,*customer2,*merchant_b,*cook1,*cook2),
        'drs':(*drs_a,*drs_b),'bank1':bank1,'kitchen1':kitchen1}
    def observe(name,child):
        try:
            for raw in child.stdout:
                with (folder/(name+'.stdout.jsonl')).open('a') as stream:stream.write(raw)
                try:value=json.loads(raw)
                except ValueError:value=dict(kind='UNEXPECTED_STDOUT')
                messages.put((name,value))
        finally:
            messages.put((name,dict(kind='PROCESS_EOF')))
    def active():
        if cancellation.get() and cancellation.get().is_set():
            raise InterruptedError("game_parent_cancelled")
    def spawn(name,descriptors):
        active()
        role='bank' if name.startswith('bank') else ('kitchen' if name.startswith('kitchen') else name);epoch=2 if name in ('bank2','kitchen2') else 1
        own=folder/role;own.mkdir(mode=0o700,exist_ok=True)
        command=[str(build.code_root/'.venv-pilot/bin/python'),'-I','-S','-B',str(build.code_root/entry_cli),
            '--role',role,'--epoch',str(epoch),'--folder',str(own),'--fds',','.join(map(str,descriptors))]
        stderr=(folder/(name+'.stderr.jsonl')).open('w')
        try:
            child=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=stderr,text=True,
            pass_fds=descriptors,start_new_session=True,cwd=build.code_root)
            processes[name]=child
        finally:stderr.close()
        t=threading.Thread(target=observe,args=(name,child));t.start();threads.append(t)
        emit('process_started',name=name,role=role,pid=child.pid,pgid=os.getpgid(child.pid),store=str(own))
        return child
    def expect(name,kind):
        while True:
            for index,(who,value) in enumerate(pending):
                if (who,value.get('kind'))==(name,kind):return pending.pop(index)[1]
            active()
            try:
                who,value=messages.get(timeout=.1)
            except queue.Empty:
                continue
            emit('owner_event',name=who,event=value)
            if value.get('kind')=='DONE':done.add(who)
            if value.get('kind')=='PROCESS_EOF' and who in done:continue
            if value.get('kind') in ('PROCESS_EOF','UNEXPECTED_STDOUT'):raise ValueError('game_child_ended_before_'+kind.lower())
            if (who,value.get('kind'))==(name,kind):return value
            pending.append((who,value))
    def send(name,value):
        processes[name].stdin.write(json.dumps(value)+'\n');processes[name].stdin.flush()
    def terminate():
        # Group leaders are our own still-unreaped session children. Only
        # cancellation and failure enter cleanup. No useful work deadline.
        for sig,grace in ((signal.SIGTERM,1),(signal.SIGKILL,1)):
            for child in processes.values():
                if child.poll() is None:
                    try:os.killpg(child.pid,sig)
                    except ProcessLookupError:pass
            end=time.monotonic()+grace
            while any(x.poll() is None for x in processes.values()) and time.monotonic()<end:
                time.sleep(.02)
    def reap(name):
        child=processes[name]
        if any(row['name']==name for row in closures):return
        while child.poll() is None:
            try:
                active()
                child.wait(timeout=.1)
            except subprocess.TimeoutExpired:
                continue
            except InterruptedError:
                terminate()
                break
        code=child.wait()
        try:os.killpg(child.pid,0);closed=False
        except ProcessLookupError:closed=True
        closures.append(dict(name=name,pid=child.pid,exit_code=code,reaped=True,group_closed=closed))
    def command(prompt,kind):
        if controlled:
            value=dict(kind='CONFIRM',intent=prompt) if kind=='CONFIRM' else dict(kind='RECONCILE',order_id=prompt['order_id'])
        else:
            if wait_control is None:raise ValueError('game_explicit_owner_control_required')
            value=wait_control()
        if value==dict(kind='STOP'):return value
        if kind=='CONFIRM':g.require(value==dict(kind='CONFIRM',intent=prompt),'game_supervisor_confirm_binding')
        else:g.require(value==dict(kind='RECONCILE',order_id=prompt['order_id']),'game_supervisor_reconcile_binding')
        return value
    try:
        for name,descriptors in actors.items():spawn(name,descriptors)
        for fd in tuple(fds):
            if fd not in (*bank2,*kitchen2):os.close(fd);fds.remove(fd)
        anchors={}
        for name in actors:
            public=expect(name,'PUBLIC_KEYS');role='bank' if name=='bank1' else ('kitchen' if name=='kitchen1' else name)
            g.require(public.get('process_id')==processes[name].pid and public.get('role')==role,'game_public_key_process_binding')
            anchors[role]=public['public_keys']
        boot=dict(public_keys=anchors,initial_bank_keys=anchors['bank'],initial_kitchen_keys=anchors['kitchen'],run_id=run_id)
        send('bank1',boot);expect('bank1','READY');send('kitchen1',boot);expect('kitchen1','READY')
        send('drs',boot);expect('drs','READY')
        send('pizzeria',boot);expect('pizzeria','READY');send('customer',boot)
        ready=expect('customer','DRAFT_READY');choice=command(ready['prompt'],'CONFIRM');send('customer',choice)
        if choice['kind']=='STOP':cancelled=True
        else:
            unknown=expect('customer','DELIVERY_UNKNOWN');expect('bank1','DONE');reap('bank1')
            choice=command(unknown['pending'],'RECONCILE')
            if choice['kind']=='STOP':send('customer',choice);cancelled=True
            else:
                spawn('bank2',bank2)
                for fd in bank2:os.close(fd);fds.remove(fd)
                hello=expect('bank2','PUBLIC_KEYS');g.require(hello['process_id']==processes['bank2'].pid,'game_restart_process_binding')
                current=dict(anchors,bank=hello['public_keys']);send('bank2',dict(boot,public_keys=current));expect('bank2','READY')
                rebind=dict(kind='BANK_REBIND',public_keys=hello['public_keys'],epoch=2)
                send('pizzeria',rebind);send('customer',rebind);send('customer',choice)
                expect('customer','RECEIPT_ACCEPTED')
                unknown=expect('customer','KITCHEN_DELIVERY_UNKNOWN');expect('kitchen1','DONE');reap('kitchen1')
                choice=command(unknown['pending'],'RECONCILE')
                if choice['kind']=='STOP':
                    send('customer',choice);cancelled=True
                else:
                    spawn('kitchen2',kitchen2)
                    for fd in kitchen2:os.close(fd);fds.remove(fd)
                    hello=expect('kitchen2','PUBLIC_KEYS')
                    g.require(hello['process_id']==processes['kitchen2'].pid,'kitchen_restart_process_binding')
                    current=dict(current,kitchen=hello['public_keys'])
                    send('kitchen2',dict(boot,public_keys=current));expect('kitchen2','READY')
                    send('customer',dict(kind='KITCHEN_REBIND',public_keys=hello['public_keys'],epoch=2));send('customer',choice)
                    expect('customer','KITCHEN_RECEIPT_ACCEPTED')
                if not cancelled:ready=expect('customer','DRAFT_READY')
                if not cancelled:
                    choice=command(ready['prompt'],'CONFIRM');send('customer',choice)
                    if choice['kind']=='STOP':cancelled=True
                    else:
                        expect('customer','RECEIPT_ACCEPTED');expect('customer','KITCHEN_REFUSED')
        expect('customer','DONE')
        for name in processes:
            if name not in done:expect(name,'DONE')
    except BaseException as error:
        primary=dict(error_class=type(error).__name__,code=error.args[0] if type(error) is ValueError and error.args else None)
        save(folder/'first_failure.json',primary)
    finally:
        if primary:terminate()
        for fd in tuple(fds):os.close(fd)
        for child in processes.values():
            try:child.stdin.close()
            except (OSError,BrokenPipeError):pass
        for name in processes:reap(name)
        for thread in threads:thread.join()
        save(folder/'closure.json',dict(processes=closures,all_reaped=all(r['reaped'] and r['group_closed'] for r in closures)))
    result=dict(version='green.pizzeria_fulfillment_result.v01',run_id=run_id,build_id=build.identity,primary=primary,
        status='FAILED_NO_AUTOMATIC_RETRY' if primary or any(r['exit_code'] for r in closures) else
            ('CLOSED_BY_OPERATOR_NO_RETRY' if cancelled else 'PASS_PIZZERIA_FULFILLMENT_ROUTE'),
        processes=closures,elapsed_ns=time.monotonic_ns()-start,controlled_owner_input=controlled,
        model_calls=0,auth_calls=0,provider_calls=0,real_bank_actions=0,real_orders=0,bank_fulfillment=False,cooking=False,handover=False,delivery=False)
    if result['status']=='PASS_PIZZERIA_FULFILLMENT_ROUTE':
        customer=json.loads((folder/'customer/fulfillment_result.json').read_bytes());bank=json.loads((folder/'bank/epoch_2_result.json').read_bytes())
        first=json.loads((folder/'bank/epoch_1_result.json').read_bytes());merchant=json.loads((folder/'pizzeria/game_result.json').read_bytes())
        state=bank['snapshot']['account'];g.require(state==first['snapshot']['account'] and state['debits']==1
            and state['balance_minor']==600,'game_final_economic_state')
        g.require(len(customer['orders'])==2 and [r['state'] for r in customer['receipts']]==['POSTED','REFUSED']
            and len(merchant['notices'])==2,'game_final_owner_outcomes')
        duplicates=json.loads((folder/'customer/duplicate_controls.json').read_bytes())
        g.require(duplicates['original_receipt_sha256']==duplicates['duplicate_receipt_sha256'],'game_exact_duplicate_receipt')
        kitchen=json.loads((folder/'kitchen/epoch_2_result.json').read_bytes())['snapshot']
        first_kitchen=json.loads((folder/'kitchen/epoch_1_result.json').read_bytes())['snapshot']
        g.require(kitchen['counts']==first_kitchen['counts']==dict(tickets=1,reservations=1)
            and kitchen['orders'][0]==first_kitchen['orders'][0] and len(customer['kitchen_receipts'])==1,
            'kitchen_final_exact_recovery_and_count')
        result.update(kitchen_tickets=1,kitchen_native_effects=1,kitchen_receipts=customer['kitchen_receipts'],
            kitchen_effect_scope='SIMULATED_TICKET_RECEIVED_NOT_COOKED',initial_balance_minor=3000,final_balance_minor=state['balance_minor'],game_debits=state['debits'],
            native_work_count=len(list(folder.glob('*/revision_*/native_work.json'))),native_bank_effects=1,
            orders=customer['orders'],accepted_receipts=customer['receipts'],drafts=customer['drafts'],
            duplicate_controls=duplicates,merchant_observations=[row['observed_state'] for row in merchant['notices']])
    save(folder/'result.json',result);emit('game_finished',status=result['status']);return result


def browser(build,project):
    from .pilot_browser import run_browser
    from .pilot_airfare_example import SOURCES
    from config import pilot_genesis as g
    project=Path(project).absolute();g.require(not project.is_relative_to(build.code_root),'game_browser_store_outside_kit')
    project.mkdir(parents=True,exist_ok=True,mode=0o700)
    names=('index.html','cockpit.css','cockpit.js','station_plant.js','station_capture.js','station_desk.js','station_overview.js','station_recording.json')
    assets={name:g.read(build.code_root,'support/browser/'+name) for name in names};sheets={name:g.read(build.code_root,name) for name in SOURCES}
    def unavailable(*_):raise ValueError('game_entry_has_no_model_installation')
    def exchange(notify,wait):return run(build,project/('game_'+uuid.uuid4().hex),notify,wait)
    return run_browser(project,[],assets,sheets,int(time.time())+86400,6,unavailable,unavailable,open_browser=False,
        build_id=build.identity,approved_build=build,game_exchange=exchange)
