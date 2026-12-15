"""A small fictional fare comparison over the three shipped source sheets."""
import re

from config.pilot_genesis import require
from .pilot_cockpit_view import Record, Workspace

SOURCES = ('examples/flight_cedar.txt','examples/flight_harbor.txt','examples/flight_harbor_v2.txt')
LABEL = 'Airfare · baggage price changed'
SCENARIO = 'One adult · Tirana to Vienna · one 20 kg checked bag'


def source_values(text, carrier, *, includes_bag):
    heading = carrier+' — one-way fare for one adult, Tirana to Vienna.'
    require(text.startswith(heading+'\n'),'pilot_airfare_example_scenario')
    rule = (r'The fare is EUR (\d+), including taxes and one checked bag up to (\d+) kg\.'
            if includes_bag else r'The fare is EUR (\d+), including taxes\. One 20 kg checked bag costs an additional EUR (\d+)\.')
    lines = text.splitlines()
    match = re.fullmatch(rule,lines[1]) if len(lines)==3 else None
    require(match is not None and lines[-1]=='There are no other mandatory fees. Seat selection is optional.',
            'pilot_airfare_example_terms')
    base, bag = map(int,match.groups())
    require(base>0 and bag>0 and (not includes_bag or bag>=20),'pilot_airfare_example_amounts')
    return base,0 if includes_bag else bag


def workspace_for_airfare(sheets):
    require(type(sheets) is dict and set(sheets)==set(SOURCES),'pilot_airfare_example_sources')
    texts = [sheets[name].decode('utf-8',errors='strict') for name in SOURCES]
    cedar = source_values(texts[0],'Cedar Air',includes_bag=True)
    before,after = (source_values(text,'Harbor Air',includes_bag=False) for text in texts[1:])
    require(before[0]==after[0] and before[1]>after[1],
            'pilot_airfare_example_single_figure_change')
    cases = []
    for label,harbor in (('Before',before),('After',after)):
        cedar_total, harbor_total = sum(cedar),sum(harbor)
        cases.append(dict(label=label,cedar_total=cedar_total,harbor_total=harbor_total,
            harbor_base=harbor[0],harbor_bag=harbor[1],
            cheaper='Cedar Air' if cedar_total<harbor_total else 'Harbor Air',
            difference=abs(cedar_total-harbor_total)))
    view = Workspace('Example',goal=SCENARIO,status='Fictional fare sheets · informational example')
    view.airfare = dict(label=LABEL,cases=cases,
        changed=f'Harbor Air’s 20 kg bag charge changed from EUR {before[1]} to EUR {after[1]}. Its EUR {before[0]} fare and the Cedar Air sheet stayed the same.',
        uncertainty='Refundability is unspecified in both versions.')
    for title,body in zip(('Cedar Air · both versions','Harbor Air · before','Harbor Air · after'),texts,strict=True):
        view.add(Record('Evidence · '+title,body,group='Evidence & boundaries'))
    return view
