"""Controlled single-period service. Only the buyer may lose the initial reply."""
from dataclasses import asdict, replace
from hedgehog.domains.testflix import contracts_v01 as c, evidence_v01 as e, kernel_adapter_v01 as k
from hedgehog.domains.testflix import semantic_adapter_v01 as sem, mock_world_v01 as world
from .study_home import StudyHome, hc, p, digest, require

class PeriodHome(StudyHome):
    roles=('buyer','service')
    unit='EUR_MINOR'
    def capacity(self):
        return self.facts['hard_ceiling_minor'] if self.role=='buyer' else 0

    def request(self,revision,price):
        req=c.request_from_plain_v01(dict(self.facts,purchase_consent=True,approved_prices_minor=[price]))
        require(revision in (1,2),'revision')
        if revision==2:
            req=replace(req,catalog=tuple(replace(plan,price_minor=700) if plan.plan_id=='plan:cd79'
                else plan for plan in req.catalog))
        c.validate_request_v01(req)
        return req

    def packet(self,kind,body):
        return self.sign('period.'+kind,dict(order=self.facts['order_id'],issuer=self.card['signer'],
            audience=self.contract['peer']['signer'],body=body))

    def read(self,kind,signed):
        peer=self.contract['peer']
        row=p.verify(peer,hc.SCOPE+'.period.'+kind,signed)
        require(row['order']==self.facts['order_id'] and row['issuer']==peer['signer']
                and row['audience']==self.card['signer'],'wrong_order')
        return row['body']

    def step(self,action,v):
        if self.role=='buyer':
            return self.buyer(action,v)
        if action=='reprice' and self.phase=='OPEN':
            changes=self.packet('catalog',dict(revision=2,old=500,new=700,plan='plan:cd79'))
            self.log('REVISED','Current terms changed',dict(changes=changes))
            return changes
        if action=='execute':
            choice=self.read('order',v)
            require(self.phase=='REVISED','order_already_submitted')
            require(choice['revision']==2 and choice['update']==digest(self.payload('changes')),'price_changed')
            req=self.request(2,choice['amount'])
            plan=c.plan_by_id_v01(req,choice['plan'])
            require(plan.price_minor==choice['amount'] and choice['decision']=='BUY_THIS_PERIOD'
                    and choice['terms']==digest(e.plain_value_v01(req)),'terms')
            self.handler=e.TestflixHandlerV01()
            self.log('DISPATCHED','One admitted period',dict(order=v,review=self.review(choice)))
            h=self.handler
            self.report=h.handle_v01(req)
            r=self.report
            require(r['semantics']['selected_plan']==plan,'selected_plan')
            e.validate_report_v01(r)
            q=e.validate_quote_v01(req,r['semantics'],r['quote'])
            receipt=self.packet('paid',dict(order_sha=digest(v),plan=plan.plan_id,amount=plan.price_minor,
                payment=r['payment']['output'],receipt=r['payment']['receipt'].artifact_id,
                period=r['entitlement'].entitlement_id,session=r['session'].session_id,
                start=req.now,end=q['period']['valid_to'],used=q,report=digest(e.report_to_plain_v01(r))))
            self.log('PAID','One committed payment and period',dict(receipt=receipt,review=self.review(receipt)))
            return receipt
        require(hasattr(self,'handler'),'original_service_required')
        h=self.handler
        r=self.report
        if action=='reissue':
            h.request_entitlement_from_payment_v01(r['payment'],r['entitlement'].candidate,r['request'])
            raise AssertionError('duplicate_period')
        if action=='status':
            ask=self.read('read',v)
            require(self.phase=='PAID' and ask['original']==digest(self.payload('order')),'read_scope')
            receipt=self.payload('receipt')
            self.log('READ','Historical result only',dict(read=v,original=digest(receipt)))
            return receipt
        if action=='continue':
            fresh=self.read('play',v)
            require(self.phase=='READ' and fresh['paid']==digest(self.payload('receipt'))
                    and fresh['decision']=='RESUME_SAME_PERIOD','fresh_basis')
            self.log('CONTINUING','Limited device and session checks',dict(fresh=v))
            self.inspect_period()
            history=e.history_to_plain_v01(h.history_v01())
            result=self.packet('result',dict(payment=digest(self.payload('receipt')),request=digest(v),
                history=digest(history),end=h.now,period=r['entitlement'].entitlement_id,
                periods=len(h.entitlements),consumed=e.plain_value_v01(h.consumed_periods)))
            self.log('ENDED','Original period ended without renewal',dict(result=result,review=self.review(result)))
            return result
        raise ValueError('service_action')

    def buyer(self,action,v):
        if action=='choose':
            require(self.phase in ('OPEN','PREPARED'),'already_reserved')
            version=1 if self.phase=='OPEN' else 2
            change=v.get('changes')
            if version==2:
                require(self.read('catalog',change)==dict(revision=2,old=500,new=700,plan='plan:cd79'),'catalog')
            req=self.request(version,v['amount'])
            plan=c.plan_by_id_v01(req,v['plan'])
            require(v['decision']=='BUY_THIS_PERIOD' and v['amount']==plan.price_minor,'consent')
            meaning=sem.collect_semantics_v01(req)
            require(meaning['selected_plan']==plan,'explicit_choice')
            quote=k.collect_quote_work_v01(req,meaning)
            used=e.validate_quote_v01(req,meaning,quote)
            selection=e.review_user_selection_v01(req,meaning,quote)
            e.validate_user_selection_v01(selection,req,meaning,quote)
            doc=self.packet('order',dict(decision=v['decision'],plan=used['quote']['plan_id'],amount=used['quote']['price_minor'],
                revision=version,terms=digest(e.plain_value_v01(req)),update=digest(change)))
            proof={key:e.plain_value_v01(quote[key]) for key in ('results','host_attempts','host_events')}
            self.log('PREPARED' if version==1 else 'READY','Explicit terms and quote',
                dict(order=doc,input=v,used=used,work=proof,selection=e.plain_value_v01(selection),review=self.review(doc)))
            return doc
        if action=='submit':
            require(self.phase=='READY' and v==self.payload('order'),'uncertain_or_stale')
            self.log('UNKNOWN','Payment pending original receipt',dict(submitted=v),hold=v['value']['body']['amount'])
            return v
        if action=='lookup' and self.phase=='UNKNOWN':
            require(v=='READ_ORIGINAL','read_consent')
            ask=self.packet('read',dict(original=digest(self.payload('submitted')),basis=self.head))
            self.log('LOOKUP','Read once',dict(ask=ask))
            return ask
        if action=='accept' and self.phase=='LOOKUP':
            reply=self.read('paid',v)
            order=self.payload('submitted')
            terms=order['value']['body']
            require(reply['order_sha']==digest(order) and reply['amount']==terms['amount']==self.balance['pending']
                    and reply['plan']==terms['plan'] and reply['used']==self.payload('used'),'payment_binding')
            self.log('RECOVERED','Reconciled the original payment',dict(receipt=v,review=self.review(reply)),settle=reply['amount'])
            return
        if action=='play' and self.phase=='RECOVERED':
            require(v=='RESUME_SAME_PERIOD','fresh_playback_decision')
            grant=self.packet('play',dict(paid=digest(self.payload('receipt')),decision=v,head=self.head))
            self.log('REQUESTED','Only the current period',dict(play=grant))
            return grant
        if action=='finish' and self.phase=='REQUESTED':
            result=self.read('result',v)
            require(result['period']==self.payload('receipt')['value']['body']['period'] and result['periods']==1
                    and result['request']==digest(self.payload('play')),'continuation_binding')
            self.log('ENDED','One period, no renewal',dict(result=v,review=self.review(v)))
            return
        raise ValueError('buyer_action')

    def inspect_period(self):
        h=self.handler
        r=self.report
        req=r['request']
        start=req.now
        session=r['session']
        period=r['entitlement']
        subject=period.entitlement_id
        end=period.candidate.valid_to
        def at(t):
            h.advance_clock_v01(t)
        def probe(t,grant,ttl=None):
            at(t)
            verdict='AVAILABLE'
            try:
                if ttl is None:
                    c.validate_playback_basis_v01(c.playback_basis_v01(grant,period,h.devices),t+4)
                else:
                    c.validate_playback_request_v01(play('test:boundary',t,ttl),period,h.devices,h.active,t)
            except ValueError as exc:
                verdict=str(exc)
            self.log('CHECK',verdict,dict(time=t,effective=t+4,device=asdict(h.devices[0]),period=subject,
                session=asdict(grant),ttl=ttl,verdict=verdict,calls=len(world.CALLS)))
        def device(uid,t):
            at(t)
            h.grant_device_v01(c.DeviceGrantRequestV01(uid,req.user_id,req.device_id,req.content_id,t,t+86400,1080))
        def play(uid,t,ttl):
            return c.PlaybackRequestV01(uid,req.user_id,subject,req.device_id,req.content_id,t,ttl,1080)
        def stop(uid,t,s):
            at(t)
            h.handle_event_v01(c.StopPlaybackV01(uid,req.user_id,s.session_id,t))
        probe(start+95,session)
        at(start+100)
        h.set_device_state_v01((replace(h.devices[0],permitted_content_ids=()),))
        self.log('REVOKED','Device scope withdrawn',dict(time=h.now,device=asdict(h.devices[0])))
        probe(start+100,session)
        device('local:regrant',start+110)
        probe(start+120,session)
        at(start+130)
        h.handle_event_v01(c.InformationRequestV01('local:read',req.user_id,subject,h.now))
        for dt in (-1,0,1):
            probe(session.candidate.valid_to-4+dt,session)
        stop('local:stop',start+7210,session)
        at(start+7230)
        h.handle_event_v01(play('local:resume',h.now,60))
        stop('local:close',start+7260,h.sessions[-1])
        device('local:day30',end-600)
        probe(end-60,session,61)
        h.handle_event_v01(play('local:last',h.now,60))
        for dt in (-1,0,1):
            probe(end-4+dt,h.sessions[-1])
            probe(end-4+dt,h.sessions[-1],60)
        stop('local:end',end+10,h.sessions[-1])
