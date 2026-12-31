import json
from .pb47_exchange import KINDS
LIMIT=131072
MIME='application/octet-stream'
BASE='/pb47/v1/'
class Link:
    """request(method,path,headers,body) uses the client's admitted transport only.
    Expected result: status integer, normalized media type, exact response bytes.
    No redirects, implicit retries, ambient account or choice of remote URL here.
    """
    def __init__(self,request):
        if not callable(request):raise TypeError('client binding required')
        self.request=request
    def put(self,kind,doc):
        from .pb47_exchange import checksum
        if kind not in KINDS or type(doc) is not bytes or not 0<len(doc)<=LIMIT:raise ValueError('encoding')
        code,media,data=self.request('PUT',BASE+kind,{'Content-Type':MIME,'Content-Length':str(len(doc))},doc)
        if code not in (200,201) or media!='application/json' or type(data) is not bytes or not 0<len(data)<=512:
            raise ValueError('no storage confirmation')
        expected={'status':'STORED' if code==201 else 'ALREADY_STORED','sha256':checksum(doc)}
        if json.loads(data)!=expected:raise ValueError('wrong storage confirmation')
        return expected
    def get(self,kind):
        if kind not in KINDS:raise ValueError('kind')
        code,media,data=self.request('GET',BASE+kind,{},b'')
        if code==204 and data==b'':return None
        if code!=200 or media!=MIME or type(data) is not bytes or not 0<len(data)<=LIMIT:
            raise ValueError('no delivery confirmation')
        # Verification at the receiving Root is mandatory before using the bytes.
        return data
