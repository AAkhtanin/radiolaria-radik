"""Fresh qualified bank Host, followed by one order-bound installed fee use."""
from dataclasses import replace
import hashlib
import time

from . import bank_native_preview as n, bank_tariff_work as common, bank_tariff_exam as exam
from . import settlement_tariff as tariff, wallet_quote_contract as cart
from . import pilot_growth_worker, stage08_worker_route
from config import stage07_io as io

ROOT=tariff.p.BANK_ROOT


def amount(inputs):
    return common.values(inputs)


def parent(invocation):
    values=amount(invocation.inputs)
    exam.gross(values['gross'])
    n.require(0<=values['fee']<=values['gross'],'settlement_fee_outside_gross')
    return common.fields(('net','INTEGER',values['gross']-values['fee']),('order_hash','TEXT',values['order_hash']))


def checked_output(definition,invocation,outputs):
    valid=outputs==parent(invocation)
    return common.firewall.build_capability_validation_evidence_v01(definition=definition,values=outputs,
        invocation_id=invocation.invocation_id,valid=valid,reason_codes=() if valid else ('settlement_projection',))


class Routes:
    def __init__(self,build,root,world,*,shared=False):
        self.build=build
        self.world=world
        self.task='task:bank:settlement:'+world.split(':')[-1]
        self.root=root/'tariff_native'
        self.root.mkdir(mode=0o700)
        self.routes=[]
        self.all_routes=[]
        self.groups=0
        for label in (('exam','fee','sale_exam') if shared else ('exam','fee')):
            folder=self.root/label; folder.mkdir(mode=0o700)
            def emit(stage,body,folder=folder):
                return io.save(folder/(stage+'.json'),body)
            self.routes.append(pilot_growth_worker.build_worker_route(build,folder,self.task,world,emit,bank_workers=1))

        self.all_routes.extend(self.routes)

    def next_group(self):
        # Reuse the verified launch manifest. Each execution still has its own
        # fresh, single-use worker observer and operation evidence directory.
        from types import SimpleNamespace
        self.groups+=1
        n.require(self.groups<=24,'tariff_worker_budget')
        folder=self.root/f'round_{self.groups}'
        folder.mkdir(mode=0o700)
        workers=[]
        for label,template in zip(('exam','fee','sale_exam'),self.routes):
            sub=folder/label
            sub.mkdir(mode=0o700)
            def emit(stage,body,sub=sub):
                return io.save(sub/(stage+'.json'),body)
            worker=stage08_worker_route.WorkerRoute(folder=sub/'worker',manifest_ref=template.manifest_ref,
                operation_id=template.operation_id,deadline_ns=None,evidence_sink=emit,bank_workers=1,
                span_id=template.span_id)
            workers.append(worker)
        self.all_routes.extend(workers)
        return SimpleNamespace(build=self.build,root=folder,routes=workers,task=self.task)

    def permits(self,args):
        route=stage08_worker_route._ACTIVE
        # The route's independent audit hook also checks the pinned native caller,
        # input, environment, receipts and remaining launch count before spawn.
        return route is not None and any(route is r for r in self.all_routes) and route.entered and not route.observed and (
            args[1]==[route.manifest['interpreter'],'-B','-m','hedgehog.wasm_pure_worker_v01']
            and args[0]==route.manifest['interpreter'] and args[2] is None and args[3]==route.environment)


class Machine:
    def __init__(self,routes,offer,current,*,shared=False):
        self.offer,self.task,self.routes,self.current=offer,routes.task,routes,current
        self.used=False
        self.shared=shared
        cap=self.admit_parent()
        self.machine=n.Preview(self.task,offer,current,offer['valid_until'],sale_gross=cart.PRICE,sale_parent=cap,sale_root=ROOT)
        m=self.machine
        module=(routes.build.code_root/'config/live_bank_fee_v02.wasm').read_bytes()
        n.require(len(module)==95 and hashlib.sha256(module).hexdigest()==tariff.MODULE,'settlement_module_origin')
        self.module=module=tariff.module_bytes(module,offer['terms']['rate_bps'])
        self.digest=offer['terms']['wasm_sha256']
        n.require(hashlib.sha256(module).hexdigest()==self.digest,'tariff_module_offer_origin')
        report=m.examine(module,routes.routes[0],source_format='wasm')
        n.require(report['status']=='ACCEPTED' and report['module_sha256']==self.digest
            and report['trials']==8000 and not report['mismatch_count'] and m.package.wasm==module,'settlement_local_exam')
        resolution=m.install()
        self.qualification=dict(offer=offer,module_sha256=self.digest,task=self.task,need=m.need.need_id,
            before=m.before,after=m.catalogue(),resolution=resolution,exam=report,
            origins=n.native_origins(routes.build),author_calls=0)
        io.save(routes.root/'qualification.json',self.qualification)

    @staticmethod
    def admit_parent():
        # Live callback custody belongs to one Host, even for the same code.
        return common.admission('settlement_parent',(('fee','INTEGER'),('gross','INTEGER'),('order_hash','TEXT')),
            (('net','INTEGER'),('order_hash','TEXT')),parent,'host:'+ROOT,validators=(common.check_inputs,checked_output))

    def advance(self,m,next_work,args):
        return n.work.advance_work_program_v01(next_work.program,**args,host_map={ROOT:m.host},
                results=next_work.results,continuation_context=m.context())

    def run(self,order,applied):
        m=self.machine
        m.check()
        if self.shared and self.used:
            self.routes=self.pool.next_group()
        n.require((self.shared or not self.used) and applied['offer']==self.offer and order['run_id']==self.offer['world']
                  and (1<=order['amount_minor']<=cart.PRICE if self.shared else order['amount_minor']==cart.PRICE),'tariff_order_scope')
        self.used=True
        gross=order['amount_minor'];order_hash=tariff.c.sha(order)
        if self.shared:
            # The missing-need trigger binds the observed input value. The
            # tariff approval is corpus-wide, but its sample need is not a sale need.
            m=n.Preview(self.task,self.offer,self.current,self.offer['valid_until'],sale_gross=gross,
                        sale_parent=self.admit_parent(),sale_root=ROOT)
            proof=m.examine(self.module,self.routes.routes[2],source_format='wasm')
            n.require(proof['status']=='ACCEPTED' and proof['module_sha256']==self.digest
                      and proof['trials']==8000 and proof['mismatch_count']==0,'tariff_exact_sale_exam')
            resolution=m.install()
            io.save(self.routes.root/'exact_sale_qualification.json',dict(order_sha256=order_hash,
                need=m.need.need_id,observed_gross=m.need.input_value,exam=proof,resolution=resolution))
        resolved=n.lookup(m.host,m.package,m.need,m.terms,self.digest)
        trigger=n.work.build_pure_missing_trigger_v01(m.context(),need=m.need,resolution=resolved)
        before=m.initial.program.candidate
        first=next(i for i in before.items if i.work_id=='fee-first')
        item=replace(first,definition_id=resolved.definition_id,inputs=(
            n.literal('package_ref','REFERENCE',m.package.package_id),n.literal('value','INTEGER',gross)))
        consumer=common.item('bank-settlement',m.consumer.definition.definition_id,(
            m.edge('fee','fee-first','value'),n.literal('gross','INTEGER',gross),n.literal('order_hash','TEXT',order_hash)),('fee-first',))
        consumer=replace(consumer,owning_root_id=ROOT)
        args=dict(m.common,catalogue=m.host.admitted_catalogue)
        next_work=n.work.revise_work_program_v01(m.context(),previous_revision_id=before.revision_id,trigger=trigger,
            items=(item,consumer),budget=n.work.WorkBudgetV01(2,0,0,2,0),**args)
        n.require(next_work.status=='ACTIVE','tariff_revise')
        route=self.routes.routes[1]
        with route:
            final=self.advance(m,next_work,args)
            n.require(final.status=='COMPLETED','tariff_native_completion')
            guest,=m.host.pure_guest_evidence
            route.observe((guest.worker_result,))
        n.require(n.work.validate_work_continuation_outcome_v01(final,context=m.context(),**args)==(True,())
            and n.pure.validate_pure_guest_evidence_v01(guest,host=m.host),'tariff_native_outcome')
        rows={r.work_id:r for r in final.results}
        child=rows['fee-first'];consumer=rows['bank-settlement']
        fee=amount(child.result.output)['value']
        n.require(guest.native_result_id==child.result.result_id and child.invocation.admission_id==resolved.admission_id
            and guest.worker_result.wasm==m.package.wasm and guest.worker_result.trials[0][:2]==(gross,fee)
            and guest.native_result_id in {r.source_artifact_id for r in consumer.consumed_fields}
            and amount(consumer.result.output)==dict(net=gross-fee,order_hash=order_hash),'tariff_consumption')
        result=dict(task=self.task,order_sha256=order_hash,module_sha256=self.digest,qualification=tariff.c.sha(self.qualification),
            admission=resolved.admission_id,revision=next_work.program.candidate.revision_id,
            guest=child.result.result_id,parent=consumer.result.result_id,gross=gross,fee=fee,net=gross-fee)
        io.save(self.routes.root/'order_use.json',dict(result=result,rows=n.plain(final.results),worker=route.observation_ref))
        m.check()
        return result
