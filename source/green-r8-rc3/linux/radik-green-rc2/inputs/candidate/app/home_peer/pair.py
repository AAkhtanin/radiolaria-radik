"""Optional two-owner policy for an enrolled stock peer. No private key access."""
import base64
import hashlib
import time
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from .protocol import digest, insist, wire, verify, request_current

ROLES=('supplier','station')
PACKAGE='22a00b8ec8c934de441ed864346ec4069c4ca02c5f118a071d8333f1e78264ca'
PURPOSE='green.supplier.discovery-and-status.v1'
ISSUE='green.supplier.issue-one.v2'


def field(data):
    return len(data).to_bytes(4,'big')+data


def verify_owner(key, signed, body):
    insist(set(signed)=={'body','signature'} and wire(signed['body'])==wire(body),'pair_grant_changed')
    try:
        kind,text=key.split(' ')
        public=base64.b64decode(text,validate=True)
        raw=public[-32:]
        alg=field(b'ssh-ed25519')
        insist(kind=='ssh-ed25519' and public==alg+field(raw),'pair_owner_key')
        parts=signed['signature'].splitlines()
        insist(parts[0]=='-----BEGIN SSH SIGNATURE-----' and parts[-1]=='-----END SSH SIGNATURE-----','pair_signature')
        data=base64.b64decode(''.join(parts[1:-1]),validate=True)
        sig=data[-64:]
        domain=field(b'radik-green-pair-v1')+field(b'')+field(b'sha512')
        insist(data==b'SSHSIG\0\0\0\1'+field(public)+domain+field(alg+field(sig)),'pair_signature')
        Ed25519PublicKey.from_public_bytes(raw).verify(sig,b'SSHSIG'+domain+field(hashlib.sha512(wire(body)).digest()))
        return raw
    except (InvalidSignature,IndexError,TypeError,AttributeError,ValueError) as error:
        raise ValueError('pair_signature_refused') from error


def status(policy,roster,build):
    auth=policy['pair']
    insist(set(auth)=={'version','build','agreement'} and auth['version']=='permanent-pair.v1'
           and auth['build']==build and not policy['release'] and policy['list']
           and roster['implementation']['archive_sha256']==PACKAGE,'pair_profile')
    agreement=auth['agreement']
    body=agreement['supplier']['body']
    insist(set(agreement)==set(ROLES) and set(body)=={'purpose','archive','supplier','station','approved_at','until'}
           and body['purpose']==PURPOSE and body['archive']==PACKAGE,'pair_scope')
    keys=set()
    for role,peer in zip(ROLES,('provider','station')):
        owner=body[role]
        insist(set(owner)=={'installation','owner_key','policy_until'}
               and owner['installation']==roster['peers'][peer]['installation']
               and type(owner['policy_until']) is int and body['until']<=owner['policy_until'],'pair_owner')
        keys.add(verify_owner(owner['owner_key'],agreement[role],body))
    insist(len(keys)==2 and body['supplier']['installation']!=body['station']['installation'],'pair_distinct_owners')
    insist(type(body['approved_at']) is int and type(body['until']) is int
           and body['approved_at']<=time.time()<min(body['until'],policy['until'],roster['until']),'pair_expired')
    return body


def authorize(policy,roster,build,request,agreement):
    parent=status(policy,roster,build)
    value=verify(roster,'station','CASE_QUESTION',request)
    request_current(value,roster)
    insist(value.get('schema')=='green.home.peer_question.v01' and value['quantity']==2
           and value['message']==value['case'],'pair_home_request')
    body=agreement['supplier']['body']
    expected=dict(purpose=ISSUE,parent=digest(wire(parent)),build=build,roster=digest(wire(roster)),
                  request=digest(wire(request)),archive=PACKAGE,source=value['target'],recipient=value['source'],
                  quantity=2,approved_at=body['approved_at'],until=body['until'])
    insist(set(agreement)==set(ROLES) and wire(body)==wire(expected),'pair_issue_scope')
    for role in ROLES:
        verify_owner(parent[role]['owner_key'],agreement[role],body)
    insist(type(body['approved_at']) is int and type(body['until']) is int and
           parent['approved_at']<=body['approved_at']<=time.time()<body['until']<=min(
               value['until'],parent['until'],policy['until']),'pair_issue_expired')
    return body
