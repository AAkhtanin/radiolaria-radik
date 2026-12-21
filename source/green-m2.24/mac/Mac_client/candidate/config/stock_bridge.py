"""Owned anonymous pipes connect the shared kitchen process to its installation's stock ledger."""
import json
import os
import re
import stat
import threading
from . import pilot_genesis as g

LIMIT=65536

def message(stream):
    raw=stream.readline(LIMIT+1)
    if not raw:return None
    g.require(len(raw)<=LIMIT and raw.endswith(b'\n'),'stock_bridge_message_bound')
    return json.loads(raw)

class Bridge:
    def __init__(self,stock,binding):
        a,b=os.pipe();c,d=os.pipe()
        self.request=os.fdopen(a,'rb');self.reply=os.fdopen(d,'wb')
        self.child=(c,b)
        self.stock,self.binding=stock,binding
        self.worker=None

    def close_child(self):
        for fd in self.child:os.close(fd)
        self.child=()

    def start(self):
        self.close_child()
        self.worker=threading.Thread(target=self.serve,daemon=True,name='owned-kitchen-stock')
        self.worker.start()

    def serve(self):
        with self.request,self.reply:
            while True:
                try:
                    request=message(self.request)
                    if request is None:return
                    g.require(isinstance(request,dict) and set(request)=={'operation','order','source_sha256'}
                              and request['operation'] in ('READ','RESERVE'),'stock_bridge_shape')
                    if request['operation']=='READ':
                        row=self.stock.lookup_order(request['order']['order_id'])
                        g.require(row['input']==dict(version='green.kitchen_stock.confirmed_order.v01',
                                  order=request['order'],source_sha256=request['source_sha256']),'stock_original_order_changed')
                    else:row=self.stock.reserve_shared(request['order'],request['source_sha256'],self.binding)
                    response=dict(result={k:row[k] for k in ('body','receipt','receipt_sha256')})
                except (ValueError,KeyError,TypeError,OSError,RuntimeError) as error:
                    detail=str(error)
                    response=dict(refused=detail if re.fullmatch('[a-z0-9_]{1,120}',detail) else 'stock_owner_unavailable')
                try:self.reply.write(g.canonical(response)+b'\n');self.reply.flush()
                except (OSError,ValueError):return

    def finish(self):
        self.close_child()
        if self.worker:
            self.worker.join(20)
            g.require(not self.worker.is_alive(),'stock_owner_bridge_still_running')
        else:
            self.request.close();self.reply.close()

def child_exchange(fds):
    g.require(type(fds) is list and len(fds)==2 and fds[0]!=fds[1] and
              all(type(fd) is int and fd>2 and stat.S_ISFIFO(os.fstat(fd).st_mode) for fd in fds),'stock_owner_pipe_identity')
    replies=os.fdopen(fds[0],'rb');requests=os.fdopen(fds[1],'wb')
    def exchange(value):
        requests.write(g.canonical(value)+b'\n');requests.flush()
        reply=message(replies)
        g.require(type(reply) is dict and len(reply)==1,'stock_owner_result_missing')
        if 'refused' in reply:raise ValueError(reply['refused'])
        return reply['result']
    return exchange
