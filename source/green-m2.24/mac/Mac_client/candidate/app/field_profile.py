"""Versioned directory route. Only Discovery reads this from the admitted build."""
import ipaddress
import sys
import time

from . import public_documents as p, anchored

VERSION='green.directory.field.v02'
SLOTS=range(38564,38596)


def validate(info, *, live=True):
    if info.get('profile')==anchored.VERSION:
        return anchored.validate(info,live=live)
    p.shape(info,'profile title card mode ingress issued expires state')
    p.require(info['profile']==VERSION and info['title']=='Green Training Directory',
              'public_directory_identity')
    p.endpoint(info['card'])
    p.require(info['card']['port']==38561 and info['mode'] in ('REHEARSAL','FIELD')
              and type(info['ingress']) is str,'public_training_route')
    ip=ipaddress.IPv4Address(info['ingress'])
    p.require(str(ip)==info['ingress'] and
              (ip.is_loopback and str(ip)=='127.0.0.1' if info['mode']=='REHEARSAL'
               else ip.is_global and not ip.is_multicast and not ip.is_reserved),
              'public_training_route')
    p.require(type(info['issued']) is type(info['expires']) is int
              and 0<info['expires']-info['issued']<=7200
              and info['state'] in ('ACTIVE','REVOKED'),'public_directory_scope')
    if live:
        p.require(info['state']=='ACTIVE' and info['issued']<=time.time()<info['expires'],
                  'public_directory_scope')
    return info


def destination(info,card,operation):
    p.endpoint(card)
    if info.get('profile')==anchored.VERSION:
        return anchored.destination(info,card,operation)
    validate(info)
    if operation=='DOMAIN_QUOTE':
        p.require(sys.platform=='darwin' and card['port'] in SLOTS
                  and card['signer']!=info['card']['signer'],'public_training_route')
    else:
        p.require(card==info['card'] and (operation=='DOMAIN_SEARCH' or
                  sys.platform=='linux' and operation in ('PUBLISH','WITHDRAW')),
                  'public_directory_identity')
    p.require(sys.platform in ('linux','darwin'),'public_training_route')
    return '172.29.240.2' if sys.platform=='linux' else info['ingress']


def origin(source,endpoint=None):
    """A saved source is evidence only, even after retirement or a build change."""
    if 'profile' not in source:
        return False
    info=validate(source['profile'],live=False)
    p.require(source['card']==info['card'] and source['address']=='profile:'+p.digest(info)
              and info['state']=='ACTIVE' and info['issued']<=source['at_ns']/1e9
              <source['until']<=info['expires'],'public_directory_identity')
    if info['profile']==anchored.VERSION:
        anchored.origin(source,info,endpoint)
    if endpoint is not None:
        p.require(endpoint['port'] in SLOTS and endpoint['signer']!=info['card']['signer'],
                  'public_training_route')
    return True
