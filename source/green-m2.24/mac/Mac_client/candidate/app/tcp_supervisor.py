"""Owner convenience only: independent execs, public provisioning, owned closure."""
import json
import os
from pathlib import Path
import subprocess
import time
from config import tcp_cli


def run(build,root,*,controlled=False):
    root=tcp_cli.prepare(build,root);children={};logs={};closures=[];primary=None
    interpreter=str(build.code_root/'.venv-pilot/bin/python');entry=str(build.code_root/'config/tcp_cli.py')
    try:
        for role in ('drs','pizzeria','customer'):
            log=(root/(role+'.console.private')).open('w');err=(root/(role+'.stderr.raw')).open('w')
            command=[interpreter,'-I','-S','-B',entry,'--role',role,'--experiment',str(root)]
            if controlled and role=='customer':command.append('--controlled')
            child=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=log,stderr=err,cwd=build.code_root,
                start_new_session=True,close_fds=True)
            log.close();err.close();children[role]=child;logs[role]=command
        def wait_for(path):
            while not path.exists():
                if any(p.poll() is not None for p in children.values()):raise ValueError('tcp_owner_child_ended_during_preparation')
                time.sleep(0.1)
        for role in children:wait_for(root/role/'public_identity.json')
        config=tcp_cli.provision(build,root)
        wait_for(root/'pizzeria/source_published_1.json')
        receipt=dict(version='green.tcp_independent_launch.v01',source_build=build.identity,
            process_ids={r:p.pid for r,p in children.items()},commands=logs,stdin='DEVNULL',pass_fds=[],
            topology='DIRECT_LOOPBACK_TCP; SUPERVISOR_PROVISIONS_PUBLIC_IDENTITIES_ONLY',public_config=config)
        tcp_cli.save(root/'launch_receipt.json',receipt)
        if controlled:
            tcp_cli.save(root/'customer/fetch_first.json',dict(owner_control=True))
            wait_for(root/'customer/first_draft_ready.json');tcp_cli.control(root,'pizzeria','PUBLISH_REVISION_2')
            wait_for(root/'pizzeria/source_published_2.json');tcp_cli.save(root/'customer/fetch_next.json',dict(owner_control=True))
        else:
            path=root/'customer.console.private'
            while True:
                lines=path.read_text().splitlines();urls=[x for x in lines if 'local reopen link http://127.0.0.1:' in x]
                if urls:print(urls[-1],flush=True);break
                if children['customer'].poll() is not None:raise ValueError('tcp_green_ended_before_ui')
                time.sleep(0.1)
            print('Publisher update: '+interpreter+' -I -S -B '+entry+' --experiment '+str(root)+' --target pizzeria --control PUBLISH_REVISION_2',flush=True)
            print('Quit Green closes only the customer. This owner launcher then requests its own services to stop.',flush=True)
        code=children['customer'].wait()
        if code!=0:raise ValueError('tcp_customer_failed')
    except BaseException as error:
        primary=dict(error_class=type(error).__name__,code=str(error));tcp_cli.save(root/'first_failure.json',primary)
    finally:
        # No unknown business operation is retried. Stop is an independent local
        # owner cleanup command, never an inter-participant CLOSE request.
        for role in ('customer','pizzeria','drs'):
            if role in children and children[role].poll() is None and (root/role/'public_identity.json').exists():
                if not(root/role/'owner_stop.json').exists():tcp_cli.control(root,role,'STOP')
        for role,child in children.items():
            code=child.wait()
            try:os.killpg(child.pid,0);closed=False
            except ProcessLookupError:closed=True
            closures.append(dict(role=role,pid=child.pid,exit_code=code,reaped=True,group_closed=closed))
        tcp_cli.save(root/'closure.json',dict(processes=closures,all_reaped=all(x['reaped'] and x['group_closed'] for x in closures)))
    status='PASS_LOOPBACK_TCP_MENU' if primary is None and all(x['exit_code']==0 for x in closures) else 'FAILED_NO_AUTOMATIC_RETRY'
    result=dict(status=status,source_build=build.identity,processes=closures,primary=primary,controlled_owner_inputs=controlled,
        model_calls=0,provider_calls=0,orders=0,payments=0,bank_effects=0,kitchen_effects=0)
    if status=='PASS_LOOPBACK_TCP_MENU':
        try:
            customer=json.loads((root/'customer/result.json').read_bytes());result['drafts']=customer['drafts']
            if [d['output']['amount_minor'] for d in result['drafts']]!=[2400,3000]:raise ValueError('tcp_two_received_prices_required')
            result.update(native_pure_work=4,transport_scope=customer['transport_scope'])
        except BaseException as error:
            status='FAILED_NO_AUTOMATIC_RETRY';primary=dict(error_class=type(error).__name__,code=str(error))
            if not(root/'first_failure.json').exists():tcp_cli.save(root/'first_failure.json',primary)
            result.update(status=status,primary=primary)
    tcp_cli.save(root/'result.json',result);print(json.dumps(dict(status=status,root=str(root)),sort_keys=True),flush=True)
    return 0 if status=='PASS_LOOPBACK_TCP_MENU' else 1
