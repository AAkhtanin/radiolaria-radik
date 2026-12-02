"""Existing owner fence with one explicitly enrolled bank-recovery destination."""
from .portable_boundary import Network as BaseNetwork,fence
from . import network_game_identity as identity

class Network(BaseNetwork):
    def __init__(self,role,bind):
        super().__init__(role,bind);self.bank_enrollment=None;self.bank_address=None
    def admit_bank(self,enrollment):
        from .network_bank_channel import Enrollment
        if self.role!='customer' or type(enrollment) is not Enrollment:raise PermissionError('network07_bank_enrollment_origin')
        enrollment.check()
        import json
        value=json.loads(enrollment.config_bytes);address=identity.endpoint(value['peers']['bank']['endpoint'])
        if self.bank_address is not None:self.connects.discard(self.bank_address)
        self.bank_address=address;self.bank_enrollment=enrollment;self.connects.add(address)
    def audit(self,event,args):
        if event=='socket.connect' and self.bank_address is not None and args[1]==self.bank_address:self.bank_enrollment.check()
        return super().audit(event,args)
