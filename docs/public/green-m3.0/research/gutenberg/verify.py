"""Radiolaria M3 / Gutenberg A.1. Python 3.10+ stdlib. No network, no installations.
Default checks committed outputs. --emit-new writes missing files only.
"""
import sys, json, hashlib, collections, itertools
import xml.etree.ElementTree as ET
from pathlib import Path
if not __debug__: raise SystemExit('Run without -O')
root=Path(__file__).resolve().parent
assert sys.argv[1:] in ([],['--emit-new'])
def test_file(name,data):
    dest=root/name
    if sys.argv[1:] and not dest.exists():
        with dest.open('xb') as f: f.write(data)
    assert dest.read_bytes()==data, name
def sha(b):return hashlib.sha256(b).hexdigest()
def read(name):
    data=(root/'tables'/name).read_bytes()
    assert data.endswith(b'\n') and b'\r' not in data
    return data
raw=read('dell.tsv')
assert raw==read('mac-initial.tsv')==read('mac-replay.tsv')
assert sha(raw)=='3e73a5d178b16d4e3d12ab328e41fc237fe6b7b55e5a358c08ffd69a8f1d5e93'
control=read('mac-control.tsv')
assert sha(control)=='3e72e843d690397a86b8380a59188128a900c71a93cc26e022b02ba814bc7241'
lines=raw.splitlines(); bad=control.splitlines()
assert len(lines)==len(bad)==8000
neg=0
rows={}
for g in range(130,180):
    unit=60*210*297*g+110_000_000
    cap=max(c for c in range(1,21) if c*unit+400_000_000<=12_000_000_000)
    for n in range(1,161):
        x=(g-130)*160+n
        b,t=divmod(n-1,cap);b+=1;t+=1
        y=16*(20*cap+t)+b
        assert lines[x-1]==f'{x}\t{y}'.encode('ascii')
        mutant=16*(20*cap+n%cap)+b
        assert bad[x-1]==f'{x}\t{mutant}'.encode('ascii')
        assert (y!=mutant)==(t==cap)
        neg+=y!=mutant
        k=(n*unit+b*400_000_000+999_999_999)//1_000_000_000
        p=10*n+7+5*b+k+233*(b>8)
        rows[n,g]=(b,k,p,cap,t)
assert neg==466
cut=['n\tbudget_min_eur_inclusive\tbudget_max_eur_exclusive\tlast_affordable_g\tboxes_le_or_na\tkg_le_or_na\tyes_count\tno_count']
limits=['n\tmin_eur\tmax_eur\twithin_1530_count\tquestion\tmore_densities_than_exact_boxes']
stats=collections.Counter()
mix=[]; bad_shortcut=0; highs=[]; lows=[]; ambiguous=[]
for n in range(1,161):
    a=[rows[n,g] for g in range(130,180)]
    for i,(v,w) in enumerate(zip(a,a[1:])):
        b,k,p=v[:3];B,K,P=w[:3]
        assert b<=B and k<=K and p<=P
        if p==P:continue
        by_box=b<B; by_kg=k<K
        assert by_box or by_kg
        for x,z,q,_,_ in a:
            if by_box: assert (x<=b)==(q<=p)
            if by_kg: assert (z<=k)==(q<=p)
        stats['both' if by_box and by_kg else 'boxes_only' if by_box else 'kg_only']+=1
        size=i+1;stats['one_verdict_singleton']+=size in (1,49)
        cut.append('\t'.join(map(str,[n,p,P,130+i,b if by_box else '-',k if by_kg else '-',size,50-size])))
    has_yes=sum(p<=1530 for _,_,p,_,_ in a)
    uncertain=0<has_yes<50
    assert uncertain==(116<=n<=139)
    if uncertain:ambiguous.append(n)
    boxes=collections.Counter(x[0] for x in a)
    kg=collections.Counter(x[1] for x in a)
    bits=collections.Counter(x[0]<=8 for x in a)
    unclear=[k for k in kg if len({v[2]<=1530 for v in a if v[1]==k})==2]
    if unclear:mix.extend((n,k) for k in unclear)
    better=0
    for b,k,p,c,t in a:
        fits=p<=1530
        predicted=n<=115 or (n<=139 and b<=8)
        assert fits==predicted==(n<=max(115,min(139,8*c)))
        (highs if predicted else lows).append(p)
        bad_shortcut+=(b<=8)!=fits
        if uncertain:
            assert bits[b<=8]>=boxes[b]
            better+=bits[b<=8]>boxes[b]
            stats['same']+=bits[b<=8]==boxes[b]
            if not unclear:
                stats['both_sufficient_rows']+=1
                stats['box_singletons']+=boxes[b]==1
                stats['kg_singletons']+=kg[k]==1
    stats['more']+=better
    limits.append('\t'.join(map(str,[n,a[0][2],a[-1][2],has_yes,'boxes_le_8' if uncertain else ('always_yes' if has_yes else 'always_no'),better])))
assert ambiguous==list(range(116,140)) and bad_shortcut==103
assert (max(highs),min(lows))==(1530,1534)
assert rows[139,142][2]==1530 and rows[140,130][2]==1534
assert mix==[(119,96),(127,96),(137,92)]
assert (len(cut)-1,stats['boxes_only'],stats['kg_only'],stats['both'],stats['one_verdict_singleton'])==(2504,45,2264,195,111)
assert (stats['more'],stats['same'],stats['both_sufficient_rows'],stats['kg_singletons'],stats['box_singletons'])==(992,208,1050,62,0)
assert [g for g in range(130,180) if rows[120,g][2]>1582]==[179]
assert [g for g in range(130,180) if rows[120,g][2]>1530]==[178,179]
assert [g for g in range(130,180) if rows[120,g][1]==97]==[178]
history=collections.defaultdict(list)
for g in range(130,180):
    history[tuple(rows[n,g][2]<=1530 for n in range(1,161))].append(g)
classes=[[min(v),max(v),sum(k)] for k,v in history.items()]
assert classes==[[130,142,139],[143,152,136],[153,164,128],[165,177,120],[178,179,115]]
assert len({tuple(k[n-1] for n in [116,121,129,137]) for k in history})==len(classes)
for n,g,p in [(119,177,1333),(119,178,1571),(120,177,1343),(120,178,1582),(120,179,1583),(127,164,1413),(127,165,1651),(137,142,1509),(137,143,1747)]:
    assert rows[n,g][2]==p
def tbl(arr):return ('\n'.join(arr)+'\n').encode('ascii')
test_file('cuts.tsv',tbl(cut));test_file('runs.tsv',tbl(limits))
import runpy
records=runpy.run_path(str(root/'lean'/'check_records.py'))['validate']()
# The three control files witness logical errors. Their diagnostics do not prove the positive claims.
proof=dict(source='lean/Gutenberg.lean',toolchains='Lean 4.33.1 and 4.37.1',
    theorem_rule='Gutenberg.zh2_02',theorem_limits='Gutenberg.exactLimits',
    theorem_sufficiency='Gutenberg.enoughIff',theorem_necessity='Gutenberg.mustDistinguish',
    theorem_bit='Gutenberg.oneBit',reports_per_version=records['reports_per_version'],
    negative_controls_per_version=records['negative_controls_per_version'],
    source_sha256=records['source_sha256'],packing_sha256=records['packing_sha256'],
    log_4_33_1_sha256=records['log_sha256'][0],log_4_37_1_sha256=records['log_sha256'][1])
claims=[
('ZH2-01','byte comparison and exhaustive replay',dict(grid_rows=len(lines),control_mismatches=neg,tsv_sha256=sha(raw),control_sha256=sha(control))),
('ZH2-02','Lean on Dell for the rule, exact budget range and one-bit sufficiency and necessity. Error counts by exhaustive enumeration.',dict(**proof,always_yes_n='1..115',conditional_n='116..139',always_no_n='140..160',conditional_predicate='boxes <= 8',wrong_without_n=bad_shortcut,largest_accept=max(highs),smallest_reject=min(lows),min_budget_cents=100*max(highs),max_budget_cents=100*min(lows)-1)),
('ZH2-03','single observation, known n and EUR 1530',dict(conditional_rows=1200,strictly_more_candidates=stats['more'],equal_candidates=stats['same'],both_sufficient_rows=stats['both_sufficient_rows'],kg_singletons=stats['kg_singletons'],box_singletons=stats['box_singletons'],ambiguous_weight_n_kg=mix)),
('ZH2-04','analytic argument plus finite grid, arbitrary fixed budgets',dict(cuts=len(cut)-1,boxes_only=stats['boxes_only'],kg_only=stats['kg_only'],both=stats['both'],at_least_one_singleton_side=stats['one_verdict_singleton'],cut_table_sha256=sha(tbl(cut)))),
('ZH2-05','finite grid, repeated budget decisions, same paper at EUR 1530',dict(density_min_max_and_last_affordable_n=classes,distinguishing_runs=[116,121,129,137]))]
scope=dict(tariff='A.1',books='1..160',density_g_m2='130..179 integers',budget_eur=1530,decision='price_eur <= budget_eur',formal_status='ZH2-02 has a Lean proof for tariff A.1. ZH2-03 to ZH2-05 are analytic or exhaustive checks. Integration of automatic question generation into Home remains open.')
out=dict(study='Green-ZH2-Gutenberg-20261229',scope=scope,claims=[dict(id=i,method=m,values=d) for i,m,d in claims])
test_file('machine-manifest.json',(json.dumps(out,sort_keys=True,ensure_ascii=True,indent=2)+'\n').encode())
xml=ET.Element('mathematical-appendix',id=out['study'],version='2-draft')
def fill(p,d):
    for key,val in d.items():
        dest=ET.SubElement(p,key)
        if type(val) is list:
            for v in val: ET.SubElement(dest,'row').text=' '.join(map(str,v)) if type(v) in (list,tuple) else str(v)
        else:dest.text=str(val)
fill(ET.SubElement(xml,'scope'),scope)
for i,m,d in claims:fill(ET.SubElement(xml,'claim',id=i,method=m),d)
ET.indent(xml)
test_file('mathematical-appendix.xml',ET.tostring(xml,encoding='utf-8',xml_declaration=True)+b'\n')
print('PASS',len(lines),'rows',len(cut)-1,'cuts',stats['one_verdict_singleton'],'singletons',classes)
