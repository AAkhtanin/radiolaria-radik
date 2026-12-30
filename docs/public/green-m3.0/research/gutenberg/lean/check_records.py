"""Offline receipt check. No Lean executable is called. Run verify_zh2_02.py to compile."""
from pathlib import Path
import hashlib,re,sys
if not __debug__:raise SystemExit("Enable Python assertions")
root=Path(__file__).resolve().parent
sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
def validate():
    source_files=['Packing','Gutenberg','RejectGlobal','RejectStrict','RejectUpper']
    assert sha(root/'Packing.lean')=='04ccab51a2efc0cdcc6b7eace543e8ab8b4dbff02cf861d179dbdee72610d0c0'
    assert sha(root/'Gutenberg.lean')=='b0e05f6a64b234f120fafa0f76d6ed06e72992a9ebed2935e1184ad392b4a26c'
    names=[]
    for module,count in [('Packing',14),('Gutenberg',20)]:
        source=(root/(module+'.lean')).read_text()
        decl=re.findall(r'^theorem (\w+)',source,re.M)
        assert len(decl)==len(set(decl))==count
        names.extend(module+'.'+n for n in decl)
    assert all('Gutenberg.'+n in names for n in ('zh2_02','gap','exactLimits','splitWitness','enoughIff','mustDistinguish','oneBit'))
    previous=None
    for v in ('4.33.1','4.37.1'):
        log=root/('ZH2-02-'+v+'.txt')
        rows=log.read_text().splitlines()
        assert rows[0]=='$ bin/lean --version' and rows[1].startswith('Lean (version '+v+',') and rows[2]=='exit 0'
        for i,component in enumerate(('bin/lean','lib/lean/Init.olean')):
            assert re.fullmatch(r'SHA256 [a-f0-9]{64} '+re.escape(component),rows[3+i])
        for i,m in enumerate(source_files):
            path=root/(m+'.lean')
            assert rows[5+i]=='SHA256 '+sha(path)+' '+path.name
        off=10
        seen={}
        for src,count in [('Packing',10),('Gutenberg',24)]:
            assert rows[off]==f'$ bin/lean -o {src}.olean {src}.lean'
            for r in rows[off+1:off+count+1]:
                mat=re.fullmatch(r"'(\w+\.\w+)' (does not depend on any axioms|depends on axioms: \[propext\])",r)
                assert mat and mat[1] not in seen
                seen[mat[1]]=mat[2]
            off+=count+1
            assert rows[off]=='exit 0'
            off+=1
        assert sorted(seen)==sorted(names)
        assert sum('propext' in v for v in seen.values())==24
        if previous is not None:assert previous==seen
        previous=seen
        for name in source_files[2:]:
            src=name+'.lean'
            lines=(root/src).read_text().splitlines()
            formula=lines[4].removeprefix('example : ').removesuffix(' := by')
            if name=='RejectStrict':formula=formula.replace('(','').replace(')','')
            assert lines[5]=='  decide'
            assert rows[off:off+5]==['$ bin/lean '+src,src+':6:2: error: Tactic '+chr(96)+'decide'+chr(96)+' proved that the proposition','  '+formula,'is false','exit 1']
            off+=5
        assert rows[off:]==[f'ZH2_02_OK {v} Packing 14 Gutenberg 20 false_claims_rejected 3']
    return dict(versions=['4.33.1','4.37.1'],reports_per_version=34,negative_controls_per_version=3,
        source_sha256=sha(root/'Gutenberg.lean'),packing_sha256=sha(root/'Packing.lean'),
        log_sha256=[sha(root/('ZH2-02-'+v+'.txt')) for v in ('4.33.1','4.37.1')])
if __name__=='__main__':print("Receipt check only",validate())
