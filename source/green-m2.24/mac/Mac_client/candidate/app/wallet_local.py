"""Customer-local descriptor lookup and private instrument custody."""

from contextlib import contextmanager
import os
from pathlib import Path
import re
import stat
import time

from hedgehog.drs import LocalDRS
from hedgehog import drs_semantic_address_v01 as address, local_drs_resolver as resolver

from . import game_bank_action as root, network08_identity as identity, wallet_contract as w

c = w.c
DOMAIN = 'green_wallet_method'
ALIAS = 'Training payment method'
DESCRIPTOR = ('version','owner','world','purpose','reference','alias','active','expires_at')
LOOKUP_RESULT = ('descriptor','pointer','query_id','decision_id','proposal_sha256')
PRIVATE_FIELDS = ('cardholder','PAN','expiry')
RESOLVER_METADATA = dict(semantic_keys=[w.PURPOSE],drs_record_is_truth=False,
                         drs_hit_is_authority=False,drs_reuse_candidate_is_action_permission=False)


def read_control(folder, name):
    return c.decode(identity.read(folder/name))


def make_descriptor(context, expires, reference):
    return dict(version=w.MODE,owner=w.payment.CUSTOMER,world=context.config['run_id'],
                purpose=w.PURPOSE,reference=reference,alias=ALIAS,active=True,expires_at=expires)


def check_descriptor(value, context, now):
    c.shape(value,DESCRIPTOR)
    c.require(type(value['expires_at']) is int and now<value['expires_at']
        and type(value['reference']) is str and re.fullmatch('walletref:[a-p]{64}',value['reference'])
        and value['active'] is True
        and value == make_descriptor(context,value['expires_at'],value['reference']),
        'wallet_descriptor_not_current')
    return value


def build_pointer(value):
    data=c.canonical(value)
    return address.artifact_pointer_to_plain_data_v01(address.build_artifact_pointer_v01(
        storage_class='LOCAL_SEALED_EVIDENCE',object_reference=value['reference'],
        content_sha256=c.sha(value),media_type='application/json',byte_length=len(data),
        access_policy_id='scope:local_wallet_descriptor',sensitivity_class='SECRET_REFERENCE_ONLY',
        allowed_use_classes=('SUMMARY_ONLY',),forbidden_use_classes=('OPEN_ONE_ARTIFACT',),
        summary_read_permitted=True,payload_read_permitted=False))


class WalletMemory:
    def __init__(self, folder, context):
        self.folder, self.context = folder, context
        self.evidence_folder=folder
        self.store=LocalDRS(folder/'wallet_index')

    def register(self, reference, expires):
        value=check_descriptor(make_descriptor(self.context,expires,reference),self.context,int(time.time()))
        pointer=build_pointer(value)
        signed=c.sign(self.context.cap,self.context.keys,'WALLET_DESCRIPTOR',value,w.MANIFEST)
        resolver.write_semantic_record(self.store,resolver.SemanticDRSRecordInput(
            record_id=pointer['pointer_id'],domain=DOMAIN,semantic_keys=(w.PURPOSE,),
            content=dict(descriptor=signed,pointer=pointer)))

    def content(self, record_id):
        row=self.store.read_record('work',record_id)
        c.require(row['domain']==DOMAIN and row['layer']=='work','wallet_resolver_record_scope')
        content=row['content']
        c.shape(content,('descriptor','pointer',*RESOLVER_METADATA))
        c.require(all(content[key]==value for key,value in RESOLVER_METADATA.items()),
                  'wallet_resolver_metadata_changed')
        return {key:content[key] for key in ('descriptor','pointer')}

    def select(self, proposal_receipt, mandate):
        # Scope is checked before resolver scoring; neither a label nor a hit grants release.
        c.require(proposal_receipt['proposal']==w.LOOKUP,'wallet_typed_lookup_required')
        scope=self.context.current()
        c.require(scope['root']==w.payment.CUSTOMER and scope['run_id']==mandate['world'],
            'wallet_lookup_customer_scope')
        query=resolver.SemanticResolveQuery(query_id='wallet-query:'+c.sha(proposal_receipt),domain=DOMAIN,
            semantic_terms=(w.PURPOSE,),require_root_review=True)
        found=resolver.resolve_semantic_candidates(self.store,query,layers=('work',))
        c.require(found.candidate_count==1 and found.root_review_required,'wallet_lookup_missing_or_ambiguous')
        selected,=found.candidates
        c.require(not selected.action_permission_granted and not selected.direct_reuse_allowed
            and not selected.blocked and not selected.stale and not selected.quarantine_pressure
            and not selected.deadend_pressure and not selected.conflicting_provenance
            and not selected.changed_worldstate and not selected.poisoning_pressure,
            'wallet_candidate_claimed_authority')
        content=self.content(selected.record_id)
        value=c.verify(content['descriptor'],self.context.identity['public_keys'],'WALLET_DESCRIPTOR',w.MANIFEST)
        check_descriptor(value,self.context,int(time.time()))
        c.require(content['pointer']==build_pointer(value) and content['pointer']['pointer_id']==selected.record_id,
            'wallet_descriptor_pointer')
        evidence=dict(descriptor=content['descriptor'],pointer=content['pointer'],
                      query_id=query.query_id,proposal_sha256=c.sha(proposal_receipt))
        review=root.scoped_review('wallet:selection:'+c.sha(evidence),evidence,
            dict(authenticated_owner_descriptor=True,eligible_by_purpose=True,reference_only=True),
            root=w.payment.CUSTOMER,task=query.query_id,consent_ref='permission:wallet_lookup:'+mandate['mandate_id'])
        c.require(review[2].decision=='ACCEPT','wallet_selection_root_refused')
        selection=dict(evidence,decision_id=review[2].decision_id)
        identity.save(self.evidence_folder/'wallet_selection.json', dict(selection=selection,root=root.root_plain(review)))
        return selection

    def current(self, selection):
        c.shape(selection,LOOKUP_RESULT)
        value=c.verify(selection['descriptor'],self.context.identity['public_keys'],'WALLET_DESCRIPTOR',w.MANIFEST)
        check_descriptor(value,self.context,int(time.time()))
        c.require(selection['pointer']==build_pointer(value)
            and read_control(self.evidence_folder,'wallet_selection.json')['selection']==selection,'wallet_selection_changed')
        pointer=selection['pointer']['pointer_id']
        content=self.content(pointer)
        c.require(content=={n:selection[n] for n in ('descriptor','pointer')}
            and not (self.folder/'wallet_revoked.json').exists(), 'wallet_selection_not_current')
        return value


@contextmanager
def held_private(path):
    # The given path is fixed by the owned provisioning realm. Inspect the
    # opened handle before reading, and keep that handle through consumption.
    path=Path(path)
    c.require(path.is_absolute() and path.resolve(strict=True)==path,'wallet_private_path')
    directory=path.parent.lstat()
    c.require(stat.S_ISDIR(directory.st_mode) and directory.st_uid==os.getuid()
        and not directory.st_mode&0o077,'wallet_private_directory')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        info=os.fstat(fd)
        c.require(stat.S_ISREG(info.st_mode) and info.st_uid==os.getuid() and info.st_nlink==1
            and not info.st_mode&0o077 and 0<info.st_size<=2048,'wallet_private_owned_file')
        raw=os.read(fd,2049)
        after=os.fstat(fd)
        c.require(len(raw)==info.st_size and (info.st_mtime_ns,info.st_ctime_ns,info.st_size)==
            (after.st_mtime_ns,after.st_ctime_ns,after.st_size)
            and (info.st_dev,info.st_ino)==(path.stat().st_dev,path.stat().st_ino),
            'wallet_private_acquisition_changed')
        yield c.decode(raw,limit=2048)
    finally:
        os.close(fd)


@contextmanager
def instrument(folder, reference, challenge):
    private=folder/'private/wallet'
    # The map is sensitive custody metadata. Both it and the selected cell
    # remain outside evidence and are first opened inside the executor.
    with held_private(private/'mapping.json') as binding:
        c.shape(binding,('version','reference','cell'))
        c.require(binding['version']==w.MODE and binding['reference']==reference
             and type(binding['cell']) is str and re.fullmatch(r'cell-[0-9a-f]{32}\.json',binding['cell']),
             'wallet_private_mapping')
        with held_private(private/binding['cell']) as value:
            c.shape(value,PRIVATE_FIELDS)
            yield dict(value,challenge=challenge)
