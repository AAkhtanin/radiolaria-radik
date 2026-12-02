"""Closed, best-effort public telemetry from the actual game boundaries."""
import json
import os
import re
import time

WORLD=re.compile(r'portable:[0-9a-f]{32}\Z')
REF=re.compile(r'(?:g5pointer|file-return|file-cell|green-file-result|gameorder|mandate|merchantstatement|kitchenreceipt):[0-9a-f]{64}\Z')
TASK=re.compile(r'radik-task:[0-9a-f]{32}\Z')
PHASES={
    'menu.published':('pizzeria','g5pointer'),
    'discovery.matched':('drs','g5pointer'),
    'menu.received':('customer','g5pointer'),
    'quote.child.returned':('customer','file-return'),
    'quote.parent.consumed':('customer','file-return'),
    'quote.critic.accepted':('customer','radik-task'),
    'quote.critic.revise':('customer','radik-task'),
    'quote.correction.ready':('customer','radik-task'),
    'quote.correction.waiting':('customer','radik-task'),
    'quote.correction.started':('customer','radik-task'),
    'quote.correction.no_progress':('customer','radik-task'),
    'quote.saved':('customer','green-file-result'),
    'wallet.mandate.checked':('customer','gameorder'),
    'wallet.presentation.started':('customer','gameorder'),
    'wallet.presented':('customer','gameorder'),
    'bank.posted':('bank','gameorder'),
    'bank.refused':('bank','gameorder'),
    'kitchen.ticket':('kitchen','gameorder'),
    'kitchen.received':('customer','gameorder'),
}
RECEIPTS={'wallet.mandate.checked':'mandate','bank.posted':'merchantstatement','bank.refused':'merchantstatement',
          'kitchen.ticket':'kitchenreceipt','kitchen.received':'kitchenreceipt',
          'quote.child.returned':'file-cell','quote.parent.consumed':'file-cell','quote.saved':'radik-task'}
CAUSES={'wallet.mandate.checked':'green-file-result','kitchen.ticket':'merchantstatement'}


def validate(event):
    if type(event) is not dict or set(event)!={'version','world','service','phase','subject','receipt','cause','unix_ns'}:
        raise ValueError('telemetry_record_shape')
    phase=event['phase']
    role,subject=PHASES[phase]
    receipt=event['receipt']
    if event['version']!='green.game_trace_event.v01' or not WORLD.fullmatch(event['world']) or event['service']!=role:
        raise ValueError('telemetry_record_scope')
    if not event['subject'].startswith(subject+':') or not (REF.fullmatch(event['subject']) or TASK.fullmatch(event['subject'])):
        raise ValueError('telemetry_subject')
    if phase in RECEIPTS:
        if not receipt or not receipt.startswith(RECEIPTS[phase]+':') or not (REF.fullmatch(receipt) or TASK.fullmatch(receipt)):
            raise ValueError('telemetry_receipt')
    elif receipt is not None:
        raise ValueError('telemetry_unexpected_receipt')
    cause=event['cause']
    if phase in CAUSES:
        if not cause or not cause.startswith(CAUSES[phase]+':') or not REF.fullmatch(cause):
            raise ValueError('telemetry_cause')
    elif cause is not None:
        raise ValueError('telemetry_unexpected_cause')
    if type(event['unix_ns']) is not int or event['unix_ns']<=0:
        raise ValueError('telemetry_clock')
    return event


def mark(folder,service,world,phase,subject,*,receipt=None,cause=None):
    """Only typed identifiers enter the spool; never arbitrary attrs/errors."""
    try:
        now=time.time_ns()
        event=validate(dict(version='green.game_trace_event.v01',world=world,service=service,
            phase=phase,subject=subject,receipt=receipt,cause=cause,unix_ns=now))
        spool=folder/'game_trace'
        spool.mkdir(mode=0o700,exist_ok=True)
        raw=json.dumps(event,sort_keys=True,separators=(',',':')).encode()
        target=spool/(str(now)+'_'+phase+'.json')
        fd=os.open(target,os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_WRONLY,0o600)
        with os.fdopen(fd,'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except (KeyError,ValueError,TypeError,OSError):
        # Telemetry is secondary. Reconcile missing stages from signed evidence
        # in the report; never repeat a committed effect to replace an event.
        return False
    return True


def quote(project,phase,subject,*,receipt=None):
    path=project/'state/game_trace_scope.json'
    if not path.exists() and not path.is_symlink():
        return False
    try:
        from config import pilot_genesis
        scope=json.loads(pilot_genesis.read(project,'state/game_trace_scope.json',cap=256))
        if set(scope)!={'version','world'} or scope['version']!='green.game_trace_scope.v01':
            return False
        return mark(project,'customer',scope['world'],phase,subject,receipt=receipt)
    except (ValueError,TypeError,OSError):
        return False
