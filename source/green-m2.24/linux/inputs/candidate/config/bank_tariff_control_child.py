"""Read-only candidate entry for the isolated tariff component rehearsal."""

import base64
import json
from pathlib import Path
import re
import runpy
import sys
import traceback

C = Path(__file__).resolve().parent.parent


def emit(event, **facts):
    print(json.dumps(dict(event=event, **facts), sort_keys=True, allow_nan=False), flush=True)


def command(kind):
    raw = sys.stdin.buffer.readline(16385)
    if not raw or len(raw) > 16384:
        raise ValueError('bank_control_input_size')
    args = json.loads(raw)
    if type(args) is not dict or args.pop('kind') != kind:
        raise ValueError('bank_control_unexpected_command')
    return args


def refuses(callback, expected):
    try:
        callback()
    except ValueError as failure:
        if failure.args != (expected,):
            raise
        return expected
    raise AssertionError('bank_expected_refusal_missing')


def bank(entry):
    from app import bank_tariff_exam as exam, bank_tariff_work as native
    selected = command('begin')
    assert set(selected)=={'task','world','pattern'} and selected['pattern'] in ('first','correction','twice_refused')
    how = entry['raw']('examples/bank_tariff_how_v01.txt').decode('ascii')
    what = entry['raw']('examples/bank_tariff_what_v01.txt').decode('ascii')
    owner = native.BankPreview(selected['task'],selected['world'],what,how)
    emit('NATIVE_NEED', **owner.cold)
    for index in range(2 if selected['pattern'] != 'first' else 1):
        assert command('request')=={}
        request = owner.request_fixture()
        emit('AUTHOR_FIXTURE_REQUEST', request=request)
        material = command('submission')
        raw = base64.b64decode(material['source'],validate=True)
        assert set(material)=={'id','source'} and material['id']==request['request_id']
        if index:
            assert refuses(lambda:owner.submit_fixture(first_request,raw),'bank_tariff_request_replay_or_mismatch')
            assert refuses(lambda:owner.submit_fixture(request,first_raw),'bank_tariff_duplicate_or_closed_submission')
        receipt, module = owner.submit_fixture(request,raw)
        emit('EXAM', receipt=receipt, module_hex=module.hex())
        if not index:
            first_request, first_raw = request, raw
        if owner.placement is not None:
            break
    assert command('readback')=={}
    if owner.placement is None:
        assert len(owner.submissions)==2 and not owner.guest_runs
        assert refuses(owner.request_fixture,'bank_tariff_author_request_closed')
        assert owner.host.admitted_catalogue==owner.native_catalogue
        emit('COMPLETE', status='WAITING_FOR_OWNER_AFTER_TWO_REFUSALS', provider_attempts=0,effects=0,
             submissions=owner.submissions, native_catalogue_install=False)
        return
    live = owner.placement
    clean = owner.current_placement(live.package_ref, owner.scope, contract=live.contract_sha256,
                                    module_sha256=live.module_sha256)
    assert clean is live
    negatives = [refuses(lambda:owner.current_placement(live.package_ref,owner.scope,**change),
                        'bank_tariff_incompatible_app_placement') for change in (
                        {'contract':'0'*64},{'module_sha256':'f'*64})]
    negatives.append(refuses(owner.request_fixture,'bank_tariff_author_request_closed'))
    results = owner.continue_preview()
    assert results['bank_parent']==dict(net_first=6650,net_second=1641)
    assert results['fee_results']=={'fee-first':{'gross_minor':6700,'fee_minor':50},
                                   'fee-second':{'gross_minor':1675,'fee_minor':34}}
    retained = native.work.inspect_work_continuation_outcome_v01(owner.context())
    assert retained.status=='COMPLETED' and retained.program.candidate.revision_id==results['revision']
    results['native_work_results'] = native.inherited.plain(retained.results)
    assert len(exam.canonical(results))<=32768
    emit('NATIVE_PREVIEW',result=results)
    warm = owner.current_placement(live.package_ref, owner.scope, contract=live.contract_sha256,
                                   module_sha256=live.module_sha256)
    assert warm is live and warm.guest.invoke(1675)[0]==34 and len(owner.author_requests)==len(owner.submissions)
    invalid = [refuses(lambda:warm.guest.invoke(value),'bank_tariff_gross_domain') for value in (False,0,-1,8001,1.0,'1675')]
    loop = b'(module (func (export "transform") (param i32) (result i32) (loop br 0) unreachable))'
    importing = (b'(module (type (func (param i32) (result i32))) (import "host" "write" (func (type 0))) '
                 b'(func (export "transform") (type 0) i32.const 1))')
    refused_fuel = refuses(lambda:exam.ClosedIntegerModule(loop,source_format='wat').invoke(1),'bank_tariff_guest_trap')
    refused_io = refuses(lambda:exam.ClosedIntegerModule(importing,source_format='wat'),'profile_section_forbidden:2')
    emit('COMPLETE',status='BANK_APP_BRIDGE_COMPONENT_VERIFIED',provider_attempts=0,effects=0,
         submissions=owner.submissions, result=results, compatible_app_module_reuse_no_author=True,
         app_warm_invocations=1, exact_input_refusals=invalid, placement_refusals=negatives,
         fuel_refusal=refused_fuel, import_refusal=refused_io)


def legacy():
    from app import pure_capability_work as inherited
    from hedgehog import capability_admission_v01 as pure, wasm_pure_worker_v01 as worker
    binding = dict(revision=1, sha256='1'*64)
    material = inherited.build_task(task_id='task:bank:legacy-control',root_id='root:radik:bank:legacy-control',
        document='Archive shelf request.\nSource code: 31.\nRevision: 1.\nUse: informational shelf label only.\n',
        logical_time=1000,current_reader=lambda:binding)
    host, need = material['host'], material['need']
    source = pure.generate_controlled_pure_candidate_v01(host,need=need,expected_revision=host.state_revision).wat
    wrong = b'(module (func (export "transform") (param i32) (result i32) i32.const 0))'
    opts = dict(need=need,source_format='wat',contract_version=pure.CONTRACT_VERSION)
    bad, empty = pure.admit_pure_candidate_v01(host,source=wrong,expected_revision=host.state_revision,**opts)
    assert empty is None and bad.reason=='pure_oracle_mismatch' and bad.worker_result.status=='SUCCEEDED'
    good, package = pure.admit_pure_candidate_v01(host,source=source,expected_revision=host.state_revision,**opts)
    assert package is not None and good.worker_result.process_reaped
    inherited.continue_task(material,package)
    invalid = refuses(lambda:worker.run_pure_wasm_worker_v01(source,source_format='wat',inputs=(256,)),
                       'worker_input_domain')
    assert package.need.permission.contract_version=='affine-u8-v01'
    emit('COMPLETE',status='LEGACY_AFFINE_NATIVE_EXACT_PATH',good_cases=len(good.worker_result.trials),
         wrong_cases=len(bad.worker_result.trials),wrong_reason=bad.reason,input_ceiling_refusal=invalid,
         native_catalogue_install=True,module_sha256=package.wasm_sha256,provider_attempts=0,effects=0)


def main():
    assert len(sys.argv)==2 and sys.argv[1] in ('bank','legacy')
    entry = runpy.run_path(str(C/'config/pilot_cli.py'),run_name='bank_tariff_read_only_entry')
    build = entry['admit_sources']()
    entry['enter_environment'](build)
    from config import menu_cli
    menu_cli.install_native(build)
    emit('READY', build=build.identity, mode=sys.argv[1])
    if sys.argv[1]=='bank':
        bank(entry)
    else:
        legacy()


if __name__=='__main__':
    try:
        main()
    except BaseException as failure:
        code = failure.args[0] if len(failure.args)==1 else None
        emit('FIRST_FAILURE', error_class=type(failure).__name__,
             code=code if isinstance(code,str) and re.fullmatch('[a-zA-Z0-9_:-]{1,112}',code) else None,
             stack=[dict(file=Path(frame.filename).name,line=frame.lineno,call=frame.name)
                    for frame in traceback.extract_tb(failure.__traceback__)])
        raise SystemExit(1)
