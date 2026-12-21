"""Finite owner refresh accounting; no AUTH, private reads or imports at load."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time

ROOT = None  # Legacy refresh fixtures are unavailable in this portable kit.
KEY = object()
CLOSING_ALLOWANCE_NS = 2_000_000_000


def boot_identity():
    """Read the current Darwin boot session; never infer reboot from a clock."""
    import ctypes
    import sys
    require(sys.platform == 'darwin', 'stage08_refresh_boot_identity_unavailable')
    libc = ctypes.CDLL(None, use_errno=True)
    query = libc.sysctlbyname
    query.argtypes = [ctypes.c_char_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t),
        ctypes.c_void_p, ctypes.c_size_t]
    query.restype = ctypes.c_int
    value = ctypes.create_string_buffer(64)
    size = ctypes.c_size_t(len(value))
    require(query(b'kern.bootsessionuuid', value, ctypes.byref(size), None, 0) == 0
        and 1 <= size.value <= len(value), 'stage08_refresh_boot_identity_unavailable')
    raw = bytes(value[:size.value])
    require(raw.endswith(b'\0') and b'\0' not in raw[:-1], 'stage08_refresh_boot_identity_shape')
    identity = raw[:-1].decode('ascii').lower()
    require(re.fullmatch('[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', identity),
        'stage08_refresh_boot_identity_shape')
    return dict(provider='DARWIN_KERN_BOOTSESSIONUUID', value=identity)


def valid_boot_identity(value):
    return type(value) is dict and set(value) == {'provider', 'value'} \
        and value['provider'] == 'DARWIN_KERN_BOOTSESSIONUUID' and type(value['value']) is str \
        and re.fullmatch('[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', value['value']) is not None


def require(value, code):
    if not value:raise ValueError(code)


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()+b'\n'


def owned(project, relative):
    require(type(relative) is str and relative and not relative.startswith('/')
        and '\\' not in relative and all(p not in ('', '.', '..') for p in relative.split('/')),
        'stage08_refresh_path')
    result = Path(project)
    require(result.is_absolute() and result.resolve(strict=True) == result, 'stage08_refresh_project')
    for part in relative.split('/'):
        result /= part
        require(not result.is_symlink(), 'stage08_refresh_symlink')
    return result


def read(project, relative):
    path = owned(project, relative)
    fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 65536,
            'stage08_refresh_file_bound')
        raw = stream.read(before.st_size+1)
        after = os.fstat(stream.fileno())
    require(len(raw) == before.st_size and (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)
        == (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns), 'stage08_refresh_file_changed')
    return raw


def validate_policy(policy, *, owner_operation_id, operation_seconds):
    require(type(owner_operation_id) is str and re.fullmatch(
        '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', owner_operation_id),
        'stage08_refresh_operation')
    expected = dict(schema=('radik.stage08.refresh_policy.v02' if operation_seconds is None else
            'radik.stage08.refresh_policy.v01'), owner_operation_id=owner_operation_id,
        maximum_refresh_attempts=2, maximum_refresh_seconds=60, operation_seconds=operation_seconds,
        automatic_retry=False, refresh_on_expiry_only=True, allow_interactive_authorization=False,
        connection_binding='KEEP_EXISTING_CONNECTION_HOST_CLIENT_SUBJECT',
        ledger_path='state/stage08_refresh_operations/'+owner_operation_id.replace('-','')+'.json')
    if operation_seconds is None:
        expected['authorization_phases'] = ['BEFORE_OWNER_RESERVATION', 'OWNER_SESSION']
    require(type(policy) is dict and policy == expected
        and (operation_seconds is None or type(operation_seconds) is int and operation_seconds == 7800)
        and type(policy.get('maximum_refresh_attempts')) is int
        and type(policy.get('maximum_refresh_seconds')) is int,
        'stage08_refresh_policy_scope')
    return dict(policy)


def read_policy(project, ref, *, owner_operation_id, operation_seconds, consent):
    require(type(ref) is dict and set(ref)=={'path','sha256','size_bytes'}
        and type(ref['size_bytes']) is int and type(consent) is str
        and re.fullmatch('[0-9a-f]{64}',consent) and ref['sha256']==consent,
        'stage08_refresh_explicit_consent')
    raw = read(project,ref['path'])
    require(len(raw)==ref['size_bytes'] and hashlib.sha256(raw).hexdigest()==consent,
        'stage08_refresh_policy_changed')
    return validate_policy(json.loads(raw), owner_operation_id=owner_operation_id,
        operation_seconds=operation_seconds)


class RefreshController:
    """One shared controller for entry, catalog and every role of one operation."""
    def __init__(self, project, policy, policy_ref, started_ns, deadline_ns, clock, guard, emit, mode, *, key, authorization_phase=None, ledger_path=None, prefix_attempts=0, prefix_debited_ns=0):
        require(key is KEY and mode in ('OWNER','ISOLATED_REFRESH_FIXTURE'), 'stage08_refresh_constructor')
        self.project,self.policy,self.policy_ref=Path(project),dict(policy),dict(policy_ref)
        require(type(started_ns) is int and (deadline_ns is None and policy['operation_seconds'] is None
            or type(deadline_ns) is int and deadline_ns>started_ns), 'stage08_refresh_clock_binding')
        self.started_ns,self.deadline_ns,self.clock=started_ns,deadline_ns,clock
        self.guard,self.emit,self.mode=guard,emit,mode
        self.authorization_phase = authorization_phase or mode
        require(type(prefix_attempts) is int and 0 <= prefix_attempts <= 2
            and type(prefix_debited_ns) is int and prefix_debited_ns >= 0, 'stage08_refresh_prefix')
        self.prefix_attempts,self.prefix_debited_ns=prefix_attempts,prefix_debited_ns
        self.ledger_path=ledger_path or policy['ledger_path']
        self.record_directory=self.ledger_path.removesuffix('.json')
        self.active=None
        self.failed=False
        self.provider_open=False
        self.entry_ref=None
        self.boot_identity=None
        self.last_observed_ns=started_ns

    @classmethod
    def for_owner(cls, context, *, emit=None):
        from config import stage08_profile
        require(context is stage08_profile.current(context.project) and context.mode=='OWNER'
            and context.owner_admission.get('session_mode','EXAM_INPUT')=='EXAM_INPUT',
            'stage08_refresh_owner_context')
        admission=stage08_profile.require_eligible(context.project)
        policy=read_policy(context.project,admission['refresh_policy_ref'],
            owner_operation_id=admission['owner_operation_id'],
            operation_seconds=admission['limits']['operation_seconds'],consent=admission['refresh_consent'])
        def guard():
            require(context is stage08_profile.current(context.project), 'stage08_refresh_context_changed')
            current=stage08_profile.require_eligible(context.project)
            require(current==admission, 'stage08_refresh_admission_changed')
        controller, state = cls._entry_view(context.project, policy, admission['refresh_policy_ref'],
            context.admission_ref, context.started_ns, time.monotonic_ns, guard, emit, 'OWNER')
        require(not state['recovery_required'], 'stage08_refresh_entry_recovery_required')
        require(state['entry_ref'] is not None and controller.started_ns == context.started_ns,
            'stage08_refresh_child_entry_binding')
        require(state['head']['checkpoint_ref'] is not None
            and controller._ref(state['head']['checkpoint_ref'],state['head']['checkpoint_ref']['path'])['phase']=='AUTH_PREFLIGHT_RETURN',
            'stage08_refresh_child_preflight_checkpoint')
        controller._attach_entry(state['entry_ref'], state['entry_boot_identity'])
        controller.last_observed_ns=state['highwater_ns']
        controller._now()
        controller.authorization_phase='OWNER_SESSION'
        controller._dispatch_context = context
        controller._dispatch_admission = encoded(admission)
        return controller

    @classmethod
    def for_owner_preflight(cls, project, admission_ref, *, consent, refresh_consent, lock_fd, started_ns):
        """The explicit owner's same refresh allowance, before exam reservation.

        No Stage08 context is fabricated. The held owner lock, exact admission,
        consent and absent exam reservation authorize only this AUTH phase.
        Its durable ledger is inherited by the child using the same start clock.
        """
        from config import stage08_profile as profile
        project = Path(project)
        require(profile.current(project) is None and type(started_ns) is int
            and started_ns <= time.monotonic_ns(), 'stage08_refresh_preflight_clock')
        admission, selected = profile.validate_owner_admission(project, admission_ref,
            consent=consent, refresh_consent=refresh_consent)
        profile.validate_elapsed_limits(admission['limits'], admission_schema=admission['schema'])
        profile._lock(project, lock_fd)
        policy = profile.validate_refresh_policy(project, selected, admission, refresh_consent)
        def guard():
            require(profile.current(project) is None, 'stage08_refresh_preflight_context_changed')
            profile._lock(project, lock_fd)
            current, current_selected = profile.validate_owner_admission(project, admission_ref,
                consent=consent, refresh_consent=refresh_consent)
            require(current == admission and current_selected == selected
                and not owned(project, profile.RESERVATION).exists()
                and not owned(project, admission['terminal_directory']).exists(),
                'stage08_refresh_preflight_scope_changed')
        guard()
        controller, state = cls._entry_view(project, policy, admission['refresh_policy_ref'],
            admission_ref, started_ns, time.monotonic_ns, guard, None, 'OWNER',allow_pending=True)
        cls._prospective_clock(state,started_ns,time.monotonic_ns(),boot_identity())
        if state['pending_consumptions']:
            from app.plan_auth import PlanAuth
            auth=PlanAuth(project,allow_refresh=False)
            for pending in state['pending_consumptions']:
                guard()
                auth.consume_owner_recovery_proof(pending['proof'],admission_ref=admission_ref,
                    epoch_ref=pending['epoch_ref'])
            controller,state=cls._entry_view(project,policy,admission['refresh_policy_ref'],admission_ref,
                started_ns,time.monotonic_ns,guard,None,'OWNER')
        proof=None
        if state['recovery_required']:
            from app.plan_auth import PlanAuth
            proof = PlanAuth(project, allow_refresh=False).owner_recovery_proof(state['binding'])
            require(proof is not None, 'stage08_explicit_bound_AUTH_recovery_required')
        controller = cls._open_entry(controller, state, admission_ref, proof, started_ns, lock_fd=lock_fd)
        controller.authorization_phase='BEFORE_OWNER_RESERVATION'
        return controller

    @staticmethod
    def _file_ref(project, relative):
        raw = read(project, relative)
        return dict(path=relative, sha256=hashlib.sha256(raw).hexdigest(), size_bytes=len(raw))

    @classmethod
    def _failure_head(cls, project, directory, admission_ref, *, observations=False):
        folder=owned(project,directory)
        names=[] if not folder.exists() else [p.name for p in folder.iterdir()
            if p.name=='preflight_failure.json' or re.fullmatch('preflight_failure_[0-9]{6}.json',p.name)]
        failures=[]
        names.sort(key=lambda name: (name!='preflight_failure.json',name))
        suffixes=[name for name in names if name!='preflight_failure.json']
        require(not suffixes or 'preflight_failure.json' in names,'stage08_recovery_orphan_failure')
        require(suffixes==['preflight_failure_%06d.json'%n for n in range(1,len(suffixes)+1)],
            'stage08_recovery_failure_sequence')
        for name in names:
            relative=directory+'/'+name
            ref=cls._file_ref(project,relative)
            value=json.loads(read(project,relative))
            require(value.get('schema') in ('radik.stage08.owner_AUTH_preflight_failure.v01',
                    'radik.stage08.owner_AUTH_preflight_failure.v02')
                and value.get('admission_ref')==admission_ref
                and value.get('owner_scenario_started') is False
                and type(value.get('observed_monotonic_ns')) is int,
                'stage08_recovery_failure_binding')
            if value['schema']=='radik.stage08.owner_AUTH_preflight_failure.v02':
                require(value.get('clock_origin') in ('RECORDED_ENTRY_BOOT','NO_PROSPECTIVE_ENTRY','UNAVAILABLE'),
                    'stage08_refresh_failure_clock_binding')
                entry=value.get('refresh_entry_ref')
                if value['clock_origin']=='RECORDED_ENTRY_BOOT':
                    require(type(entry) is dict and type(entry.get('path')) is str
                        and re.fullmatch(re.escape(directory)+'/entry_epoch_[0-9]{6}.json',entry['path']),
                        'stage08_refresh_failure_clock_binding')
                    raw=read(project,entry['path'])
                    require(set(entry)=={'path','sha256','size_bytes'} and len(raw)==entry['size_bytes']
                        and hashlib.sha256(raw).hexdigest()==entry['sha256'],'stage08_refresh_failure_clock_binding')
                    epoch=json.loads(raw)
                    require(epoch.get('schema')=='radik.stage08.AUTH_entry_epoch.v02'
                        and epoch.get('admission_ref')==admission_ref
                        and epoch.get('owner_operation_id')==value.get('owner_operation_id')
                        and valid_boot_identity(epoch.get('boot_identity'))
                        and type(value.get('operation_started_ns')) is int
                        and value['operation_started_ns']==epoch.get('operation_started_ns')
                        and value['observed_monotonic_ns']>=value['operation_started_ns'],
                        'stage08_refresh_failure_clock_binding')
                else:require(entry is None,'stage08_refresh_failure_clock_binding')
            failures.append((value['observed_monotonic_ns'],ref,value))
        result=(None,None) if not failures else (failures[-1][1],failures[-1][2])
        return (*result,failures) if observations else result

    @classmethod
    def failure_entry_ref(cls, project, admission_ref, admission, started_ns):
        """Bind a future parent failure to its exact prospective clock domain."""
        operation=admission['owner_operation_id']
        require(type(operation) is str and re.fullmatch(
            '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}',operation),
            'stage08_refresh_failure_operation')
        base='state/stage08_refresh_operations/'+operation.replace('-','')
        folder=owned(project,base)
        names=[] if not folder.exists() else sorted(p.name for p in folder.iterdir()
            if re.fullmatch('entry_epoch_[0-9]{6}.json',p.name))
        require(names==['entry_epoch_%06d.json'%n for n in range(1,len(names)+1)],
            'stage08_refresh_entry_sequence')
        if not names:return None
        reference=cls._file_ref(project,base+'/'+names[-1]);epoch=json.loads(read(project,reference['path']))
        require(epoch.get('schema')=='radik.stage08.AUTH_entry_epoch.v02'
            and epoch.get('owner_operation_id')==operation and epoch.get('admission_ref')==admission_ref
            and epoch.get('policy_ref')==admission['refresh_policy_ref'],'stage08_refresh_failure_entry_binding')
        if epoch.get('operation_started_ns')!=started_ns:return None
        require(epoch.get('boot_identity')==boot_identity(),'stage08_refresh_failure_boot_binding')
        return reference

    @classmethod
    def _entry_view(cls, project, policy, policy_ref, admission_ref, started_ns, clock, guard, emit, mode, *, allow_pending=False):
        """Validate append-only entry epochs; previous ledgers remain exact history.

        A successful explicit owner exchange may supersede a failed AUTH entry,
        not its remote outcome or its consumed refresh attempts/elapsed debit.
        No live Stage08 authority is reconstructed from these records.
        """
        base=policy['ledger_path'].removesuffix('.json')
        failure_ref,failure,failure_observations=cls._failure_head(project,base,admission_ref,observations=True)
        require(failure is None or failure.get('owner_operation_id')==policy['owner_operation_id'],
            'stage08_recovery_failure_operation')
        path=policy['ledger_path'];previous=None;prefix_attempts=prefix_debited=0
        epoch_started=started_ns
        if owned(project,path).exists():
            epoch_started=json.loads(read(project,path)).get('operation_started_ns')
        controller=cls(project,policy,policy_ref,epoch_started,None,clock,guard,emit,mode,key=KEY,
            ledger_path=path)
        folder=owned(project,base)
        names=[] if not folder.exists() else sorted(p.name for p in folder.iterdir()
            if re.fullmatch('entry_recovery_[0-9]{6}.json',p.name))
        used=set();recovered_failure=None;proofs=[];epoch_refs=[]
        for index,name in enumerate(names,1):
            require(name=='entry_recovery_%06d.json'%index,'stage08_recovery_sequence')
            ledger=controller._ledger()
            predecessor=cls._file_ref(project,controller.ledger_path) if owned(project,controller.ledger_path).exists() else None
            ref=cls._file_ref(project,base+'/'+name);record=json.loads(read(project,ref['path']))
            head=dict(schema='radik.stage08.AUTH_recovery_head.v01',admission_ref=admission_ref,
                failure_ref=record.get('failure_ref'),ledger_ref=predecessor,previous_recovery_ref=previous)
            binding=hashlib.sha256(encoded(head)).hexdigest()
            proof=record.get('proof',{})
            require(record.get('schema')=='radik.stage08.AUTH_entry_recovery.v01'
                and record.get('owner_operation_id')==policy['owner_operation_id']
                and record.get('admission_ref')==admission_ref and record.get('policy_ref')==policy_ref
                and record.get('head')==head and record.get('binding')==binding
                and proof.get('schema')=='radik.owner_recovery_proof.v01' and proof.get('binding')==binding
                and type(proof.get('recovery_id')) is str and re.fullmatch('[0-9a-f]{64}',proof['recovery_id'])
                and proof['recovery_id'] not in used and type(proof.get('completed_at_ns')) is int
                and record.get('automatic_retry') is False and record.get('owner_scenario_started') is False
                and type(record.get('refresh_started_ns')) is int and 0<=record['refresh_started_ns']
                and record.get('prefix_attempts')==prefix_attempts+len(ledger['attempts'])
                and record.get('prefix_debited_ns')==prefix_debited+ledger['cumulative_debited_ns'],
                'stage08_recovery_record_binding')
            require(all(row['state']!='RESERVED' for row in ledger['attempts']),
                'stage08_recovery_unclosed_refresh')
            if record['failure_ref'] is not None:
                previous_failure=controller._ref(record['failure_ref'],record['failure_ref']['path'])
                require(previous_failure.get('admission_ref')==admission_ref
                    and previous_failure.get('owner_scenario_started') is False,
                    'stage08_recovery_prior_failure')
            used.add(proof['recovery_id']);proofs.append(proof);epoch_refs.append(ref);recovered_failure=record['failure_ref']
            prefix_attempts,prefix_debited=record['prefix_attempts'],record['prefix_debited_ns']
            path=base+'/recovered_%06d.json'%index
            controller=cls(project,policy,policy_ref,record['refresh_started_ns'],None,clock,guard,emit,mode,key=KEY,
                ledger_path=path,prefix_attempts=prefix_attempts,prefix_debited_ns=prefix_debited)
            previous=ref
        # Legacy records prove only their internal clock arithmetic. Their boot
        # origin was never recorded, so they cannot become a live clock domain.
        legacy_previous=previous
        entry_previous=None;entry_boot=None;seen_boots=set();checkpoint_ref=None
        entries=[] if not folder.exists() else sorted(p.name for p in folder.iterdir()
            if re.fullmatch('entry_epoch_[0-9]{6}.json',p.name))
        for index,name in enumerate(entries,1):
            require(name=='entry_epoch_%06d.json'%index,'stage08_refresh_entry_sequence')
            ledger=controller._ledger()
            predecessor=cls._file_ref(project,controller.ledger_path) if owned(project,controller.ledger_path).exists() else None
            checkpoint_ref,highwater=controller._historical_highwater(entry_previous,entry_boot,failure_observations)
            reference=cls._file_ref(project,base+'/'+name);record=json.loads(read(project,reference['path']))
            head=dict(schema='radik.stage08.AUTH_recovery_head.v02',admission_ref=admission_ref,
                failure_ref=record.get('failure_ref'),ledger_ref=predecessor,
                previous_recovery_ref=legacy_previous,previous_entry_ref=entry_previous,
                checkpoint_ref=checkpoint_ref)
            binding=hashlib.sha256(encoded(head)).hexdigest()
            blocked=(record.get('failure_ref') is not None and record['failure_ref']!=recovered_failure
                or 'terminal_stop' in ledger or any(row['state']!='SUCCEEDED' for row in ledger['attempts'])
                or controller._failed_checkpoint(checkpoint_ref))
            require(set(record)=={'schema','owner_operation_id','admission_ref','policy_ref','head','binding',
                'failure_ref','proof','boot_identity','operation_started_ns','prefix_attempts','prefix_debited_ns',
                'prior_clock_domain','owner_scenario_started','automatic_retry','remote_unknown_outcomes_preserved'}
                and record['schema']=='radik.stage08.AUTH_entry_epoch.v02'
                and record['owner_operation_id']==policy['owner_operation_id']
                and record['admission_ref']==admission_ref and record['policy_ref']==policy_ref
                and record['head']==head and record['binding']==binding
                and valid_boot_identity(record['boot_identity'])
                and type(record['operation_started_ns']) is int and record['operation_started_ns']>=0
                and record['prefix_attempts']==prefix_attempts+len(ledger['attempts'])
                and record['prefix_debited_ns']==prefix_debited+ledger['cumulative_debited_ns']
                and record['prior_clock_domain']==('UNKNOWN_LEGACY_HISTORY' if entry_previous is None else 'RECORDED_BOOT_SESSION')
                and record['owner_scenario_started'] is False and record['automatic_retry'] is False
                and record['remote_unknown_outcomes_preserved'] is True,
                'stage08_refresh_entry_record_binding')
            require(all(row['state']!='RESERVED' for row in ledger['attempts']),
                'stage08_recovery_unclosed_refresh')
            if entry_boot is not None:
                require(record['boot_identity']==entry_boot and record['operation_started_ns']>=highwater
                    or record['boot_identity']!=entry_boot and record['boot_identity']['value'] not in seen_boots,
                    'stage08_refresh_clock_epoch_rollback')
            if record['failure_ref'] is not None:
                old_failure=controller._ref(record['failure_ref'],record['failure_ref']['path'])
                require(old_failure.get('admission_ref')==admission_ref
                    and old_failure.get('owner_operation_id')==policy['owner_operation_id']
                    and old_failure.get('owner_scenario_started') is False,'stage08_recovery_prior_failure')
            proof=record['proof']
            if blocked:
                require(type(proof) is dict and proof.get('schema')=='radik.owner_recovery_proof.v01'
                    and proof.get('binding')==binding and type(proof.get('recovery_id')) is str
                    and re.fullmatch('[0-9a-f]{64}',proof['recovery_id']) and proof['recovery_id'] not in used
                    and type(proof.get('completed_at_ns')) is int,'stage08_recovery_record_binding')
                used.add(proof['recovery_id']);proofs.append(proof);epoch_refs.append(reference)
                recovered_failure=record['failure_ref']
            else:require(proof is None,'stage08_refresh_unneeded_recovery_proof')
            prefix_attempts,prefix_debited=record['prefix_attempts'],record['prefix_debited_ns']
            entry_previous,entry_boot=reference,record['boot_identity'];seen_boots.add(entry_boot['value'])
            controller=cls(project,policy,policy_ref,record['operation_started_ns'],None,clock,guard,emit,mode,key=KEY,
                ledger_path=base+'/entry_%06d.json'%index,prefix_attempts=prefix_attempts,prefix_debited_ns=prefix_debited)
        from app.plan_auth import PlanAuth
        pending=PlanAuth(project,allow_refresh=False).verify_owner_recovery_history(proofs,
            epoch_refs=epoch_refs,admission_ref=admission_ref,allow_pending=allow_pending)
        ledger=controller._ledger()
        checkpoint_ref,highwater=controller._historical_highwater(entry_previous,entry_boot,failure_observations)
        blocked=(failure_ref is not None and failure_ref!=recovered_failure
            or 'terminal_stop' in ledger or any(row['state']!='SUCCEEDED' for row in ledger['attempts'])
            or controller._failed_checkpoint(checkpoint_ref))
        current_ref=cls._file_ref(project,controller.ledger_path) if owned(project,controller.ledger_path).exists() else None
        head=dict(schema='radik.stage08.AUTH_recovery_head.v02',admission_ref=admission_ref,
            failure_ref=failure_ref,ledger_ref=current_ref,previous_recovery_ref=legacy_previous,
            previous_entry_ref=entry_previous,checkpoint_ref=checkpoint_ref)
        return controller,dict(recovery_required=bool(blocked),failure=failure,head=head,
            binding=hashlib.sha256(encoded(head)).hexdigest(),used_proof_ids=used,
            next_index=len(entries)+1,base_directory=base,pending_consumptions=pending,
            entry_ref=entry_previous,entry_boot_identity=entry_boot,highwater_ns=highwater,seen_boots=seen_boots)

    def _historical_highwater(self, entry_ref, entry_boot, failure_observations=()):
        ledger=self._ledger();highwater=self.started_ns
        for row in ledger['attempts']:
            highwater=max(highwater,row['started_ns'])
            if row['state']!='RESERVED':
                closed=self._ref(row['completion_ref'],row['completion_ref']['path'])
                highwater=max(highwater,closed['ended_ns'])
        if 'terminal_stop' in ledger:highwater=max(highwater,ledger['terminal_stop']['observed_ns'])
        if entry_ref is not None:
            for observed,reference,failure in failure_observations:
                if failure.get('schema')!='radik.stage08.owner_AUTH_preflight_failure.v02':continue
                # A failed projection retains the original failure, but cannot
                # authorize rebasing an observation whose domain is unverified.
                require(not (failure.get('clock_origin')=='UNAVAILABLE'
                    and failure.get('operation_started_ns')==self.started_ns),
                    'stage08_refresh_failure_clock_unverified')
                if failure.get('refresh_entry_ref')==entry_ref:highwater=max(highwater,observed)
        relative=self.record_directory+'/preflight_checkpoint.json'
        if entry_ref is None or not owned(self.project,relative).exists():return None,highwater
        reference=self._file_ref(self.project,relative);value=self._ref(reference,relative)
        require(set(value)=={'schema','entry_ref','boot_identity','observed_ns','phase','failure_observation','owner_scenario_started'}
            and value['schema']=='radik.stage08.AUTH_entry_checkpoint.v01' and value['entry_ref']==entry_ref
            and value['boot_identity']==entry_boot and type(value['observed_ns']) is int
            and value['observed_ns']>=self.started_ns and value['phase'] in ('AUTH_PREFLIGHT_RETURN','AUTH_PREFLIGHT_FAILED')
            and (value['failure_observation'] is None if value['phase']=='AUTH_PREFLIGHT_RETURN' else
                value['failure_observation'] in ('AUTH_CALL_RAISED','AUTH_RETURNED_INELIGIBLE'))
            and value['owner_scenario_started'] is False,'stage08_refresh_entry_checkpoint_binding')
        return reference,max(highwater,value['observed_ns'])

    def _failed_checkpoint(self, reference):
        return reference is not None and self._ref(reference,reference['path'])['phase']=='AUTH_PREFLIGHT_FAILED'

    @staticmethod
    def _prospective_clock(state, started_ns, now, identity):
        require(type(started_ns) is int and type(now) is int and 0<=started_ns<=now
            and valid_boot_identity(identity),'stage08_refresh_preflight_clock')
        previous=state['entry_boot_identity']
        if previous is not None:
            require(identity==previous and started_ns>=state['highwater_ns']
                or identity!=previous and identity['value'] not in state['seen_boots'],
                'stage08_refresh_clock_epoch_rollback')

    def _attach_entry(self, reference, identity):
        require(valid_boot_identity(identity) and identity==boot_identity(),'stage08_refresh_live_boot_changed')
        record=self._ref(reference,reference['path'])
        require(record.get('operation_started_ns')==self.started_ns and record.get('boot_identity')==identity,
            'stage08_refresh_live_entry_changed')
        self.entry_ref=dict(reference);self.boot_identity=dict(identity)

    def _now(self):
        try:
            now=self.clock()
            if self.entry_ref is not None:
                require(self.boot_identity==boot_identity(),'stage08_refresh_live_boot_changed')
                record=self._ref(self.entry_ref,self.entry_ref['path'])
                require(record.get('operation_started_ns')==self.started_ns
                    and record.get('boot_identity')==self.boot_identity,'stage08_refresh_live_entry_changed')
                require(type(now) is int and now>=self.last_observed_ns,'stage08_refresh_clock_rollback')
                self.last_observed_ns=now
            return now
        except BaseException:
            self.failed=True
            raise

    def checkpoint_preflight(self, *, failed, raised=False):
        require(self.entry_ref is not None and self.authorization_phase=='BEFORE_OWNER_RESERVATION'
            and type(failed) is bool and type(raised) is bool and (not raised or failed),
            'stage08_refresh_checkpoint_scope')
        self.guard()
        return self._write(self.record_directory+'/preflight_checkpoint.json',dict(
            schema='radik.stage08.AUTH_entry_checkpoint.v01',entry_ref=self.entry_ref,
            boot_identity=self.boot_identity,observed_ns=self._now(),
            phase='AUTH_PREFLIGHT_FAILED' if failed else 'AUTH_PREFLIGHT_RETURN',
            failure_observation=('AUTH_CALL_RAISED' if raised else 'AUTH_RETURNED_INELIGIBLE') if failed else None,
            owner_scenario_started=False))

    @staticmethod
    def _recoverable_failure(failure, *, project=None, admission_ref=None, lock_fd=None):
        code=None if failure is None else failure.get('first_failure',{}).get('code')
        diagnostic=None if failure is None else failure.get('AUTH_diagnostic')
        if (type(failure) is dict and failure.get('precheck_phase')=='ACK'
                and code=='OWNER_INTERRUPT'
                and failure.get('first_failure',{}).get('error_class')=='KeyboardInterrupt'):
            # A committed occupancy release can precede reservation. Re-entry
            # verifies that exact transition; no historical permission is revived.
            from config import stage08_profile as profile
            require(project is not None and type(admission_ref) is dict
                and failure.get('admission_ref')==admission_ref
                and failure.get('owner_scenario_started') is False,
                'stage08_recovery_ACK_interruption_binding')
            project=Path(project)
            require(profile.current(project) is None, 'stage08_recovery_no_owner_context')
            profile._lock(project,lock_fd)
            admission=profile.reference(project,admission_ref)
            admission,selected=profile.validate_owner_admission(project,admission_ref,
                consent=admission['save_consent'],refresh_consent=admission['refresh_consent'])
            require(admission.get('ack_mode')==profile.BOUND_ACK_MODE
                and failure.get('owner_operation_id')==admission['owner_operation_id']
                and not owned(project,profile.RESERVATION).exists()
                and not owned(project,admission['terminal_directory']).exists(),
                'stage08_recovery_ACK_interruption_binding')
            acknowledged=profile.owner_ack_state(project,selected,admission,phase='BEFORE_ACK')
            require(acknowledged.get('already_applied') is True
                and type(acknowledged.get('receipt_ref')) is dict,
                'stage08_recovery_ACK_commit_required')
            profile._lock(project,lock_fd)
            return
        require(failure is None or failure.get('precheck_phase')=='AUTH_PREFLIGHT'
            or type(diagnostic) is dict and diagnostic.get('eligible') is False
            or code in ('stage08_existing_grant_not_eligible','stage08_refresh_preflight_previous_attempt',
                'stage08_explicit_bound_AUTH_recovery_required','AUTH_REFRESH_OPERATION_REFUSED',
                'AUTHORIZATION_REQUIRED','REFRESH_UNCERTAIN','OWNER_REAUTHORIZATION_REQUIRED',
                'AUTH_REFRESH_POLICY_REFUSED','REFRESH_NOT_YET_ALLOWED'), 'stage08_recovery_non_AUTH_failure')

    @classmethod
    def _open_entry(cls, controller, state, admission_ref, proof, started_ns, *, lock_fd=None):
        controller.guard()
        identity=boot_identity()
        cls._prospective_clock(state,started_ns,controller.clock(),identity)
        if state['recovery_required']:
            require(type(proof) is dict and proof.get('binding')==state['binding']
                and proof.get('recovery_id') not in state['used_proof_ids'],'stage08_recovery_proof_replay')
            cls._recoverable_failure(state['failure'], project=controller.project,
                admission_ref=admission_ref, lock_fd=lock_fd)
        else:require(proof is None,'stage08_refresh_unneeded_recovery_proof')
        ledger=controller._ledger()
        require(all(row['state']!='RESERVED' for row in ledger['attempts']), 'stage08_recovery_unclosed_refresh')
        require(controller.deadline_ns is None,'stage08_recovery_elapsed_only')
        index=state['next_index'];base=state['base_directory']
        record=dict(schema='radik.stage08.AUTH_entry_epoch.v02',owner_operation_id=controller.policy['owner_operation_id'],
            admission_ref=admission_ref,policy_ref=controller.policy_ref,head=state['head'],binding=state['binding'],
            failure_ref=state['head']['failure_ref'],proof=proof,operation_started_ns=started_ns,boot_identity=identity,
            prefix_attempts=controller.prefix_attempts+len(ledger['attempts']),
            prefix_debited_ns=controller.prefix_debited_ns+ledger['cumulative_debited_ns'],
            prior_clock_domain='UNKNOWN_LEGACY_HISTORY' if state['entry_ref'] is None else 'RECORDED_BOOT_SESSION',
            owner_scenario_started=False,automatic_retry=False,remote_unknown_outcomes_preserved=True)
        epoch_ref=controller._write(base+'/entry_epoch_%06d.json'%index,record)
        if proof is not None:
            from app.plan_auth import PlanAuth
            PlanAuth(controller.project,allow_refresh=False).consume_owner_recovery_proof(proof,
                admission_ref=admission_ref,epoch_ref=epoch_ref)
        current,selected=cls._entry_view(controller.project,controller.policy,controller.policy_ref,
            admission_ref,started_ns,controller.clock,controller.guard,controller.emit,controller.mode)
        require(not selected['recovery_required'],'stage08_recovery_readback')
        require(selected['entry_ref']==epoch_ref and current.started_ns==started_ns,
            'stage08_refresh_entry_readback')
        current._attach_entry(epoch_ref,identity)
        current._now()
        return current

    @classmethod
    def recovery_request(cls, project, admission_ref, *, consent, refresh_consent, lock_fd):
        """Read only the exact pending AUTH head under the existing owner lock."""
        from config import stage08_profile as profile
        project=Path(project)
        require(profile.current(project) is None,'stage08_recovery_no_owner_context')
        admission,selected=profile.validate_owner_admission(project,admission_ref,
            consent=consent,refresh_consent=refresh_consent)
        profile._lock(project,lock_fd)
        require(not owned(project,profile.RESERVATION).exists()
            and not owned(project,admission['terminal_directory']).exists(), 'stage08_recovery_owner_already_started')
        policy=profile.validate_refresh_policy(project,selected,admission,refresh_consent)
        started=time.monotonic_ns()
        _,state=cls._entry_view(project,policy,admission['refresh_policy_ref'],admission_ref,
            started,time.monotonic_ns,lambda:profile._lock(project,lock_fd),None,'OWNER',allow_pending=True)
        cls._prospective_clock(state,started,time.monotonic_ns(),boot_identity())
        if state['recovery_required']:
            cls._recoverable_failure(state['failure'], project=project,
                admission_ref=admission_ref, lock_fd=lock_fd)
        return dict(required=state['recovery_required'],binding=state['binding'])

    @classmethod
    def for_fixture(cls, project, policy, *, started_ns, deadline_ns, clock, grant, emit=None):
        project=Path(project)
        require(ROOT is not None and project.is_relative_to(ROOT/'review/stage08_full_minimal_stand_passage/isolated')
            and grant.get('status')=='SOURCE_ACCEPTED_FOR_ISOLATED_STAGE08_REFRESH_CHECK'
            and grant.get('reviewer')=='/root/hop7_reviewer'
            and type(grant.get('author')) is str and grant['author']
            and grant['author']!=grant['reviewer']
            and grant.get('real_private_AUTH_HTTP_model_Work_E_SAVE_allowed') is False
            and grant.get('fixture_project')==str(project), 'stage08_refresh_fixture_scope')
        policy=validate_policy(policy,owner_operation_id=policy['owner_operation_id'],
            operation_seconds=policy.get('operation_seconds'))
        raw=encoded(policy)
        ref=dict(path='fixture_refresh_policy.json',sha256=hashlib.sha256(raw).hexdigest(),size_bytes=len(raw))
        return cls(project,policy,ref,started_ns,deadline_ns,clock,lambda:None,emit,
            'ISOLATED_REFRESH_FIXTURE',key=KEY)

    def assert_for_dispatch(self, project):
        """No-network current-use check after the request's historical seal."""
        from config import stage08_profile
        context = getattr(self, '_dispatch_context', None)
        require(context is not None and self.mode == 'OWNER'
            and stage08_profile.current_owner_use(project) is context
            and encoded(context.owner_admission) == self._dispatch_admission
            and context.owner_admission['refresh_policy_ref'] == self.policy_ref,
            'stage08_refresh_auth_binding')
        policy = read_policy(project, self.policy_ref,
            owner_operation_id=context.owner_admission['owner_operation_id'],
            operation_seconds=context.owner_admission['limits']['operation_seconds'],
            consent=context.refresh_consent)
        require(policy == self.policy, 'stage08_refresh_policy_changed')
        self._assert_refresh_state(project)

    def assert_for_auth(self, project):
        require(Path(project)==self.project and not self.failed, 'stage08_refresh_auth_binding')
        require(self.mode!='OWNER' or self.entry_ref is not None,'stage08_refresh_live_entry_required')
        self.guard()
        self._assert_refresh_state(project)

    def _assert_refresh_state(self, project):
        require(Path(project)==self.project and not self.failed, 'stage08_refresh_auth_binding')
        require(self.mode!='OWNER' or self.entry_ref is not None,'stage08_refresh_live_entry_required')
        now=self._now()
        require(type(now) is int and self.started_ns<=now
            and (self.deadline_ns is None or now<self.deadline_ns),
            'stage08_refresh_operation_deadline')
        ledger=self._ledger()
        require('terminal_stop' not in ledger,'stage08_refresh_terminal_stop')
        for row in ledger['attempts']:
            require(row['state']=='SUCCEEDED' or row['state']=='RESERVED' and self.active is not None
                and all(row[key]==self.active[key] for key in
                    ('attempt','started_ns','deadline_ns','http_deadline_ns','closing_allowance_ns')),
                'stage08_refresh_prior_failure_or_unknown')
        for index in range(len(ledger['attempts'])+1,3-self.prefix_attempts):
            require(not owned(self.project,self.record_directory+'/attempt_%02d_reserved.json'%index).exists(),
                'stage08_refresh_orphan_reservation')

    def _ref(self, ref, path):
        require(type(ref) is dict and set(ref)=={'path','sha256','size_bytes'}
            and ref['path']==path, 'stage08_refresh_record_ref')
        raw=read(self.project,path)
        require(len(raw)==ref['size_bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],
            'stage08_refresh_record_changed')
        return json.loads(raw)

    def _close_span(self):
        if self.provider_open:
            self.provider_open=False
            self.emit(dict(kind='PHASE_EXIT',phase='PROVIDER',
                span_id='auth_refresh_'+str(self.active['attempt']),native=False))

    def stop(self, code):
        """Latch a post-replacement uncertainty without undoing completed rotation."""
        self.failed=True
        require(type(code) is str and re.fullmatch('[A-Z][A-Z0-9_]{1,95}',code),
            'stage08_refresh_safe_error')
        ledger=self._ledger()
        if 'terminal_stop' not in ledger:
            ledger['terminal_stop']=dict(code=code,observed_ns=self._now(),automatic_retry=False)
            self._write(self.ledger_path,ledger,replace=owned(self.project,self.ledger_path).exists())

    def _write(self, relative, value, *, replace=False):
        destination=owned(self.project,relative)
        destination.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        target=destination.with_name(destination.name+'.pending') if replace else destination
        data=encoded(value)
        require(len(data)<=65536,'stage08_refresh_write_bound')
        fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as stream:
            stream.write(data);stream.flush();os.fsync(stream.fileno())
        if replace:os.replace(target,destination)
        fd=os.open(destination.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
        require(read(self.project,relative)==data,'stage08_refresh_write_readback')
        return dict(path=relative,sha256=hashlib.sha256(data).hexdigest(),size_bytes=len(data))

    def _ledger(self):
        if not owned(self.project,self.ledger_path).exists():
            return dict(schema='radik.stage08.refresh_ledger.v01',owner_operation_id=self.policy['owner_operation_id'],
                policy_ref=self.policy_ref,operation_started_ns=self.started_ns,
                operation_deadline_ns=self.deadline_ns,attempts=[],cumulative_debited_ns=0,
                automatic_retry=False,classification=self.mode)
        value=json.loads(read(self.project,self.ledger_path))
        require(value.get('schema')=='radik.stage08.refresh_ledger.v01'
            and value.get('owner_operation_id')==self.policy['owner_operation_id']
            and value.get('policy_ref')==self.policy_ref
            and value.get('operation_started_ns')==self.started_ns
            and value.get('operation_deadline_ns')==self.deadline_ns
            and value.get('automatic_retry') is False and value.get('classification')==self.mode
            and type(value.get('attempts')) is list and len(value['attempts'])+self.prefix_attempts<=2
            and type(value.get('cumulative_debited_ns')) is int and value['cumulative_debited_ns']>=0,
            'stage08_refresh_ledger_binding')
        elapsed=0
        for index,row in enumerate(value['attempts'],1):
            prefix=self.record_directory+'/attempt_%02d_'%index
            reserved=self._ref(row.get('reservation_ref'),prefix+'reserved.json')
            require(reserved.get('schema')=='radik.stage08.refresh_attempt.v01'
                and reserved.get('attempt')==index and reserved.get('state')=='RESERVED'
                and reserved.get('owner_operation_id')==self.policy['owner_operation_id']
                and reserved.get('policy_ref')==self.policy_ref
                and reserved.get('classification')==self.mode
                and reserved.get('automatic_retry') is False
                and type(reserved.get('started_ns')) is int
                and type(reserved.get('deadline_ns')) is int
                and reserved.get('closing_allowance_ns')==CLOSING_ALLOWANCE_NS
                and type(reserved.get('http_deadline_ns')) is int
                and self.started_ns<=reserved['started_ns']<reserved['http_deadline_ns']
                and reserved['http_deadline_ns']+CLOSING_ALLOWANCE_NS==reserved['deadline_ns']
                and (self.deadline_ns is None or reserved['deadline_ns']<=self.deadline_ns),
                'stage08_refresh_reserved_binding')
            expected=dict(reserved,reservation_ref=row['reservation_ref'])
            if row.get('state')!='RESERVED':
                closed=self._ref(row.get('completion_ref'),prefix+'closed.json')
                require(closed.get('schema')=='radik.stage08.refresh_closed.v01'
                    and closed.get('state') in ('SUCCEEDED','FAILED','UNKNOWN')
                    and closed.get('classification')==self.mode
                    and all(closed.get(key)==reserved[key] for key in
                        ('attempt','started_ns','deadline_ns','http_deadline_ns','closing_allowance_ns'))
                    and closed.get('reservation_ref')==row['reservation_ref']
                    and type(closed.get('ended_ns')) is int and closed['ended_ns']>=closed['started_ns']
                    and closed.get('elapsed_ns')==closed['ended_ns']-closed['started_ns']
                    and closed.get('debited_ns')==closed['elapsed_ns']+CLOSING_ALLOWANCE_NS,
                    'stage08_refresh_closed_binding')
                expected.update(state=closed['state'],completion_ref=row['completion_ref'],
                    elapsed_ns=closed['elapsed_ns'],debited_ns=closed['debited_ns'],error_code=closed.get('error_code'))
                elapsed+=closed['debited_ns']
            require(row==expected and (index==len(value['attempts']) or row['state']=='SUCCEEDED'),
                'stage08_refresh_record_history')
        require(value['cumulative_debited_ns']==elapsed,'stage08_refresh_elapsed_history')
        stop=value.get('terminal_stop')
        require(stop is None or type(stop) is dict and set(stop)=={'code','observed_ns','automatic_retry'}
            and type(stop['code']) is str and re.fullmatch('[A-Z][A-Z0-9_]{1,95}',stop['code'])
            and type(stop['observed_ns']) is int and stop['observed_ns']>=self.started_ns
            and stop['automatic_retry'] is False,'stage08_refresh_terminal_stop')
        return value

    def begin(self):
        self.assert_for_auth(self.project)
        require(self.active is None,'stage08_refresh_already_active')
        ledger=self._ledger()
        require('terminal_stop' not in ledger,'stage08_refresh_terminal_stop')
        require(all(row.get('state')=='SUCCEEDED' for row in ledger['attempts']),
            'stage08_refresh_prior_failure_or_unknown')
        require(len(ledger['attempts'])+self.prefix_attempts<2,'stage08_refresh_attempt_budget')
        remaining=60000000000-self.prefix_debited_ns-ledger['cumulative_debited_ns']
        now=self._now()
        deadline=now+remaining
        if self.deadline_ns is not None:deadline=min(self.deadline_ns,deadline)
        require(now+CLOSING_ALLOWANCE_NS<deadline,'stage08_refresh_time_budget')
        ticket=dict(attempt=len(ledger['attempts'])+1,started_ns=now,
            deadline_ns=deadline,http_deadline_ns=deadline-CLOSING_ALLOWANCE_NS,
            closing_allowance_ns=CLOSING_ALLOWANCE_NS)
        self.active=ticket
        record=dict(schema='radik.stage08.refresh_attempt.v01',state='RESERVED',**ticket,
            owner_operation_id=self.policy['owner_operation_id'],policy_ref=self.policy_ref,
            classification=self.mode,authorization_phase=self.authorization_phase,automatic_retry=False)
        try:
            ref=self._write(self.record_directory+'/attempt_%02d_reserved.json'%ticket['attempt'],record)
            ledger['attempts'].append(dict(record,reservation_ref=ref))
            self._write(self.ledger_path,ledger,replace=owned(self.project,self.ledger_path).exists())
            if self.emit:
                self.provider_open=True
                self.emit(dict(kind='PHASE_ENTER',phase='PROVIDER',span_id='auth_refresh_'+str(ticket['attempt']),native=False))
                self.emit('stage08_refresh_reserved',dict(attempt=ticket['attempt'],reservation_ref=ref,
                    maximum_attempts=2,remaining_refresh_ns=remaining,operation_deadline_ns=self.deadline_ns))
        except BaseException:
            self.failed=True
            try:self._close_span()
            except BaseException:pass
            raise
        return dict(ticket)

    def check_deadline(self, ticket):
        require(self.active==ticket and not self.failed,'stage08_refresh_ticket')
        self.guard()
        require(self._now()<ticket['http_deadline_ns']<ticket['deadline_ns']
            and (self.deadline_ns is None or ticket['deadline_ns']<=self.deadline_ns),
            'stage08_refresh_deadline')

    def finish(self, ticket, *, outcome, error_code=None):
        require(self.active==ticket and outcome in ('SUCCEEDED','FAILED','UNKNOWN'), 'stage08_refresh_finish')
        now=self._now()
        elapsed=max(0,now-ticket['started_ns'])
        overrun=now>=ticket['http_deadline_ns'] or (self.deadline_ns is not None and now>=self.deadline_ns)
        if outcome=='SUCCEEDED' and overrun:
            outcome,error_code='UNKNOWN','REFRESH_DEADLINE_EXCEEDED'
        require(error_code is None or type(error_code) is str and re.fullmatch('[A-Z][A-Z0-9_]{1,95}',error_code),
            'stage08_refresh_safe_error')
        ledger=self._ledger()
        require(len(ledger['attempts'])==ticket['attempt']
            and ledger['attempts'][-1]['state']=='RESERVED', 'stage08_refresh_reservation_changed')
        record=dict(schema='radik.stage08.refresh_closed.v01',**ticket,state=outcome,
            ended_ns=now,elapsed_ns=elapsed,debited_ns=elapsed+CLOSING_ALLOWANCE_NS,error_code=error_code,
            reservation_ref=ledger['attempts'][-1]['reservation_ref'],classification=self.mode)
        try:
            ref=self._write(self.record_directory+'/attempt_%02d_closed.json'%ticket['attempt'],record)
            ledger['attempts'][-1].update(state=outcome,completion_ref=ref,elapsed_ns=elapsed,
                debited_ns=record['debited_ns'],error_code=error_code)
            ledger['cumulative_debited_ns']+=record['debited_ns']
            self._write(self.ledger_path,ledger,replace=True)
            self.failed=outcome!='SUCCEEDED'
            if self.emit:
                self._close_span()
                self.emit('stage08_refresh_closed',dict(attempt=ticket['attempt'],state=outcome,
                    completion_ref=ref,cumulative_debited_ns=ledger['cumulative_debited_ns'],error_code=error_code))
            self.active=None
            if self._now()>=ticket['deadline_ns'] or self._now()-now>CLOSING_ALLOWANCE_NS:
                self.stop('REFRESH_DEADLINE_EXCEEDED')
                raise ValueError('stage08_refresh_deadline')
        except BaseException:
            self.failed=True
            try:self._close_span()
            except BaseException:pass
            raise
        if overrun:raise ValueError('stage08_refresh_deadline')
        return ref

    def public_status(self):
        ledger=self._ledger()
        return dict(attempts=self.prefix_attempts+len(ledger['attempts']),maximum_attempts=2,
            cumulative_debited_ns=self.prefix_debited_ns+ledger['cumulative_debited_ns'],maximum_debited_ns=60000000000,
            accounting='MEASURED_REFRESH_PREFIX_PLUS_TWO_SECOND_CONSERVATIVE_CLOSING_ALLOWANCE_PER_ATTEMPT',
            terminal=self.failed,active_attempt=None if self.active is None else self.active['attempt'],
            operation_deadline_ns=self.deadline_ns)
