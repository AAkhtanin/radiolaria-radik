"""Bank-owned synthetic input only. Challenges are held transiently, never hashed."""
import hmac
import json
from pathlib import Path
import secrets
from datetime import datetime,timezone
from . import checkout_protocol as p,checkout_menu as m
c=p.c


class Instrument:
    def __init__(self,folder,fixture,*,require_existing=False):
        c.shape(fixture,('version','setup','challenge'))
        c.require(fixture['version']=='green.checkout_private_fixture.v01','checkout_private_fixture_domain')
        setup=fixture['setup'];c.shape(setup,('cardholder','PAN','expiry','initial_balance_minor'))
        c.require(type(setup['cardholder']) is str and setup['cardholder'].startswith('TRAINING_')
            and 10<=len(setup['cardholder'])<=100 and setup['PAN']=='4242424242424242'
            and setup['expiry']=='12/34' and type(setup['initial_balance_minor']) is int
            and 0<=setup['initial_balance_minor']<=6000,'checkout_synthetic_fixture_only')
        c.require(type(fixture['challenge']) is str and len(fixture['challenge'])==3 and fixture['challenge'].isdigit(),
            'checkout_transient_challenge_shape')
        self.folder=Path(folder);self.setup=dict(setup);self.challenge=fixture['challenge'];self.last=None
        path=self.folder/'private_setup.json'
        if require_existing:c.require(json.loads(path.read_bytes())==setup,'checkout_private_setup_changed')
        else:m._save(path,setup)
    def consume(self,line):
        c.require(type(line) is str and len(line)<=4096,'checkout_private_input_bound')
        value=json.loads(line);c.shape(value,('version','cardholder','PAN','expiry','challenge'))
        now=datetime.now(timezone.utc);month,year=map(int,self.setup['expiry'].split('/'))
        accepted=value['version']=='green.checkout_private_input.v01' and (2000+year,month)>=(now.year,now.month)
        accepted=accepted and all(type(value[n]) is str and hmac.compare_digest(value[n],self.setup[n]) for n in ('cardholder','PAN','expiry'))
        accepted=accepted and type(value['challenge']) is str and hmac.compare_digest(value['challenge'],self.challenge)
        decision=dict(version='green.checkout_private_input_decision.v01',decision_ref='bankinput:'+secrets.token_hex(32),
            accepted=bool(accepted),instrument_present=True,challenge_checked=True,simulated_only=True)
        # Never persist the input, challenge, its hash or any identifier derived from it.
        m._save(self.folder/'input_decisions'/(decision['decision_ref'].split(':')[1]+'.json'),decision)
        self.last=decision;return decision
    def current(self,decision):
        return decision is self.last and decision['accepted'] is True and json.loads(
            (self.folder/'input_decisions'/(decision['decision_ref'].split(':')[1]+'.json')).read_bytes())==decision
