"""Single-use private ordinary estimate. Public training pin only, never a fallback."""
import hashlib
import secrets
import os
import time
import json
import stat
import fcntl
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from config import pilot_genesis as g
from . import estimate_review as original, public_documents as p
from .public_documents import require, digest, shape

PURPOSE = 'MATH2_HOP22_FINISH_TRAINING_SOURCE_EXAM_ONLY_V1'
KEY = 'a6899f10c375db3d6f9c2334eac99a252243228505b0f8be734304d2af4332af'
REVIEWER = '/root/green_revision_reviewer'
MODE = 'green.ordinary.training.catalogue.2'
POLICY = dict(profile=MODE, purpose=PURPOSE, key=KEY, reviewer=REVIEWER,
              source='70cb7f5395866a49b0a085139e3d0874f40917afc8173055f10eba2fedb6c4fe',
              module='eaa304ab906ac9e16a5ea51adfda04cf4e18c784bb35f86db1844aac11dfbe7a',
              use='one-local-estimate-only', commerce=False)


def policy(build):
    manifest, r = g.build_facts(build)
    if r.get('catalogue_window') != MODE:
        require('training_source' not in r, 'mixed_issuer_policy')
        return original
    require(r.get('training_source') == POLICY and 'detached_catalogue' not in r
            and r['r10_profile'] == 'ordinary' and r['execution_scope'] == 'R10_PRIVATE_LOOPBACK_ORDINARY'
            and r['catalogue_review'] == 'green.ordinary.catalogue.1'
            and r['source_inputs'] == manifest['pins'] and r['model_or_effect_execution_allowed'] is False
            and r['reviewer'] == REVIEWER != r['author'] and r['review_decision_sha256'], 'training_policy')
    return Training


def signed(proof, expected):
    shape(proof, 'decision signature')
    require(original.canonical(proof['decision']) == original.canonical(expected), 'training_scope')
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(KEY)).verify(
            bytes.fromhex(proof['signature']), original.canonical(expected))
    except (ValueError, TypeError, p.InvalidSignature) as exc:
        raise ValueError('training_signature') from exc


def channel_identity(config):
    shape(config, 'entry settings input pipes')
    shape(config['pipes'], 'printer carrier')
    names = []
    for pair in config['pipes'].values():
        require(type(pair) is list and len(pair) == 2, 'training_pipe_pair')
        for pos, fd in enumerate(pair):
            require(type(fd) is int and fd > 2 and stat.S_ISFIFO(os.fstat(fd).st_mode)
                    and os.fstat(fd).st_uid == os.getuid()
                    and fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE == (os.O_RDONLY, os.O_WRONLY)[pos],
                    'training_pipe')
            names.append(fd)
    require(len(set(names)) == 4, 'training_pipe_reuse')
    return original.fingerprint(config)


def challenge(window, config):
    g.recheck_build(window.build)
    require(policy(window.build) is Training and not window.used and not window.config
            and not window.challenge, 'training_start_only')
    domain = window.home.domains
    now = int(time.time())
    end = min(now + 3600, domain.lease(), config['entry']['grant']['value']['until'])
    require(now < end, 'no_training_lease')
    record = dict(purpose=PURPOSE+'.SESSION', reviewer=REVIEWER,
        decision='REBIND_ONLY' if window.home.snapshot()['turns'] else 'READY',
        build=window.build.identity, review=hashlib.sha256(window.build.review_bytes).hexdigest(),
        nonce=secrets.token_hex(32), owner=digest([domain.owner(), domain.card()]),
        route=channel_identity(config), issued=now, until=end)
    window.challenge = dict(record)
    return record


def validate(window, cfg, proof):
    from . import home_open as op
    require(policy(window.build) is Training and window.challenge and proof, 'issuer_not_connected')
    session = window.challenge
    signed(proof, session)
    g.recheck_build(window.build)
    domain = window.home.domains
    require(session['issued'] <= time.time() < min(session['until'], domain.lease()), 'training_expired')
    require(session['route'] == channel_identity(cfg) and session['owner'] == digest([domain.owner(), domain.card()])
            and session['build'] == window.build.identity
            and session['review'] == hashlib.sha256(window.build.review_bytes).hexdigest(), 'training_binding')
    shape(cfg['input'], 'message fields')
    settings = cfg['settings']
    shape(settings, 'requested_date cards ads trust ceiling')
    require(cfg['input']['fields']['date'] == settings['requested_date'], 'wrong_date')
    grant = op.eligible(cfg['entry'], settings['trust'], op.est.now())
    require(grant['module'] == POLICY['module'] and grant['source_sha256'] == POLICY['source'], 'training_source')
    require(set(settings['ads']) == set(op.DIRECTIONS), 'training_ads')
    parties = [domain.card(), cfg['entry']['card']]
    for direction, role in op.DIRECTIONS.items():
        ad = op.wire.listing(settings['ads'][direction], direction)
        require(ad['endpoint'] == settings['cards'][role], 'training_party')
        parties.append(ad['endpoint'])
    require(len({p.endpoint(c).public_key().public_numbers().n for c in parties}) == 4, 'training_owners')


def ready(provider, request):
    shape(request, 'nonce listing role')
    require(request['role'] == provider.role and request['listing'] == digest(provider.ad), 'wrong_terms_peer')
    return p.sign(provider.store, MODE+'.ready', request)


def bind(window, cfg, proof):
    require(not window.config and not window.used, 'already_bound')
    validate(window, cfg, proof)
    from . import home_open as op
    for direction, role in op.DIRECTIONS.items():
        rx, tx = cfg['pipes'][role]
        query = dict(role=role, nonce=secrets.token_hex(32), listing=digest(cfg['settings']['ads'][direction]))
        with os.fdopen(os.dup(tx),'wb') as out, os.fdopen(os.dup(rx),'rb',buffering=0) as inp:
            out.write(p.raw(query)+b'\n')
            out.flush()
            answer = inp.readline(262145)
        require(answer.endswith(b'\n') and len(answer)<=262144 and
                p.verify(cfg['settings']['cards'][role], MODE+'.ready', json.loads(answer)) == query,
                'training_handshake')
    validate(window, cfg, proof)
    window.config, window.session_proof = cfg, proof
    return window.challenge['decision']


class Training:
    PURPOSE = PURPOSE
    REVIEWER = REVIEWER

    def __init__(self, window):
        self.window = window

    def authorize(self, claim, proof, build, *, mode):
        w = self.window
        w.current()
        shape(claim, 'mode source source_sha256 build case turn task need terms profile role_receipt role_work '
              'ordinal commission binding until purpose revision origin anchor retained_module')
        grant = w.config['entry']['grant']['value']
        require(w.challenge['decision'] == 'READY' and w.used and not w.desk.session_closed
                and mode == claim['mode'] == 'open-home' and claim['build'] == build == w.build.identity
                and claim['purpose'] == 'revalidate' and claim['origin'] == 'catalogue'
                and claim['revision'] == claim['ordinal'] == 1 and all(claim.values())
                and claim['anchor'] == claim['role_work'] == digest(w.config['entry'])
                and claim['source_sha256'] == POLICY['source'] and claim['source'] == grant['source']
                and claim['profile'] == grant['scope'] and claim['role_receipt'] == grant['receipt']
                and claim['retained_module'] == POLICY['module'] and type(claim['until']) is int
                and time.time() < claim['until'] and original.fingerprint(claim) == w.frozen,
                'training_claim')
        signed(proof, dict(purpose=PURPOSE, reviewer=REVIEWER, decision='ACCEPT_FOR_EXAM',
               build=build, mode=mode, claim_sha256=w.frozen, source_sha256=claim['source_sha256'],
               until=claim['until'], session=original.fingerprint(w.session_proof)))
        return original.fingerprint(proof)

    def for_install(self, claim, proof, build, exam, module):
        self.authorize(claim, proof, build, mode='open-home')
        require(exam['status'] == 'EXAM_PASSED' and exam['module'] == module == claim['retained_module']
                and exam['source_sha256'] == claim['source_sha256'] and exam['source'] == claim['source'],
                'review_exam_binding')


def verifier(desk):
    if policy(desk.build) is original:
        return original
    from .catalogue_window import Desk
    require(type(desk) is Desk and desk.window.desk is desk, 'training_window_required')
    return Training(desk.window)

def history(home, job):
    """Verify receipt provenance without instantiating a desk or a verifier lease."""
    card = home.domains.card()
    build = home.domains.build
    row = p.verify(card, 'estimate.review_request', job['review_request'])
    claim = job['claim']
    retained = p.verify(card, 'estimate.reusable_source', job['retained']['grant'])
    read = p.verify(card, 'estimate.read', job['read_grant'])
    final = p.verify(card, 'estimate.training_result', job['training_result'])
    entry, = job['history']
    work = entry['work']
    install = p.verify(card, 'estimate.install', work['install'])
    grant = p.verify(job['origin_entry']['card'], 'estimate.reusable_source', job['origin_entry']['grant'])
    from . import home_open as op
    require(read['case'] == job['id'] and read['issuer'] == card['signer'] and read['scope'] == op.READ
            and final['issuer'] == card['signer'] and final['entry'] == digest(entry)
            and final['request'] == digest(job['review_request']) and final['technical'] == digest(job['technical'])
            and retained['original_claim'] == digest(claim) and retained['module'] == POLICY['module']
            and retained['source'] == claim['source'] and retained['source_sha256'] == POLICY['source']
            and retained['role_receipt'] == grant['receipt'] and retained['role_work'] == digest(job['origin_entry'])
            and len(job['exams']) == 1 and job['exams'][0]['status'] == 'EXAM_PASSED'
            and install['source'] == POLICY['source'] and install['issuer'] == card['signer']
            and install['case'] == job['id'], 'training_result_changed')
    require(row['issuer'] == card['signer'] and row['scope'] == PURPOSE and row['reviewer'] == REVIEWER
            and row['entry'] == digest(job['origin_entry']) == claim['anchor'] == claim['role_work']
            and row['case'] == job['id'] == claim['case'] == install['case'] == retained['case']
            and row['turn'] == job['turn'] == claim['turn'] == retained['turn']
            and row['build'] == build.identity == claim['build'] == retained['build']
            and row['read'] == digest(job['read_grant']) and row['message'] == digest(home.turn(row['turn']))
            and row['fingerprint'] == original.fingerprint(claim)
            and claim['source'] == grant['source'] and claim['source_sha256'] == POLICY['source']
            and claim['role_receipt'] == grant['receipt'] and job['technical'] == job['review']['proof']
            and install['review'] == digest(job['review']) and retained['install'] == digest(work['install'])
            and install['module'] == claim['retained_module'] == POLICY['module'] == work['native']['module_sha256']
            and install['exam'] == work['exam'] == job['exams'][0]['exam'] == retained['exam']
            and retained['receipt'] == entry['receipt'] == job['receipt_sha256']
            and job['statement'] == entry['statement'], 'training_history')
    signed(job['technical'], dict(purpose=PURPOSE, reviewer=REVIEWER, decision='ACCEPT_FOR_EXAM',
           build=build.identity, mode='open-home', claim_sha256=row['fingerprint'],
           source_sha256=claim['source_sha256'], until=claim['until'], session=row['session']))
