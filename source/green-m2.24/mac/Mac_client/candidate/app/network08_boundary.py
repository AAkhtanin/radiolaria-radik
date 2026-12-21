"""Existing owner fence with one explicitly enrolled bank-recovery destination."""
from .portable_boundary import Network as BaseNetwork,fence
from . import network08_identity as identity

class Network(BaseNetwork):
    def __init__(self,role,bind,*,menu_scene=False,kitchen_progress=False):
        super().__init__(role,bind,menu_scene=menu_scene,kitchen_progress=kitchen_progress);self.bank_enrollment=None;self.bank_address=None;self.kitchen_enrollment=None;self.kitchen_address=None
    def install_guest_routes(self,routes):
        from types import MappingProxyType
        if self.role!='customer' or hasattr(self,'_routes') or self.connects:
            raise ValueError('guest_route_installation_scope')
        self._routes=MappingProxyType(dict(routes))
    def install_field_routes(self,routes):
        from types import MappingProxyType
        logical={'customer':{29443,29444,29445,29446},'pizzeria':{29443},'bank':set(),'kitchen':set()}
        if self.role not in logical or set(routes)!={('127.0.0.1',p) for p in logical[self.role]} or hasattr(self,'_routes') or self.connects:
            raise ValueError('field_route_installation_scope')
        if any(host!='127.0.0.1' or type(port) is not int or not 1024<=port<=65535 or 29443<=port<=29446 for host,port in routes.values()):
            raise ValueError('field_route_destination')
        self._routes=MappingProxyType(dict(routes))
    def destination(self,address):
        return self._routes[address] if hasattr(self,'_routes') else address
    def admit_bank(self,enrollment):
        from .network08_bank_channel import Enrollment
        if self.role!='customer' or type(enrollment) is not Enrollment:raise PermissionError('network08_bank_enrollment_origin')
        enrollment.check()
        import json
        value=json.loads(enrollment.config_bytes);address=self.destination(identity.endpoint(value['peers']['bank']['endpoint']))
        if self.bank_address is not None:self.connects.discard(self.bank_address)
        self.bank_address=address;self.bank_enrollment=enrollment;self.connects.add(address)
    def admit_kitchen(self,enrollment):
        from .network08_kitchen_channel import Enrollment
        if self.role!='customer' or type(enrollment) is not Enrollment:raise PermissionError('network08_kitchen_enrollment_origin')
        enrollment.check()
        import json
        value=json.loads(enrollment.config_bytes);address=self.destination(identity.endpoint(value['peers']['kitchen']['endpoint']))
        if self.kitchen_address is not None:self.connects.discard(self.kitchen_address)
        self.kitchen_address=address;self.kitchen_enrollment=enrollment;self.connects.add(address)
    def audit(self,event,args):
        if event=='socket.connect' and self.bank_address is not None and args[1]==self.bank_address:self.bank_enrollment.check()
        if event=='socket.connect' and self.kitchen_address is not None and args[1]==self.kitchen_address:self.kitchen_enrollment.check()
        return super().audit(event,args)
