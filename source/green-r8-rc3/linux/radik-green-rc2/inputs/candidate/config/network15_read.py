"""Verify an original public bank statement without action authority."""
import argparse
import json
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parent.parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bank',required=True,type=Path)
    p.add_argument('--customer',required=True,type=Path)
    p.add_argument('--reconciled',action='store_true')
    args = p.parse_args()
    bank, customer = args.bank.absolute(), args.customer.absolute()
    assert bank.resolve(strict=True)==bank and customer.resolve(strict=True)==customer
    assert bank.name==customer.name=='STATE' and (bank.parent.name,customer.parent.name)==('bank','customer')
    assert bank.parent.parent==customer.parent.parent and not bank.is_relative_to(ROOT)
    cli = runpy.run_path(str(ROOT/'config/pilot_cli.py'),run_name='network15_passive_source')
    build = cli['admit_sources']()
    cli['enter_environment'](build)
    from config import menu_cli
    menu_cli.install_native(build)
    from app import checkout_statement as statement, network08_identity as identity
    from app import network15_bank_context as public
    from app.checkout_protocol import c

    def data_only(event, values):
        import os
        if event.startswith(('socket.','subprocess.','sqlite3.','os.exec','os.spawn')) or event in (
                'os.mkdir','os.remove','os.rename','os.truncate','os.link','os.symlink','os.system'):
            raise PermissionError('network15_passive_reader_effect')
        if event=='open' and isinstance(values[2],int):
            flags=values[2]
            if flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
                raise PermissionError('network15_passive_reader_write')
            if not isinstance(values[0],int):
                target=Path(os.fsdecode(values[0]))
                if 'private' in target.parts:
                    raise PermissionError('network15_passive_reader_private')

    sys.addaudithook(data_only)
    read = lambda folder, name:c.decode(identity.read(folder/name))
    signed_record = read(bank,'network15_original_statement.json')
    assert signed_record['committed_debits']==1 and signed_record['withheld_after_commit'] and not signed_record['response_sent']
    committed = signed_record['statement']
    cut = read(customer,'status_cutoffs/1.json')
    order_id = cut['order_id']
    public.alias(order_id)
    order = read(customer,'orders/'+cut['order_sha256']+'.json')['order']
    identity_bank = identity.public(read(bank,'public_export.json'),build.identity)
    original_bank = read(customer,'trusted/bank.json')
    assert identity_bank==original_bank and identity_bank['run_id']==cut['run_id']==order['run_id']
    verified = statement.verify(committed,order,(identity_bank['public_keys'],))
    assert verified['state']=='POSTED' and cut['payment']=='UNCONFIRMED' and cut['kitchen']=='NOT_SENT'
    evidence = dict(status='PASS_ORIGINAL_BANK_SIGNATURE_AND_CUSTOMER_ORDER',observation=public.observation(order,committed),
        original_statement_sha256=public.sha(public.canon(committed)),order_sha256=c.sha(order),
        original_issuer_key_id=committed['signature']['key_id'],bank_debits=1,customer_before='BANK_DELIVERY_UNKNOWN',
        authority_restored=False)
    if args.reconciled:
        accepted=read(customer,'accepted_statement.json')
        assert accepted['order']==order and accepted['statement']==committed
        assert statement.verify(accepted['statement'],order,(identity_bank['public_keys'],))==verified
        assert accepted['review']['result']['decision']=='ACCEPT'
        evidence.update(customer_after='PAYMENT_CONFIRMED',original_signature_preserved=True)
    print(json.dumps(evidence,sort_keys=True))


if __name__=='__main__':
    main()
