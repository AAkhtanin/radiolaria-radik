"""Run ordinary Green against bounded in-memory quote role responses."""

import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import types

HERE=Path(__file__).resolve().parent
H=HERE.parents[2]
C=H/'candidate'
GATE=H/'CONTROL_REVIEW.json'
DONOR='candidate/support/pizzeria/controlled_transport_base.py'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def critique(context):
    work=context['work']
    value=work['value']
    stamp=work.get('menu_confirmation')
    menu=next((r for s in context['sources'] if (r:=json.loads(s['text']))['type']=='quote_menu'),None)
    stock=next((r for s in context['sources'] if (r:=json.loads(s['text']))['type']=='quote_stock'),None)
    tick=value['as_of']
    same_price=bool(stamp and menu and
        (stamp['world'],stamp['issuer'],stamp['menu_revision'],stamp['currency'],
         stamp['mushroom'],stamp['lemonade'],stamp['menu_body_sha256'],stamp['roster_sha256'],
         stamp['original_evidence_sha256']) ==
        (menu['world'],menu['issuer'],menu['revision'],menu['currency'],
         menu['mushroom'],menu['lemonade'],menu['body_sha256'],menu['roster_sha256'],menu['evidence_sha256']))
    priced=bool(same_price and stamp['task']==context['task_id'] and stamp['priced_at']==tick
        and stamp['status']=='VERIFIED_FOR_PRICING' and stamp['scope']=='AS_OF_PRICING_ONLY'
        and stamp['verified_at']<=tick<stamp['valid_to']
        and stamp['original_evidence_sha256']!=stamp['confirmed_evidence_sha256'])
    fresh=work.get('kitchen_confirmation')
    if work['version']=='radik.green.stock_quote_measurements.v03':
        assert fresh['scope']=='AS_OF_STOCK_AND_RECIPE_ONLY' and fresh['world']==menu['world'] and fresh['at']==tick
        stock,=(row for row in fresh['records'] if row['type']=='quote_stock')
    else:
        assert fresh is None
    stock_current=bool(stock and stock['observed_at']<=tick<stock['valid_to'])
    if not priced:
        uncertainty='The Work input does not establish a signed confirmation of the original terms covering the pricing instant.'
    elif not stock_current:
        assert 'CURRENT_KITCHEN_STOCK' in value['missing'] and value['total_minor'] is None
        assert value['confirmed_pizzas'] is None
        uncertainty='The menu confirmation covers pricing. Kitchen availability is unconfirmed in its independent validity interval.'
    else:
        assert 'CURRENT_MENU' not in value['missing']
        uncertainty='The same signed menu terms are verified at the recorded pricing instant; no later availability or reservation is established.'
    return dict(verdict='ACCEPT' if priced else 'REVISE',
        checks=[dict(name=name,passed=passed) for name,passed in
            zip(('source_binding','candidate_binding','profile_contract','native_work_binding','uncertainty'),
                (True,True,True,priced,priced),strict=True)],
        supporting_claims=[0],uncertainty=uncertainty)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--review',required=True)
    p.add_argument('--sha256',required=True)
    p.add_argument('--bootstrap',action='store_true')
    p.add_argument('--seed',action='store_true')
    p.add_argument('cli',nargs=argparse.REMAINDER)
    args=p.parse_args()
    args.replay=args.drive=False
    args.cli=args.cli[1:] if args.cli[:1]==['--'] else args.cli
    assert H/args.review==GATE
    raw=GATE.read_bytes()
    assert sha(raw)==args.sha256
    gate=json.loads(raw)
    assert gate['status']=='ACCEPTED_PORTABLE_PIZZERIA_CONTROLLED_SOURCE' and gate['reviewer']=='/root/green_revision_reviewer'
    for name,digest in gate['files'].items():
        path=H/name
        assert path.resolve(strict=True)==path and sha(path.read_bytes())==digest
    data=Path(os.environ['RADIK_OFFLINE_DATA'] if args.seed else args.cli[args.cli.index('--data-root')+1])
    root=data.parent
    assert root.parent==H and re.fullmatch('CONTROL_[a-f0-9]{32}',root.name)
    assert data.name in ('customer','pizzeria','bank','kitchen')
    assert root.resolve(strict=True)==root and data.resolve(strict=False)==data
    path=H/DONOR
    fixture=types.ModuleType('quote_control_transport')
    fixture.__file__=str(path)
    body=path.read_bytes()
    assert sha(body)==gate['files'][DONOR]
    exec(compile(body,str(path),'exec'),vars(fixture))
    fixture.R,fixture.W,fixture.ROOT,fixture.CODE_ROOT,fixture.DATA_ROOT=H,Path('/etc'),root,C,data
    fixture.WRONG_ROOT=root/'denied_fixture'
    fixture.SELF=Path(__file__).resolve()
    fixture.ALLOW_BROWSER_LOOPBACK=True
    assert data.name=='customer'

    def semantic(context):
        # No arithmetic, cell IDs or tree topology in the provider stand-in.
        uncertainty='The supplied read-only observations define the scope of this quote.'
        role=context['role']
        if data.name!='customer':
            if role=='orchestrator':
                return dict(route='short',evidence_requests=context['available_exact_spans'],uncertainty=uncertainty)
            if role=='architect':
                source,=context['sources']
                span,=context['available_exact_spans']
                excerpt=source['text'].encode()[span['start']:span['end']].decode()
                fact=json.loads(excerpt)
                if data.name=='pizzeria':
                    assert fact['kind']=='CURRENT_TRAINING_MENU'
                    statement='Our signed menu offers whole mushroom pizzas at 14.25 GAME_EUR and lemonade at 2.50 GAME_EUR in this game.'
                elif data.name=='bank':
                    assert fact['kind']=='POSTED_TRAINING_PAYMENT' and fact['amount_minor']==6700
                    statement='The bank has a posted training payment of 67.00 GAME_EUR for this cart. The bank cannot determine kitchen status.'
                else:
                    assert fact['kind']=='TRAINING_TICKET_ACCEPTED'
                    statement='The kitchen issued a ticket for four mushroom pizzas and four lemonades. Cooking and readiness are unconfirmed.'
                return dict(claims=[dict(span,quote=excerpt,kind='support')],statement=statement,
                    program=dict(route='short',optional_exceptions=False),uncertainty=uncertainty)
            assert role=='critic' and context['work']['actual_results']
            return dict(verdict='ACCEPT',checks=[dict(name=name,passed=True) for name in
                ('source_binding','candidate_binding','profile_contract','native_work_binding','uncertainty')],
                supporting_claims=[0],uncertainty=uncertainty)
        assert context['topic']=='green_file_investigation_v01'
        if role=='orchestrator':
            return dict(file_operation='assess_quote',route='short',
                        evidence_requests=context['available_exact_spans'],uncertainty=uncertainty)
        if role=='architect':
            rows=context['admitted_fragments']
            correction=context.get('correction')
            if correction:
                assert correction['task']==context['task_id'] and correction['evidence']['amount_minor']==6700
                assert correction['failed_checks']==['native_work_binding','uncertainty']
                price=correction['evidence']['pricing']
                assert price['scope']=='AS_OF_PRICING_ONLY' and price['verified_at']<=price['priced_at']<price['valid_to']
            by_type={f['record']['type']:f['fragment_id'] for f in rows}
            selection=dict(left=by_type.get('quote_menu'),right=by_type.get('quote_stock'),
                           packing=by_type.get('quote_recipe'))
            return dict(file_check='check_stock_quote',selection=selection,
                        claims=[dict(fragment_id=f['fragment_id'],kind='support') for f in rows],
                        statement=('Use the checked pricing-only interval. Stock is a separately observed condition. No reservation was created.'
                                   if correction else 'Assess the quote using the original menu cutoff and admitted kitchen observations.'),
                        program=dict(route='short',optional_exceptions=False),uncertainty=uncertainty)
        assert role=='critic' and context['work']['root_return']
        result=critique(context)
        intent=json.loads((root/'RUN_INTENT.json').read_bytes())
        ledger=json.loads((data/'state/console_model_turns.json').read_bytes())
        count=len(ledger['attempts'])
        if intent.get('test_critic') in ('recorded_revise','repeat_revise') and (
                count==3 or intent['test_critic']=='repeat_revise'):
            assert result['verdict']=='ACCEPT'
            failed={'native_work_binding','uncertainty'}
            return dict(result,verdict='REVISE',checks=[dict(name=item['name'],passed=item['name'] not in failed)
                        for item in result['checks']],uncertainty='The candidate still states the original cutoff. Use the verified pricing-only interval, preserve stock observations, and avoid a reservation claim.')
        return result

    class LocalHTTPS(fixture.CatalogueOnlyHTTPS):
        def request(self,method,path,body=None,headers=None):
            assert not self.used and ((method,path,body)==('GET','/v1/models',None)
                or method=='POST' and path=='/v1/responses' and type(body) is bytes)
            assert headers['Authorization']=='Bearer synthetic-not-a-token'
            self.used,self.method,self.body=True,method,body
            if method=='POST':
                wire=json.loads(body)
                context=json.loads(wire['input'][0]['content'][0]['text'])
                scope='green_quote_scope.json' if data.name=='customer' else 'network16_participant_scope.json'
                marker=json.loads((data/'state'/scope).read_bytes())
                assert context['task']['goal']==marker['goal'] and context['task']['criterion']==marker['criterion']
                assert sorted(s['text'] for s in context['sources'])==sorted(
                    marker['documents'] if data.name=='customer' else [marker['source']])
                ledger=json.loads((data/'state/console_model_turns.json').read_bytes())
                row=ledger['attempts'][-1]
                role=context['role']
                local_index=('orchestrator','architect','critic').index(role)+1
                assert len(ledger['attempts'])%3==local_index%3
                turn=(len(ledger['attempts'])-1)//3+1
                assert row['outcome']=='PENDING' and row['attempt_id']==ledger['active_attempt_id'] and row['role']==role
                assert row['round_binding']['task_id']==context['task_id']
                if role=='critic' and data.name=='customer' and turn==1:
                    with (root/'CRITIC_WIRE.json').open('xb') as f:
                        f.write(body)
                        f.flush()
                        os.fsync(f.fileno())
                with (root/('wire_'+data.name+'_'+str(turn)+'_'+role+'.json')).open('xb') as f:
                    f.write(body)
                    f.flush()
                    os.fsync(f.fileno())
                with (root/(data.name+'_'+str(turn)+'_'+role+'_inert_post.json')).open('xb') as f:
                    f.write(fixture.canonical(dict(role=role,attempt_id=row['attempt_id'],
                                        wire_sha256=sha(body),provider_calls=0)))
                    f.flush()
                    os.fsync(f.fileno())

        def getresponse(self):
            assert self.used
            if self.method=='POST':
                payload=fixture.synthetic_stream(json.loads(self.body))
                media='text/event-stream'
            else:
                payload=fixture.canonical(dict(models=[dict(slug='gpt-6.1-sol',visibility='list')]))
                media='application/json'
            message=f'HTTP/1.1 200 OK\r\nContent-Type: {media}\r\nContent-Length: {len(payload)}\r\n\r\n'.encode()+payload
            response=http.client.HTTPResponse(fixture.FixtureSocket(message),method=self.method)
            response.begin()
            return response

    fixture.semantic_body=semantic
    fixture.CatalogueOnlyHTTPS=LocalHTTPS
    return fixture.bootstrap(args,gate)


if __name__=='__main__':
    raise SystemExit(main())
