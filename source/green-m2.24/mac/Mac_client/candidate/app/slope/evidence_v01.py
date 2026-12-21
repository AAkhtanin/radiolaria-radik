"""Explicit evidence projection; no serialization of runtime Host authority."""
from dataclasses import fields, is_dataclass
from . import contracts_v01 as c


def plain(value):
    if value is None or type(value) in (str,int,float,bool):return value
    if type(value) in (list,tuple):return [plain(v) for v in value]
    if type(value) is dict:return {k:plain(v) for k,v in value.items()}
    c.require(is_dataclass(value) and 'SourceContext' not in type(value).__name__
        and 'Capture' not in type(value).__name__ and 'ExecutionBundle' not in type(value).__name__, 'runtime_authority_not_serializable')
    return {f.name:plain(getattr(value,f.name)) for f in fields(value)}
