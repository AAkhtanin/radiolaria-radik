"""An application document channel over a signed native listing on the same directory."""
import json
from . import public_documents as p, shared_client as wire, lot_reader


class Lane:
    def __init__(self, client, buyer, seller, ad, conversation, authorize):
        p.endpoint(buyer)
        lot_reader.verified_route(seller,ad,live=False)
        self.client, self.listing = client,p.digest(ad)
        self.quantity = ad['value']['descriptor']['default']
        self.local = client.card['signer']
        parties = (buyer['signer'],seller['signer'])
        p.require(parties[0]!=parties[1] and self.local in parties, 'shared_parties')
        self.remote = parties[1-parties.index(self.local)]
        self.cards = {buyer['signer']:buyer,seller['signer']:seller}
        self.seller = parties[1]
        self.thread = p.digest(dict(listing=self.listing,context=conversation,parties=list(parties)))[:32]
        self.authorize = authorize

    def envelope(self,actor,kind,packet,*,request=None):
        """Stable delivery IDs. Reissuing different bytes under one ID is refused."""
        p.require(actor==self.local and kind in ('REQUEST','MESSAGE','CONFIRMED'), 'shared_origin')
        body=dict(kind=kind,text='Signed application document',document=packet)
        if kind!='MESSAGE':
            body.update(quantity=self.quantity)
        if kind=='CONFIRMED':
            p.require(actor==self.seller,'shared_provider')
            body.update(request=p.digest(request))
        mid=p.digest(dict(channel=self.thread,purpose=packet['purpose'],sender=actor))[:32]
        v=dict(sender=self.client.card,recipient=self.remote,listing=self.listing,case=self.thread,
               id=mid,body=body)
        return p.sign(self.client.store,wire.DOCUMENT,v)

    def send(self,purpose,packet,kind='MESSAGE',*,request=None):
        self.authorize(purpose)
        p.verify(self.client.card,purpose,packet)
        signed=self.envelope(self.local,kind,packet,request=request)
        ack=self.client.call('SEND',dict(message=signed))
        p.require(ack['digest']==p.digest(signed),'shared_ack')
        return signed

    def read(self,purpose,kind='MESSAGE',*,request=None):
        self.authorize(purpose)
        cursor=0
        selected=None
        while True:
            page=self.client.call('INBOX',dict(after=cursor))
            for row in page['messages']:
                signed=row['message']
                v=wire.verify_message(signed)
                if v['listing']!=self.listing or v['case']!=self.thread:
                    continue
                body=v['body']
                doc=body.get('document')
                if type(doc) is not dict or doc.get('purpose')!=purpose:
                    continue
                p.require(v['recipient']==self.local and v['sender']['signer']==self.remote
                          and body['kind']==kind and selected is None, 'shared_peer')
                if kind!='MESSAGE':
                    p.require(body['quantity']==self.quantity,'shared_lot')
                if kind=='CONFIRMED':
                    p.require(self.remote==self.seller and body['request']==p.digest(request),
                              'shared_receipt')
                p.verify(self.cards[self.remote],purpose,doc)
                selected=(doc,signed)
            cursor=page['next']
            if not cursor:
                self.authorize(purpose)
                return selected
