"""Separately owned offline output desk. No model grant or business capability."""
import json
import secrets

from . import native_document as doc, native_authority as auth, public_documents as p
from .revision_book import digest, now, raw, require, transaction, PURPOSE, PROFILE

hosts=doc.hosts


def authenticated(scope,purpose,item):
    if scope['kind']=='fee':
        from .checked_tariff import verify
        return verify(item,scope['peers']['bank'],purpose)
    require(scope['kind']=='pickup','desk_profile')
    return p.verify(scope['roster']['kitchen']['card'],purpose,item)


def files(folder):
    return {f.name:auth.digest(f.read_bytes()) for f in sorted(folder.iterdir())}


def entries(db):
    return [json.loads(row[0]) for row in db.execute('SELECT body FROM actions ORDER BY seq')]


def past(folder):
    with transaction(folder/'actions.sqlite',cold=True) as db:
        return dict(entries=entries(db),files=files(folder/'issued'),active=False)


class Desk:
    """One process, one recipient. Only pending in-memory Host packets can be dispatched."""
    def __init__(self,folder,scope):
        self.path=folder/'actions.sqlite'
        self.out=folder/'issued'
        self.out.mkdir(mode=0o700)
        self.scope=raw(scope)
        self.goal=digest(scope)
        self.root='root:green:local_desk:'+self.goal[:24]
        self.definition=auth.admit_save('host:'+self.root).definition
        self.seen=set()
        with transaction(self.path) as db:
            db.execute('CREATE TABLE actions(seq INTEGER PRIMARY KEY,body BLOB)')
            self.record(db,'START',dict(root=self.root,goal=self.goal,
                        definition=auth.plain(self.definition)))

    def record(self,db,event,data):
        db.execute('INSERT INTO actions(body) VALUES(?)',(raw(dict(event=event,at=now(),data=data)),))

    def issue(self,target,exchange,owner):
        from . import stage08_save_preparation
        require(target in ('summary.txt','copy.txt') and target not in self.seen,'desk_single_use')
        self.seen.add(target)
        nonce=secrets.token_hex(32)
        ticket=exchange(nonce)
        body=authenticated(json.loads(self.scope),PURPOSE,ticket)
        facts=body['facts']
        view=facts['view']
        require(body['kind']=='READ' and body['goal']==self.goal and body['profile']==PROFILE
                and facts['challenge']==nonce and view['status']=='CURRENT' and view['confirmation']['valid'],
                'desk_not_current')
        result=view['projection']
        header=dict(goal=self.goal,head=view['head'],recipient=self.root)
        document=dict(header=header,projection=result,as_of=view['confirmation']['as_of'],
                      purpose='INFORMATION_ONLY')
        text=raw(document).decode()
        action=dict(root=self.root,target=target,read=digest(ticket),content_sha256=auth.digest(text.encode()),
                    result=view['head']['current'],until=min(result['until'],view['confirmation']['until']))
        key=digest(action)
        require(now()<action['until'] and owner('ALLOW_ONCE',action)==key,'desk_unapproved')
        with transaction(self.path) as db:
            self.record(db,'ALLOW_ONCE',action)

        task='task:desk:'+key[:32]
        consent='permission:desk:'+key
        def sources():
            require(now()<action['until'] and digest(ticket)==action['read'],'desk_expired')
            return [dict(text=raw(x).decode(),source_ref='revision:'+name,revision=view['head']['generation'],
                         sha256=auth.digest(raw(x))) for name,x in [('scope',header),('answer',result)]]

        samples=[]
        def policy():
            grant=entries(db)
            require([item['data'] for item in grant if item['event']=='ALLOW_ONCE'
                     and item['data']['target']==target]==[action],'desk_scope')
            revoked=any(item['event']=='REVOKE' and item['data']['key']==key for item in grant)
            policy=dict(revision=2 if revoked else 1,save_allowed=not revoked,
                        workspace_ref='radik:owned:output',consent_ref=None if revoked else consent,
                        valid_to=action['until'])
            samples.append(policy)
            return policy

        with transaction(self.path) as db:
            source=doc.CurrentDocumentSource(task,sources,policy,now)
            source.bind_release(lambda job: require(job['root_id']==self.root and job['directory']==self.out
                                and job['current']==source.current,'desk_save_owner'))
            current=source.current()
            data=dict(content=text,result_ref=result['parent'],source_scope_sha256=auth.digest(current['sources']),
                      target=target)
            job=dict(inputs=data,sources=current['sources'],consent_ref=consent,expires=action['until'],
                     current=source.current,directory=self.out,directory_identity=self.out.resolve(),root_id=self.root,
                     definition=self.definition,packet_id=None)
            inputs=auth.records({k:('REFERENCE' if k=='result_ref' else 'TEXT',v) for k,v in data.items()})
            # A Host takes exclusive custody of one admission. Never move it to the next Host.
            admitted=auth.admit_save('host:'+self.root+':effect:'+key[:16])
            require(admitted.definition==self.definition,'desk_executor_changed')
            clock=source.sample()
            host=hosts.build_root_work_execution_host_v01(owning_root_id=self.root,
                registry=doc.action.build_empty_action_commit_packet_registry_v02(),catalogue=(admitted,),
                packet_bindings=(),current_dependency_observations=clock.observations,
                logical_time_bridge=clock.logical_time_bridge,trusted_source=source)
            token=auth.CURRENT_SAVE.set(job)
            try:
                prepared,review,dependency,expires=auth.prepare_save(admitted,inputs,source,
                    dict(accepted_result=view['status']=='CURRENT',exact_current_sources=auth.digest(text.encode())==
                         action['content_sha256'],owner_policy=current['policy']['save_allowed']),
                    root_id=self.root,task_id=task,transaction_id='transaction:desk:'+key[:32],consent_ref=consent)
                clock=source.sample()
                packet,_=hosts.install_current_action_v01(host,**prepared,expected_revision=host.revision,
                    evaluation_time=clock.evaluation_time,evaluation_time_source=clock.evaluation_time_source,
                    evaluation_context_id=clock.evaluation_context_id)
                job.update(packet_id=packet,expires=expires)
                link=dict(key=key,packet=packet)
                self.record(db,'INSTALLED',dict(**link,identity=auth.plain(prepared['root_bound'].packet_identity),
                            admission=admitted.admission_id,root=auth.root_plain(review),dependency=dependency.content_sha256,
                            inputs=data,expires=expires))
            finally:
                auth.CURRENT_SAVE.reset(token)
        change=owner('INSTALLED',link)
        require(change in ('KEEP','REVOKE'),'desk_decision')
        with transaction(self.path) as db:
            if change=='REVOKE':
                self.record(db,change,link)
            self.record(db,'SUBMITTED_ONCE',link)
        with transaction(self.path) as db:
            before=files(self.out)
            token=auth.CURRENT_SAVE.set(job)
            try:
                clock=source.sample()
                boundary=len(samples)
                try:
                    registry,revision=hosts.dispatch_current_action_v01(host,packet_id=packet,task_id=task,
                        expected_revision=host.revision,evaluation_time=clock.evaluation_time,
                        evaluation_time_source=clock.evaluation_time_source,evaluation_context_id=clock.evaluation_context_id)
                except ValueError as error:
                    require(str(error)=='host_current_action_not_executable' and not job.get('readback')
                            and change=='REVOKE' and before==files(self.out),'desk_unconfirmed')
                    result=dict(status='REFUSED',reason=str(error))
                else:
                    context=registry.action_packet_fulfillment_attempt_contexts[-1]
                    require(context.receipt is not None and job['readback']['sha256']==action['content_sha256']
                            and change=='KEEP' and files(self.out)==dict(before,**{target:action['content_sha256']}),
                            'desk_unconfirmed')
                    result=dict(status='ISSUED',receipt=doc.abi.kernel_artifact_to_plain_dict_v01(context.receipt),
                                readback=job['readback'],host_revision=revision)
                result.update(link,read=digest(ticket),before=before,after=files(self.out),policy=samples,
                              dispatch_from=boundary)
                self.record(db,'OUTCOME',result)
                return result
            finally:
                auth.CURRENT_SAVE.reset(token)
