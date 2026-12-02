"""Owner review of a Green proposal and read-only independent menu retrieval."""
import time

from . import network08_identity as identity, network08_menu as menu, network08_transport as transport
from . import network14_contract as proposal
from . import network10_scene


def material(folder):
    value = proposal.decode(identity.read(folder/'proposal_setup.json'))
    proposal.shape(value,'version mode bridge_public runtime_build','network14_proposal_setup_shape')
    proposal.require(value['version']=='green.network14.proposal_setup.v01' and value['mode'] in ('CONTROLLED','LIVE')
        and proposal.hash_value(value['bridge_public']) and proposal.hash_value(value['runtime_build']),
        'network14_proposal_setup')
    return value


class ProposalOwner(network10_scene.OwnerScene):
    routes = ('prepare_proposal','preview_proposal','reject_proposal','confirm_proposal')

    def __init__(self, producer, policy, own):
        super().__init__(producer, policy)
        self.folder = producer.folder
        self.own = own
        self.setup = material(self.folder)
        self.setup_bytes = proposal.encode(self.setup)
        self.case = None
        self.preview = None
        self.outcome = None
        for name in ('proposal_cases','proposal_previews','proposal_decisions'):
            (self.folder/name).mkdir()

    def snapshot(self):
        return dict(super().snapshot(), proposal_scene=True, proposal_mode=self.setup['mode'],
            merchant_case=self.case, proposal_preview=self.preview, proposal_outcome=self.outcome,
            owner_instruction=proposal.DEFAULT_INSTRUCTION)

    def case_for(self, instruction):
        scope = menu.current_owner_scope()
        proposal.require(identity.read(self.folder/'proposal_setup.json')==self.setup_bytes,'network14_proposal_setup_changed')
        proposal.require(type(instruction) is str and 0<len(instruction.encode())<=1200
            and not any(ord(ch)<32 and ch not in '\n\t' for ch in instruction),'network14_owner_instruction')
        current = self.producer.sources[max(self.producer.sources)]
        pointer = current['descriptor']['value']
        proposal.require(current['entry']['state']=='ACTIVE' and self.producer.current_source(current)
            and int(time.time()) < pointer['time_envelope']['valid_to'],'network14_current_offer')
        now = int(time.time())
        signed = menu.c.check_pointer(current['descriptor'],scope['policy']['recipient'],now,profile=menu.profile())
        publication = self.folder/('revision_'+str(signed['source_revision']))
        proposal.require(signed==pointer and menu.c.sha(current['body'])==signed['body_sha256']
            and identity.read(publication/'body.json')==menu.c.canonical(current['body'])
            and identity.read(publication/'pointer.json')==menu.c.canonical(current['descriptor'])
            and menu._read(self.folder/'status_state.json')[str(signed['source_revision'])]==current['entry'],
            'network14_signed_predecessor_changed')
        raw = identity.read(self.folder/'stock.json')
        stock = proposal.stock(raw)
        rows = network10_scene.items(current['body']['offer'])
        sold = [row['item'] for row in rows if row['available'] and row['item'] in stock
                and stock[row['item']]['category']=='pizza' and not stock[row['item']]['available']]
        proposal.require(len(sold)==1,'network14_clarify_unique_sold_out_menu_item')
        return dict(version=proposal.VERSION, merchant=self.own['root'], game=self.own['run_id'], instruction=instruction,
            currency=proposal.CURRENCY, predecessor_revision=pointer['source_revision'], predecessor=pointer['pointer_id'],
            body_sha256=pointer['body_sha256'], stock_sha256=proposal.sha(raw), sold_out_item=sold[0], menu_items=rows,
            inventory=list(stock.values()))

    def get_case(self, key):
        proposal.require(type(key) is str and key.startswith('menu-case:') and proposal.hash_value(key[10:]),'network14_case_id')
        filename = self.folder/'proposal_cases'/(key[10:]+'.json')
        case = proposal.decode(identity.read(filename))
        proposal.require(proposal.case_id(case)==key,'network14_case_bytes_changed')
        return case

    @staticmethod
    def hold(path, value):
        encoded = proposal.encode(value)
        if not path.exists():
            identity.save(path,encoded,raw=True)
        proposal.require(identity.read(path)==encoded,'network14_held_material_changed')

    def decision_path(self, preview, suffix):
        return self.folder/'proposal_decisions'/(preview['proposal_id'].split(':',1)[1]+'_'+suffix+'.json')

    def get_preview(self, body):
        proposal.shape(body,'proposal_id preview_sha256','network14_confirmation_shape')
        key = body['proposal_id']
        proposal.require(type(key) is str and key.startswith('menu-proposal:') and proposal.hash_value(key[14:])
            and proposal.hash_value(body['preview_sha256']),'network14_confirmation_identity')
        held = identity.read(self.folder/'proposal_previews'/(key[14:]+'.json'))
        preview = proposal.decode(held)
        proposal.require(preview['proposal_id']==key=='menu-proposal:'+proposal.digest(preview['packet'])
            and proposal.sha(held)==body['preview_sha256'],'network14_preview_changed')
        return preview

    def command(self, name, body):
        if name == 'prepare_proposal':
            proposal.shape(body,'instruction','network14_prepare_shape')
            case = self.case_for(body['instruction'])
            key = proposal.case_id(case)
            raw = proposal.document(case)
            folder = self.folder/'proposal_cases'
            self.hold(folder/(key[10:]+'.json'),case)
            path = folder/(key[10:]+'.txt')
            if not path.exists():
                identity.save(path,raw,raw=True)
            proposal.require(identity.read(path)==raw,'network14_case_document_changed')
            self.case = dict(case_id=key,source_sha256=proposal.sha(raw),document=raw.decode(),criterion=proposal.CRITERION)
            self.preview = None
            return
        if name == 'preview_proposal':
            packet = proposal.verified_packet(body,self.setup['bridge_public'], self.setup['mode'])
            case = self.get_case(packet['case_id'])
            proposal.require(packet['runtime_build']==self.setup['runtime_build']
                and packet['input_sha256']==proposal.sha(proposal.document(case)), 'network14_proposal_case_binding')
            self.check_current_case(case)
            edits = proposal.proposed(packet['statement'],case)
            if 'clarify' in edits:
                self.preview = None
                self.outcome = dict(status='CLARIFICATION_REQUIRED',question=edits['clarify'])
                menu._save(self.folder/'proposal_decisions'/('clarify_'+proposal.digest(body)+'.json'),
                    dict(outcome=self.outcome, packet=body))
                return
            key = 'menu-proposal:'+proposal.digest(body)
            held = dict(proposal_id=key,case_id=packet['case_id'],predecessor=case['predecessor'],
                predecessor_revision=case['predecessor_revision'], packet=body, **edits)
            for decision in ('rejected','intent'):
                proposal.require(not self.decision_path(held,decision).exists(),'network14_proposal_already_decided')
            self.hold(self.folder/'proposal_previews'/(key[14:]+'.json'),held)
            self.preview = dict(held,preview_sha256=proposal.digest(held))
            self.outcome = None
            return
        proposal.require(name in ('confirm_proposal','reject_proposal'),'network14_explicit_route_only')
        held = self.get_preview(body)
        accepted = self.decision_path(held,'published')
        rejected = self.decision_path(held,'rejected')
        intent = self.decision_path(held,'intent')
        if accepted.is_file():
            proposal.require(name=='confirm_proposal','network14_proposal_already_published')
            self.outcome = dict(proposal.decode(identity.read(accepted)),repeat=True)
            return
        proposal.require(not intent.exists() and not rejected.exists(),'network14_proposal_already_decided')
        if name == 'reject_proposal':
            identity.save(rejected,dict(status='REJECTED',confirmation=body))
            self.preview = None
            self.outcome = dict(status='REJECTED',proposal_id=held['proposal_id'])
            return
        proposal.require(self.preview is not None and self.preview['proposal_id']==held['proposal_id']
            and self.preview['preview_sha256']==body['preview_sha256'],'network14_displayed_preview_required')
        packet = proposal.verified_packet(held['packet'],self.setup['bridge_public'], self.setup['mode'])
        case = self.get_case(held['case_id'])
        scope = self.check_current_case(case)
        expected = proposal.proposed(packet['statement'],case)
        proposal.require(expected=={key:held[key] for key in ('items','changes')},'network14_preview_material_changed')
        identity.save(intent,dict(status='CONFIRMED',confirmation=body, game=self.own['run_id'],merchant=self.own['root'],
            case_id=packet['case_id'], predecessor=case['predecessor'], owner_grant_sha256=proposal.digest(scope), confirmed_at=int(time.time())))
        try:
            super().command('publish', dict(previous_revision=case['predecessor_revision'],items=held['items']),
                confirmation_guard=lambda: self.check_current_case(case))
        except Exception as error:
            info = dict(status='PUBLICATION_OUTCOME_UNCERTAIN', error_class=type(error).__name__,
                observed_revision=max(self.producer.sources), intent_sha256=proposal.sha(identity.read(intent)))
            identity.save(self.decision_path(held,'uncertain'),info)
            raise
        current = self.producer.sources[case['predecessor_revision']+1]
        result = dict(status='PUBLISHED',proposal_id=held['proposal_id'],intent_sha256=proposal.sha(identity.read(intent)),
            revision=current['body']['source_revision'],pointer=current['descriptor']['value']['pointer_id'],
            body_sha256=current['descriptor']['value']['body_sha256'],task_id=packet['task_id'],result_id=packet['result_id'])
        identity.save(accepted,result)
        self.outcome = result
        self.preview = None

    def check_current_case(self, case):
        head = self.producer.sources[max(self.producer.sources)]['descriptor']['value']
        proposal.require(head['pointer_id']==case['predecessor'] and head['source_revision']==case['predecessor_revision'],
            'network14_stale_or_foreign_predecessor')
        current = self.case_for(case['instruction'])
        proposal.require((current['game'],current['merchant'],current['predecessor'],current['body_sha256'])==
            (case['game'],case['merchant'],case['predecessor'],case['body_sha256']), 'network14_stale_or_foreign_predecessor')
        proposal.require(current == case,'network14_proposal_inventory_or_source_changed')
        return menu.current_owner_scope()


class CatalogueCustomer(menu.Recipient):
    role = 'customer'
    routes = ('discover','quit')
    catalogue_only = True

    def __init__(self, folder, cap, keys, context):
        menu._save(folder/'scenario.json',dict(quantity=1))
        super().__init__(folder,cap,keys,
            dict(own_policy=menu.policies(context.config['peers']['pizzeria']['public_keys'],transport_binding=context.sha)['recipient']),
            transport.GateClient(context),1,None,scene='menu_proposal')
        self.discovery = transport.DiscoveryClient(context,cap,keys,'customer')
        self.record = self.offer = self.prompt = None
        self.quit = False

    def snapshot(self):
        offer = self.offer
        return dict(role=self.role,catalogue_only=True,revision=None if offer is None else offer['revision'],
            items=[] if offer is None else network10_scene.items(offer),currency='GAME_EUR',
            checkout_status='VERIFIED_SIGNED_MENU' if offer else 'AWAITING_DISCOVERY')

    def command(self, name, body):
        proposal.require(not body,'network14_catalogue_command_has_no_arguments')
        if name=='quit':
            self.quit = True
        else:
            proposal.require(name=='discover','network14_catalogue_read_only')
            network10_scene.CustomerScene.discover_current(self)
