"""A detached technical decision can cover only one exact frozen source and need."""
from hashlib import sha256
import json
import time

KEY='252d851cbe5ab079d587f88faa60d2403d211f990fcdeac1579229a65477b514'
PURPOSE='R10_SOURCE_EXAM_ONLY_V1'
REVIEWER='/root/green_revision_reviewer'


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def fingerprint(x):
    return sha256(canonical(x)).hexdigest()


def authorize(claim,proof,build,*,mode):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    if set(proof)!={'decision','signature'} or mode not in ('offline-control','open-home'):
        raise ValueError('decision_format')
    if mode=='open-home':
        required='mode source source_sha256 build case turn task need terms profile role_receipt role_work ordinal commission binding until'
        required+=' purpose revision origin'
        if claim.get('origin') not in ('catalogue','live-author'):
            raise ValueError('unknown_origin')
        if claim.get('purpose')=='revalidate':
            required+=' anchor retained_module'
            if claim.get('revision') in (2,3):
                required+=' previous'
            elif claim.get('revision')!=1 or claim.get('origin')!='catalogue':
                raise ValueError('reuse_scope')
            if claim.get('ordinal')!=1:
                raise ValueError('reuse_ordinal')
        elif (claim.get('purpose')!='commission' or claim.get('revision')!=1
                or claim.get('origin')!='live-author'):
            raise ValueError('source_scope')
        if set(claim)!=set(required.split()) or not all(claim.values()) or claim['ordinal'] not in (1,2):
            raise ValueError('review_scope')
    d=proof['decision']
    expected=dict(purpose=PURPOSE,reviewer=REVIEWER,decision='ACCEPT_FOR_EXAM',build=build,
                  mode=mode,claim_sha256=fingerprint(claim),source_sha256=claim['source_sha256'],
                  until=claim['until'])
    if (canonical(expected)!=canonical(d) or claim['mode']!=mode or claim['build']!=build
            or type(d['until']) is not int or not time.time()<d['until']
            or not 0<len(claim['source'].encode('ascii'))<=4096
            or sha256(claim['source'].encode('ascii')).hexdigest()!=claim['source_sha256']):
        raise ValueError('unreviewed_or_expired_source')
    Ed25519PublicKey.from_public_bytes(bytes.fromhex(KEY)).verify(bytes.fromhex(proof['signature']),canonical(d))
    return fingerprint(proof)


def for_install(claim,proof,build,exam,module):
    authorize(claim,proof,build,mode='open-home')
    if claim.get('purpose')=='revalidate' and module!=claim['retained_module']:
        raise ValueError('retained_module_changed')
    if not (exam['status']=='EXAM_PASSED' and exam['module']==module and
            exam['source_sha256']==claim['source_sha256'] and exam['source']==claim['source']):
        raise ValueError('review_exam_binding')
