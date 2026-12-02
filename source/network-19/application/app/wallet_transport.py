"""Private protocol codec. Password-like fixture fields never enter a frame recorder."""
import re

from . import wallet_contract as w

c = w.c
FIELDS = ('version','nonce','cardholder','PAN','expiry','challenge')


def validate_private(value):
    c.shape(value,FIELDS)
    c.require(value['version']==w.MODE and type(value['cardholder']) is str
        and re.fullmatch(r'TRAINING_[A-Z0-9]{8,80}',value['cardholder']) is not None
        and type(value['PAN']) is str and value['PAN']=='4242424242424242'
        and value['expiry']=='12/34' and type(value['challenge']) is str
        and re.fullmatch('[0-9]{3}',value['challenge']) is not None, 'wallet_private_input_shape')
    c.hash_value(value['nonce'])
    return value


class PrivateInput:
    """Frame bodies are transient; only the enclosing TLS counters can be retained."""
    def __init__(self,frame,request):
        c.require(frame.capture_plaintext is False,'wallet_recorder_active')
        self._frame=frame
        self._request=request
        self._used=False

    def send(self, fields):
        c.require(not self._used and self._frame.peer=='bank','wallet_private_send_state')
        self._used=True
        value = validate_private(dict(version=w.MODE,nonce=self._request['nonce'],**fields))
        self._frame.send(w.WIRE,'PRIVATE_INPUT',value,limit=2048)

    def receive(self):
        c.require(not self._used and self._frame.peer=='customer','wallet_private_receive_state')
        self._used=True
        value = validate_private(self._frame.receive(w.WIRE,('PRIVATE_INPUT',),limit=2048)['value'])
        c.require(value['nonce']==self._request['nonce'],'wallet_private_input_nonce')
        return value
