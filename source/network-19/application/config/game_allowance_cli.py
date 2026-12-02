"""Local coordinator entry with explicit game terms and ordinary installation enrollment."""

import argparse
import json
import os
from pathlib import Path
import runpy

C = Path(__file__).resolve().parent.parent
H = C.parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('initialize', 'initialize-cart', 'top-up', 'enroll', 'recover-absent', 'snapshot'))
    parser.add_argument('root', type=Path)
    parser.add_argument('--world')
    parser.add_argument('--expires', type=int)
    parser.add_argument('--ceiling', type=int)
    parser.add_argument('--actor')
    parser.add_argument('--attempt')
    parser.add_argument('--case', type=Path)
    args = parser.parse_args()
    root = args.root.absolute()
    assert root.resolve(strict=True)==root and root.parent==H and root.stat().st_uid==os.getuid()
    assert root.name.startswith(('CONTROL_','LIVE_'))
    entry=runpy.run_path(str(C/'config/pilot_cli.py'),run_name='private_game_allowance_loader')
    build=entry['admit_sources']()
    entry['enter_environment'](build)
    from app import game_role_budget as ledger
    from config import pilot_genesis as g, pilot_installation, pilot_layout

    if args.action == 'initialize-cart':
        from app import network08_identity as identity, shared_cart_author as author, network16_context
        assert args.case is not None and args.actor == 'customer' and args.world is not None
        project = root/'customer'
        case = json.loads(identity.read(args.case.absolute()))
        assert case['world'] == args.world
        doc = author.document(case)
        with pilot_installation.administrative_lock(project) as descriptor:
            with pilot_layout.entered(build,project,administrative_lock_fd=descriptor):
                local = json.loads(g.read(project,g.GENESIS))
                policy = json.loads(g.read(project,'state/pilot_owner_policy.json'))
                assert args.expires <= policy['expires_at'] and args.ceiling <= policy['max_cumulative_attempts']
                terms = ledger.cart_terms(case,args.expires,args.ceiling,local['installation_id'],build.identity)
                print(json.dumps(dict(terms=terms,decision_sha256=g.digest(terms)),sort_keys=True),flush=True)
                ledger.initialize(root,terms,decision=input().strip())
                value = dict(schema=ledger.CART_SCHEMA,actor='customer',world=args.world,
                    installation=local['installation_id'],build=build.identity,approval_sha256=g.digest(terms))
                guard = dict(schema=network16_context.SCHEMA,participant='customer',world=args.world,
                    goal=case['question'],criterion=author.typed_cart.CRITERION,source=doc.decode(),source_sha256=g.digest(doc))
                g.exclusive(project,network16_context.SCOPE,g.canonical(guard))
                g.exclusive(project,ledger.SCOPE,g.canonical(value))
    elif args.action in ('initialize','top-up'):
        terms=ledger.terms(args.world,args.expires,args.ceiling)
        print(json.dumps(dict(terms=terms,decision_sha256=g.digest(terms)),sort_keys=True),flush=True)
        command=input().strip()
        action=ledger.initialize if args.action=='initialize' else ledger.top_up
        action(root,terms,decision=command)
    elif args.action=='enroll':
        assert args.actor in ledger.SEATS
        project=root/args.actor
        local=json.loads(g.read(project,g.GENESIS))
        assert local['initial_build_id']==build.identity
        with ledger.book(root) as db:
            ledger._approved_cart(db, None)
            assert db.execute('SELECT world FROM game').fetchone()==(args.world,)
            db.execute('INSERT OR IGNORE INTO seats VALUES(?,?)',(args.actor,local['installation_id']))
            assert db.execute('SELECT installation FROM seats WHERE actor=?',(args.actor,)).fetchone()==(local['installation_id'],)
        value=dict(schema=ledger.SCHEMA,actor=args.actor,world=args.world,installation=local['installation_id'],
                   build=build.identity)
        g.exclusive(project,ledger.SCOPE,g.canonical(value))
    elif args.action=='recover-absent':
        assert args.actor in ledger.SEATS
        project=root/args.actor
        assert project.parent==root and project.resolve(strict=True)==project and project.is_dir()
        with pilot_installation.administrative_lock(project) as lock:
            with pilot_layout.entered(build,project,administrative_lock_fd=lock):
                ledger.reconcile_absent(root,project,args.attempt,lock_fd=lock)
    else:
        with ledger.book(root) as db:
            fields=('id','actor','installation','operation','round','role','context','status','reason')
            rows=[dict(zip(fields,row,strict=True)) for row in db.execute('SELECT * FROM claims ORDER BY rowid')]
            game=dict(zip(('world','expiry','ceiling','revoked'),db.execute('SELECT * FROM game').fetchone(),strict=True))
            approvals=[dict(zip(('sha256','ceiling','expiry','approved_at'),row,strict=True))
                       for row in db.execute('SELECT * FROM decisions ORDER BY rowid')]
            print(json.dumps(dict(game=game,claims=rows,approvals=approvals,remaining=ledger.remaining(db)),sort_keys=True))


if __name__=='__main__':
    main()
