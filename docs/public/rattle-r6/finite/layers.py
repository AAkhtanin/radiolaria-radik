"""Independent finite check for a supplied R6 refinement. Python 3.11+ stdlib.
Run python3 -ISB layers.py . from the finite directory.
Reads the pinned graph and recorded results only. No executable input imported.
"""
from pathlib import Path
import sys,json,hashlib,itertools
from collections import Counter,defaultdict,deque
if not __debug__ or len(sys.argv)!=2:raise SystemExit(__doc__)
root=Path(sys.argv[1])
def data(s):return json.loads((root/s).read_bytes())
cert=root/'r6/baseline/certificate.json'
assert hashlib.sha256(cert.read_bytes()).hexdigest()=='7947a6d302250b8f09d7151e0ed9cd65e3659dcbc930544080111ee7a346a000'
graphs=json.loads(cert.read_bytes())['profiles']
expected=data('model/results.json')
stored=data('model/vertices.json')
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'))
R,S,V='save_rollback_and_discard','save_commit','validate_reply'
D,F,O='read_original','retain_D','offer_D'
def closure(seeds,next_):
    done=set(seeds);q=deque(done)
    while q:
        for v in next_(q.popleft()):
            if v not in done:done.add(v);q.append(v)
    return done
def audit(name,graph):
    states=graph['states']
    edges=graph['edges']
    W=[x[0][0] for x in states]; flag=[x[1] for x in states]
    out=[{} for x in states]
    for i,e,j,k in edges:
        assert e not in out[i] and e not in (F,O)
        out[i][e]=(j,k)
        n,c,_,h=flag[i][:4]
        assert flag[j][0]==n+(e=='bank_commit')
        assert flag[j][1]==c+(e==S) and graph['outputs'][k][10]==(e==S)
        assert flag[j][3]==(e==V or h and e not in (R,S,'reopen'))
        if e==V:
            assert not h and W[i][10]=='reply' and W[i][3]<2
            assert states[j][0][4][-1]==(20,60)[W[i][3]]
        if e in (R,S):assert h and not c
    assert closure([0],lambda i:(j for j,k in out[i].values()))==set(range(len(states)))
    # Index every possible response by its untouched context. Match incoming
    # snapshot to a previously recorded reply with exactly that same context.
    def context(i):
        (w,q,reply,l,h,c,rid),f=states[i]
        return pack([w[:10]+w[11:],q,l,h,c,rid,f[:15],f[16:]])
    slots={};docs={}
    for i,((w,q,reply,l,h,c,rid),f) in enumerate(states):
        n,k,_,live=f[:4]
        assert 0<=k<=n<=1 and n==w[8]==c
        assert w[1]==276+134*k and (w[0]=='S')==bool(k)
        assert live==h[0]==(w[10]=='checked') and f[16]==h
        if live:assert h[-1]<q[1][1] and n==1 and k==0
        if w[10]=='reply':
            assert reply==f[15] and reply[0]==q==f[12]
            assert reply[1]==f[11][0][0] and reply[2:4]==[rid,410]
            assert q[1][0]<=reply[4]<q[1][1]
            assert reply[4]<=(20,60,100)[w[3]]
            docs[pack(reply)]=reply
            val=context(i),pack(reply)
            assert val not in slots
            slots[val]=i
    assert set(docs)=={pack(states[j][0][2]) for i,e,j,k in edges if e==D}
    # Decompose into whole layers. Entry reaches a sealed copy with all
    # allowance left. Spending one gives the seed set of the next layer.
    entry={(i,pack(states[i][0][2])) for i,w in enumerate(W) if w[10]=='reply'}
    def inner_seal(seeds):
        return closure(seeds,lambda p:((j,p[1]) for j,k in out[p[0]].values()))
    layer=inner_seal(entry)
    offer={}
    for i,t in layer:
        d=docs[t]; w=W[i]
        assert d[0]==states[i][0][1] and flag[i][0]==1
        if w[0]=='P' and w[3]<2 and w[10]!='reply' and not flag[i][3]:
            assert d[4]<=(20,60)[w[3]]<d[0][1][1]
            offer[i,t]=slots[(context(i),t)],t
    assert inner_seal(offer.values())==layer
    m=1+int(name=='duplicate')
    within=sum(len(out[i]) for i,t in layer)
    increment=within+len(offer)
    forms={'states_intercept':len(states)+len(layer),'states_slope':len(layer),
           'edges_intercept':len(edges)+len(entry)+within,'edges_slope':increment}
    # The fixed-point calculation above proves all positive budgets have b+1
    # identical layers. Verify old witnesses, b=1, and both supplied lifts.
    records={}
    for b in (0,1,2,None):
        title={0:'off',1:'one',2:'two',None:'unlimited'}[b]
        src=(0,None,0)
        labels=[src];idx={src:0};arcs=[];back=defaultdict(list)
        for (i,t,r) in labels:
            def link(e,target,output=None):
                if target not in idx:
                    idx[target]=len(labels);labels.append(target)
                source=idx[i,t,r]
                arcs.append((source,e,idx[target],output))
                back[idx[target]].append((source,e))
            for e,(target,j) in out[i].items():
                link(e,(target,t,r),j)
            if b!=0 and t is None and W[i][10]=='reply':
                link(F,(i,pack(states[i][0][2]),b))
            if (i,t) in offer and r!=0:
                link(O,(*offer[i,t],None if b is None else r-1))
        if b is not None and b>0:
            for v,n in [('states',len(labels)),('edges',len(arcs))]:
                assert n==forms[v+'_intercept']+b*forms[v+'_slope']
        supplied=expected['profiles'][name].get(title)
        if supplied:
            decoded=[(i,docs[t] if t is not None else None,r) for i,t,r in labels]
            assert hashlib.sha256(pack([decoded,arcs]).encode()).hexdigest()==supplied['sha256']
            assert (len(labels),len(arcs))==(supplied['states'],supplied['edges'])
        # Minimize new owner reads and delivery costs separately backwards.
        # Every path with no new read and at most one re-offer lies in near.
        wins={k for k,(i,t,r) in enumerate(labels) if W[i][0]=='S'}
        def reach(seeds,ban):
            return closure(seeds,lambda x:(y for y,e in back[x] if e not in ban))
        any_win=reach(wins,set());no_read=reach(wins,{D})
        for ban,answer in [(set(),any_win),({D},no_read)]:
            free=reach(wins,ban|{O})
            near=reach(free|{j for j,e,k,o in arcs if e==O and k in free},ban|{O})
            assert near==answer
        # Expiry criterion on all reachable lifted states, including those not
        # reached by a rollback. No post-expiry delivery is admitted.
        for j,(i,t,r) in enumerate(labels):
            if W[i][3]==2:
                assert (j in any_win)==bool(flag[i][1] or flag[i][3])
        targets=Counter(j for i,e,j,k in edges if e==R)
        assert sorted(targets)==[x['old'] for x in stored[name]]
        closable=spares=0
        for v in stored[name]:
            i=v['old'];assert v['predecessors']==targets[i]
            assert (idx[i,None,0] in any_win)==v['base'] and idx[i,None,0] not in no_read
            if b==0:continue
            extra=[j for j,(s,t,r) in enumerate(labels) if s==i and t and r!=0]
            assert extra and all((j in no_read)==(j in any_win)==v['retained_and_spare']==(W[i][3]<2) for j in extra)
            if b==2:assert len(extra)==v['lifted']
            spares+=len(extra);closable+=int(extra[0] in no_read)
            if b is None and W[i][3]<2:
                for j in extra:
                    u,t,r=labels[j];x,d=offer[u,t];a=out[x][V][0]
                    assert out[a][R][0]==u and d==t and W[out[a][S][0]][0]=='S'
        # Exact extrema by reachability of (vertex,checks,writes) states.
        peak=None
        if b is not None:
            simple=defaultdict(list)
            for j,e,k,o in arcs:simple[j].append((k,e))
            def advance(arg):
                j,c,u=arg
                assert 0<=u<=c<=m+b
                for k,e in simple[j]:yield k,c+int(e==V),u+int(e in (R,S))
            occ=closure([(0,0,0)],advance)
            peak=max(c for j,c,u in occ)
            assert peak==m+b==max(u for j,c,u in occ if j in wins)
            if supplied:assert peak==supplied['checks']['maximum']==supplied['writes']['maximum']
        records[title]=dict(states=len(labels),edges=len(arcs),max_successful_checks=peak,
          projected_rollback_states_with_spare_D_closable_without_reread=closable,extended_rollback_states_with_spare_D=spares)
    return dict(counts=records,positive_budget_affine=forms)
profiles={k:audit(k,v) for k,v in graphs.items()}
total={k:{j:sum(x['counts'][k][j] for x in profiles.values()) for j in ('states','edges','projected_rollback_states_with_spare_D_closable_without_reread')} for k in ['off','one','two','unlimited']}
coeff=dict(sum([Counter(x['positive_budget_affine']) for x in profiles.values()],Counter()))
# Independent two-call local serialisation rule with an atomic row comparison.
observed=data('model/calls.json')['overlap']
for order,bits in itertools.product(itertools.permutations([1,2]),itertools.product([False,True],repeat=2)):
    winner=next((j for j,v in enumerate(bits) if v),None)
    decisions=['superseded' if winner is not None and i>winner else 'committed' if v else 'rollback' for i,v in enumerate(bits)]
    assert dict(K=int(winner is not None),commit=list(bits),order=list(order),decisions=decisions,matches=1+int(not bits[0])) in observed
assert len(observed)==8
# Additional schedule, in a separate abstract model only. A live check
# acquired in time may complete late if its comparison still succeeds.
def overlap(other):
    K=0;live={1,2};U=100;V=(60,60);assert max(V)<U
    # Both stamps were created for the sole pending revision.
    live.remove(1) # rollback 1 at U
    if other=='cut':live.clear()
    if other=='winner':K=1
    before=K
    if 2 in live and K==0: K=1
    return dict(K_before=before,second_can_commit=(K>before),K_after=K)
boundary={k:overlap(k) for k in ('same_row','cut','winner')}
assert boundary['same_row']['second_can_commit'] and not any(boundary[k]['second_can_commit'] for k in ('cut','winner'))
print(json.dumps(dict(status='MATCH_PINNED_MODEL_AND_EIGHT_CALL_SCHEDULES',profiles=profiles,totals=total,
 positive_budget_affine=coeff,extra_abstract_overlap_at_expiry=boundary,
 conclusion='At every lifted state, whenever some path closes, one with at most one more offer_D closes. This remains true when additional read_original is forbidden. More offers permit longer histories with more attempts, not additional existential reachability from a given pending snapshot.',
 scope='Finite sequential certificate with one retained response, no liveness or real-time guarantee. Calls and supplemental overlapping-cutoff case are separate abstract controls, not a combined proof or a Green run.'),indent=2,sort_keys=True))
