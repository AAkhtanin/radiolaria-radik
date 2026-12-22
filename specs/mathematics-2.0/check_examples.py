"""Read-only numerical witnesses and mutation tests. No Green imports or external calls."""
from fractions import Fraction as F
from itertools import product
from math import comb, prod
from pathlib import Path
import runpy
from xml.etree import ElementTree as ET

D = Path(__file__).resolve().parent
v = runpy.run_path(str(D / 'verify_reference.py'))
check = v['check']
plain = D / 'MATH_APPENDIX_2_0.xml'
index = D / 'MACHINE_MANIFEST_2_0.json'
rules = {e.get('id'): e for e in ET.parse(plain).iter('formula')}


def witness(key, valid, *anchors):
    text = ' '.join(rules[key].itertext())
    check(valid and all(a in text for a in anchors), key)
    print('PASS', key)


def risk_table():
    losses = [(433, 454), (439, 439), (499, 499), (603, 603)]
    channels = [('skip', 0, (0, 0)), ('lane', 1, (F(1, 2), F(1, 2))), ('processor', 2, (0, 1))]
    scores = {}
    for name, fee, alerts in channels:
        for clear, alarm in product(range(4), [None] if name == 'skip' else range(4)):
            if name == 'processor' and alarm == 0:
                continue
            dist = []
            for i, prior in enumerate([F(9, 10), F(1, 10)]):
                for action, p in [(clear, 1-alerts[i]), (alarm, alerts[i])]:
                    if p:
                        dist.append((losses[action][i] + fee, prior*p))
            check(sum(p for _, p in dist) == 1, 'probability')
            mean = sum(x*p for x, p in dist)
            left, tail = F(1, 10), 0
            for x, p in sorted(dist, reverse=True):
                take = min(left, p)
                tail += x*take
                left -= take
            check(left == 0, 'tail')
            scores[name, clear, alarm] = (mean, tail*10)
    return scores


def examples():
    scores = risk_table()
    def winners(w):
        table = {k: (1-w)*e+w*t for k, (e,t) in scores.items()}
        return {k for k, x in table.items() if x == min(table.values())}
    a, b = ('skip', 0, None), ('processor', 0, 1)
    witness('RISK.11', len(scores) == 32 and winners(0) == {a} and winners(F(1,4)) == {b},
            '32 plans', '436.95', '499', '603')
    witness('RISK.06', scores[a] == (F('435.1'),454) and scores[b] == (F('435.6'),441)
            and winners(F(1,27)) == {a,b}, '1/27')
    witness("RISK.12", winners(F(17,27)) == {b, ("skip",1,None)} and winners(1) == {("skip",1,None)}
            and F(439)-F("436.95") == F("2.05"), "17/27", "2.05")
    witness('RISK.05', (100+20)/2 == 60 and F(3,4)*24+F(1,4)*60 == 33, '60', '33')
    gap = lambda p: (365+135*p)-(367+60*p)
    witness('BAG.05', [gap(p) for p in (F(1,50), F(2,75), F(2,51))] == [-F(1,2),0,F(16,17)], '16/17','2/75')
    floor = lambda x, y: max(x,1)*max(y,1)
    witness('GT.05', floor(30000,30000) < floor(0,10**9) < floor(60000,30000), '30,000', '60,000')
    witness('GT.11', all(prod((0, 10**9)) < prod((k*30000, 30000)) for k in (1,2)), 'I⁺')
    delta = lambda p: F(1,8) - F(3,10)*p*(1+9*F(1,4))
    witness('AIR.10', delta(F(1,22)) == F(71,880) > F(8,100) > delta(F(1,20)), '71/880')
    witness('WATER.13', F(9,4)<F(12,4)<F(9,4)+1==F(13,4) and F(9,4)+3==F(21,4), '9/4','12/4')
    penalty = lambda p: -4*p*(1-p)
    witness('WATER.08', 3+penalty(F(3,4)) == F(144,64) > 3+penalty(F(11,16)) == F(137,64), '−4')
    q = 10**9
    def half(r,g,unsafe=False):
        return max(3600,min(604800,round(86400*(F(1,2)+r)*(1-g if g is not None else F(1,2)) /
                                         F(2 if unsafe else 1))))
    witness('K.17', half(F(9,16),0) == 91800 and half(F(9,16),None)==45900,'91800','45900')
    bounds = []
    for regret,unsafe in product([(0,1),(None,)],(False,True)):
        cells = [half(r,g,unsafe) for r,g in product([0,1],regret)]
        bounds.append((min(cells),max(cells)))
    witness('K.23', bounds == [(3600,129600),(3600,64800),(21600,64800),(10800,32400)], '129600','10800')
    rating = q//2
    for n in range(10):
        rating = min(q, max(0, rating + round(F((q if n<9 else 0)-q//2,8))))
        check((rating == q) == (n in (7,8)), 'saturation')
    witness('K.24', rating == 937500000, '937500000')
    witness('SEAT.01', comb(12,4)*comb(8,4) == 34650, '34,650')
    witness('LIMIT.01', {sum(x) for x in [(13,0,27),(13,8,19),(21,0,19)]} == {40}, '21,0,19')
    witness('LIMIT.06', 4660+1998+4+3 == 6665, '6665')
    witness('FUNDS.04', 1800-1390-134+134 == 410, '410','STATUS_PENDING')
    witness('FUNDS.03', all(min(g,50,max(10,(200*g+5000)//10000)) ==
                            min(g,50,max(10,(g+25)//50)) for g in range(1,8001)), '1025')
    witness('SENSE.02', [(i >= 3 and x >= 30) for i,x in enumerate([0,15,30],1)] == [False,False,True], '30')
    witness('PAIR.03', 13+1==14 and F(1,14) == F(14-13,14), '13 correct','−1/14')
    witness('PAIR.04', 13*4+2==54 and 13+40==53 and 38684+13363-37071-14077==899, '899','52047')
    witness('MESH.02', all(sum(b//n+(i<b%n) for i in range(n)) == b for b in range(65) for n in range(1,17)), '3,3,2')
    witness('SCI.01', [abs(a-F(1,2)) for a in [0,F(1,2),1,F(1,2)]] == [F(1,2),0,F(1,2),0], '1/4')
    inputs = set()
    for g,n in product(range(130,180),range(1,161)):
        grams = F(210*297*60*g, 10**6) + 110
        c = max(k for k in range(1,21) if grams*k+400<=12000)
        loads = [min(c,n-start) for start in range(0,n,c)]
        encoded = 16*(20*c+loads[-1])+len(loads)
        prefix, boxes = divmod(encoded,16)
        cap, final = divmod(prefix,20)
        gross = n*grams + 400*boxes
        check(sum(loads)==n==(boxes-1)*cap+final and cap==c and 1<=encoded<=8000
              and gross*10000<=2**31-1 and grams*10000==37422*g+1100000, (g,n))
        if (g,n)==(130,139):
            witness('FIT.04', (boxes,cap,final,encoded)==(8,19,6,6184) and gross==F('86111.554')
                    and 1390+7+5*boxes+(-(-gross//1000))==1524, '86.111554','1524')
        inputs.add(160*(g-130)+n)
    witness('FIT.03', inputs==set(range(1,8001)), '6184')


def negatives():
    x = (D / 'MATH_APPENDIX_2_0_EXTENDED.xml').read_bytes()
    j = (D / 'MACHINE_MANIFEST_2_0_EXTENDED.json').read_bytes()
    def accepted(root, obj):
        v['verify'](root, obj)
        check(v['reduce_pair'](root, obj) == (plain.read_bytes(), index.read_bytes()), 'projection')
    for issue in ('record loss','formula drift','status inflation','missing evidence','authority',
                  'misdirected link','invalid graph','pilot overwrite','missing matrix row'):
        root, obj = ET.fromstring(x), v['parse_json'](j)
        if issue == 'record loss':
            del obj['records']['GT.01']
        elif issue == 'formula drift':
            root.find(".//formula[@id='K.17']/equation").text = 'H=604800'
        elif issue == 'status inflation':
            obj['records']['PAIR.03']['status'] = 'VERIFIED'
        elif issue == 'missing evidence':
            obj['records']['FIT.04']['evidence'] = []
            root.find(".//formula[@id='FIT.04']/refs").set('evidence','')
        elif issue == 'authority':
            obj['edges'][0]['authority_flow_allowed'] = True
        elif issue == 'misdirected link':
            key = next(iter(obj['sources']))
            obj['sources'][key]['github'] += '0'
            root.find('sources/source').set('github', obj['sources'][key]['github'])
        elif issue == 'invalid graph':
            obj['edges'][0]['target'] = 'NO_SUCH_NODE'
        elif issue == 'pilot overwrite':
            obj['history'].pop('20')
        else:
            obj['application_rows'].pop()
        try:
            accepted(root, obj)
        except (KeyError, ValueError):
            print('REJECT', issue)
        else:
            raise ValueError(issue)
        accepted(ET.fromstring(x),v['parse_json'](j))
    print('Originals accepted after each change')


if __name__ == '__main__':
    examples()
    negatives()
