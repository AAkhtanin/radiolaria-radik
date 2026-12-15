"""Join a consumed Home decision, an addressed signed offer and one kitchen receipt."""
import http.client
import re

from . import public_documents as p


def error_code(error):
    if isinstance(error, (OSError, http.client.HTTPException)):
        return 'supplier_home_connection_unavailable'
    if type(error) is ValueError and re.fullmatch('[a-z][a-z_]{0,90}', str(error)):
        return str(error)
    return 'supplier_home_document_unavailable'


def command(home, action, turn):
    p.digest_format(turn)
    job = home.prior_job(turn, 'personal')
    p.require(job and job['state'] == 'SUPPLIER_DOCUMENT_VERIFIED'
              and job['source_decision']['choice'] == 'supplier_document', 'supplier_home_no_verified_offer')
    summary, saved = home.supplier.home_exchange(turn)
    p.require(summary == job['delivery'] and saved['request']['value']['id'] == job['request'],
              'supplier_home_delivery_binding')
    if action == 'supplier_home_document':
        return dict(exchange=saved, supplier=home.supplier.home_publisher(saved))
    receipt = home.stock.lookup_delivery(summary['delivery_id'])
    if receipt is not None:
        p.require(receipt['input'] == summary, 'supplier_home_receipt_binding')
    if action == 'supplier_home_receipt':
        return dict(receipt=receipt)
    if receipt is None:
        receipt = home.stock.accept(summary['delivery_id'], current=lambda: home.supplier.require_current_home(saved))
    return dict(receipt=receipt)
