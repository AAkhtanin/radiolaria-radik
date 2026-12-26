"""Run the offline study from its directory with python3 -ISB verify.py.
Only named local Python programs are invoked. No compilation or network access.
Hashes detect drift relative to the supplied manifest. Verify the release
archive separately against a trusted published digest before using it.
"""
import hashlib, json, subprocess, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from collections import Counter

if not __debug__ or sys.version_info < (3,11):
    raise SystemExit('Use Python 3.11 or later without optimization.')
ROOT = Path(__file__).resolve().parent

def read(name):
    return json.loads((ROOT/name).read_bytes())

def execute(name,*args):
    return subprocess.run([sys.executable,'-ISB',name,*args],cwd=ROOT,
                          stdout=subprocess.PIPE,check=True,timeout=100).stdout

def decode(el):
    record = dict(el.attrib)
    if 'id' in record:
        record.update(evidence=[],related=[])
    for v in el:
        if v.tag=='source':
            record['evidence'].append(v.attrib['href'])
        elif v.tag=='related':
            record['related'].append(v.attrib['ref'])
        else:
            assert v.tag not in record
            record[v.tag]=json.loads(v.text) if v.get('encoding')=='json' else v.text
    return record

def main():
    m=read('Machine-Manifest.json')
    actual = {f.relative_to(ROOT).as_posix() for f in ROOT.rglob('*') if f.is_file()}
    assert actual==set(m['files'])|{'Machine-Manifest.json'}, 'Unexpected inventory. Use a clean directory.'
    for name,item in m['files'].items():
        p=ROOT/name
        assert not p.is_symlink() and ROOT in p.resolve().parents
        payload=p.read_bytes()
        assert len(payload)==item['bytes'] and hashlib.sha256(payload).hexdigest()==item['sha256'],name
    assert m['appendix']=='Research-Appendix.xml'
    x=ET.parse(ROOT/m['appendix']).getroot()
    assert x.tag=='researchAppendix' and int(x.get('version'))==m['format_version']==2
    assert decode(x[0])==m['metadata']
    assert all(e.tag=='claim' for e in x[1:]) and [decode(e) for e in x[1:]]==m['claims']
    claims={a['id']:a for a in m['claims']}
    assert len(claims)==len(m['claims'])==13
    for a in claims.values():
        assert set(a['evidence'])<=m['files'].keys() and set(a['related'])<=claims.keys()
    results={k:v['results'] for k,v in claims.items()}
    lab=m['metadata']['research_lab']
    rows=lab['series']
    assert len(rows)==8 and len(lab['study_path'])==16
    assert [r['key'] for r in rows]==['P2','P1','P3','P4','R4','R5','CASE','ATTEMPT']
    assert [r['answers'] for r in rows[:4]]==[[13,13,13],[75,74,75],[41,40,41],[84,83,84]]
    for r,tag in zip(rows[4:],('HISTORY','JOINT','CASE','ATTEMPT'),strict=True):
        assert r['answers']==results[tag]['sealed']
    text=(ROOT/'MILESTONES.md').read_text()
    for i,r in enumerate(rows,1):
        assert i==r['step'] and r['condition'] in text and r['theorem']==['pass','refused','pass']
        assert r['refusal_layer']==('proofs' if i==1 else 'answers')
        assert set(r['corresponding_claims'])<=claims.keys()
        for links in r['record'].values():
            assert all(url in text for url in links.values())
            assert all(r['commit'] in url for k,url in links.items() if k!='issue')
    assert all(s['observation'] in text for s in lab['study_path'])
    print('Local index · 16 steps, 8 Lab records. External files excluded from this offline check.')
    with zipfile.ZipFile(ROOT/'Rattle-Two-Reports.zip') as z:
        assert len(z.namelist())==10
        assert set(z.namelist())=={s[8:] for s in actual if s.startswith('example/')}
        for k in z.namelist():
            assert z.read(k)==(ROOT/'example'/k).read_bytes()
    print(len(actual),'files, 13 matched XML and JSON claims, 10 original example files')
    assert b'PASS' in execute('check.py')
    assert b'502 compatible' in execute('attempt/replay.py')
    assert results['CASE']['sealed']==[8,7,8] and results['ATTEMPT']['sealed']==[9,8,9]
    assert 'goal returns-clause-origin' in (ROOT/'attempt/diagnostic.txt').read_text()
    print('Case and attempt illustrations passed. Recorded series checked as data.')
    obs=json.loads(execute('finite/observe.py'))
    assert obs==read('finite/projections.json') and obs['pairs']==results['PAIRS']
    assert b'Agreement across 16' in execute('finite/recheck.py')
    bit=results['BIT']
    for k,v in bit['encodings'].items():
        assert v=={x:obs['observation'][k][x] for x in v}
    assert len(bit['encodings'])==16
    assert [k for k,v in bit['encodings'].items() if v['kept']==8]==bit['all_eight']==['0001','0101','1010','1110']
    assert [k for k,v in bit['encodings'].items() if v['different_world_sets']==0]==bit['same_world_sets']==['0101','1010']
    assert obs['single_61']==results['LEARN']['single_61'] and obs['observation']['full']==results['LEARN']['full']
    assert [obs['observation'][x]['kept'] for x in ('full','verified','sigtime','generic')]==[8,8,6,0]
    assert (obs['pairs']['all'],obs['pairs']['matched'])==(4590,414)
    proof=execute('finite/check_retention.py').decode().splitlines()
    assert len([line for line in proof if line[:4] in bit['encodings']])==16
    print('Observer and routing passed. Retention formula checked across all 16 codes.')
    g=json.loads(execute('finite/layers.py','finite'))
    assert g==read('finite/layers.json') and g['positive_budget_affine']==results['BUDGET']['coefficients']
    assert g['totals']==results['BUDGET']['graphs']
    assert sum(map(len,read('finite/model/vertices.json').values()))==54
    assert g['totals']['one']['projected_rollback_states_with_spare_D_closable_without_reread']==33
    cov=json.loads(execute('finite/coverage.py'))
    assert cov==read('finite/coverage.json') and cov['counts']==results['COVER']
    print('Layer closure, 33 of 54 rollback destinations and 30 statement orders passed.')
    d=read('finite/recorded.json')
    assert Counter(d['relation_smt']['outcomes'].values())==results['HISTORY']['separate_SMT']
    for k,key in [('seals','files_by_run'),('answers','sealed')]:
        assert [(d['joint_series'][i] if k=='seals' else d['joint_series'][i]['sealed'])[k] for i in ['A','B','A2']]==results['JOINT'][key]
    t=d['controlled_component']
    a,b=t['reads']
    assert (a['at'],a['query'],a['body'])==(b['at'],b['query'],b['body'])
    assert t['receipt_signed_at']<t['command_cutoff']<a['at']<t['read_cutoff']
    assert [a['state'],b['state']]==results['TICK']['observed']
    assert t['outcomes']['original']==t['outcomes']['restored']==['prior_debit','saved']
    assert t['outcomes']['candidate']==t['outcomes']['curator']==['saved','read_already_closed']
    print('PASS. Archived observations checked. No Rattle, Green or solver run.')

if __name__=='__main__':
    main()
