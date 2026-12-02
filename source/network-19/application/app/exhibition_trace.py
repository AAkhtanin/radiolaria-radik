"""Native scoped Station evidence, exact parent inputs and ABI replay. No transport or permission."""
from dataclasses import dataclass
from types import SimpleNamespace
from hedgehog.kernel import fractal_conditional_v01 as contract
from .contracts import digest,require
from .exhibition_domain import basis,CHECKS

PROFILE='radik.station.measurements.v03'


@dataclass(frozen=True)
class Reading:
    channel:str
    unit:str
    milli:int
    quality:str
    origin:str
    acquired_at:int|None
    sequence:int


class NativeTrace:
    def __init__(self,task,root,window,sha,o,a,stamp,previous,policy):
        self.window=window
        self.run_id=digest([PROFILE,task,root,sha,digest(o),digest(a)])
        self.book=contract._Recorder(SimpleNamespace(task_id=task,root_id=root),self.run_id,stamp,profile=PROFILE)
        from .station_shift_grant import native_limits
        require(policy==native_limits() and type(previous) is int and previous>=0,'station_native_policy')
        self.policy=SimpleNamespace(**policy)
        self.meter=contract._Budget(self.policy,previous)
        self.scopes={}
        self.returns={}
        self.edges={}

    def scope(self,cell,parent,name,observed):
        keys=(*CHECKS,'p1_reference') if parent is None else (
            ('vibration','p1_reference') if name=='vibration' else (name,))
        if self.window['schema'] == 'radik.station.observed_window.v02' and (parent is None or name == 'balance'):
            keys += ('outlet_measurement',)
        rows={}
        for k in keys:
            for reading in basis(self.window,k):
                rows[digest(reading)]=Reading(**reading)
        superior=self.scopes.get(parent)
        siblings=self.edges[parent] if parent else ()
        scope=contract.scope_for(self.run_id,superior,len(siblings),name,tuple(rows.values()),
                                 7 if parent is None else 2 if len(keys)>1 else 1,
                                 observed,profile=PROFILE)
        require(superior is None or set(scope.source_hashes)<=set(superior.source_hashes),'station_native_child_scope')
        require(superior is None or scope.slot<self.policy.width,'station_native_width')
        self.meter.check(scope)
        self.scopes[cell]=scope
        self.edges[cell]=[]
        return contract.scope_wire(scope)

    def record(self,event,node,nodes):
        kind=event['kind'];cell=event['cell'];scope=self.scopes[cell]
        facts={k:v for k,v in event.items() if k not in ('sequence','utc')}
        if kind=='CELL_START':
            self.meter.start(scope)
        if kind=='CELL_RETURN':
            self.meter.release(scope)
            body=dict(scope=contract.scope_wire(scope),value=digest(node['value']),
                      work_ids=[node['result']['result_id']],children=self.edges[cell])
            body['return_id']=contract.identity('dcond-return',body,profile=PROFILE)
            self.returns[cell]=body
            self.book.terminal(scope,body)
        elif kind=='PARENT_CONSUMED':
            child=event['child'];slot=self.scopes[child];body=self.returns[child]
            edge,=contract.validate_parent_returns(scope,(slot,),(body,),terminal_ledger=self.book.terminals,profile=PROFILE)
            require(event['return_id']==nodes[child]['return_id'] and edge['value']==digest(nodes[child]['value']),
                    'station_native_consumption_join')
            self.edges[cell].append(dict(edge,consumption_event=self.book.consume(scope,slot,edge)))
        else:
            self.book.add(kind,scope,facts)

    def manifest(self):
        require(not self.meter.active,'station_native_unsettled')
        return dict(run=self.run_id,budget=self.meter.row(),manifest=self.book.checked_manifest(),events=self.book.events,
                    returns=self.returns)


def replay(tree,window,sha,o,a):
    trace=NativeTrace(tree['task'],tree['root'],window,sha,o,a,tree['trace_started_at'],tree['prior_charges'],tree['policy'])
    for event in tree['events']:
        cell=event['cell'];node=tree['nodes'][cell]
        if event['kind']=='SCOPED_ORCHESTRATION':
            require(node['scope']==trace.scope(cell,node['parent'],node['operation'],event['predecessor']),
                    'station_native_scope_replay')
        trace.record(event,node,tree['nodes'])
    require(trace.manifest()==tree['native_trace'],'station_native_manifest_replay')
