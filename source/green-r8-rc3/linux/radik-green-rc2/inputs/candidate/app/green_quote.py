"""Typed public evidence and informational computations for one customer quote."""

import json
import re
from datetime import datetime, timezone

from .contracts import canonical, digest, require

GOAL = ('There are four of us. I have 80 GAME_EUR and need to keep 10 for the ride home. '
        'I want a lemonade for each person. How many of us could each get a whole mushroom pizza right now, '
        'up to four? What would the group spend on those pizzas and the four drinks? '
        "Check both the menu and the kitchen's available stock. If either source is missing, tell me what "
        'you can establish. Just give me a quote.')
CRITERION = ('Use the independently sourced menu and kitchen observations. Distinguish an affordable '
             'quantity from confirmed availability. Keep unknowns explicit and give an informational quote only.')
PROFILE = 'radik.green.stock_quote.v01'
MODE = 'GREEN_STOCK_QUOTE_V01'
SCOPE = 'state/green_quote_scope.json'
REFRESH_REQUEST = 'state/green_quote_refresh_request.json'
REFRESH_RESULT = 'state/green_quote_refresh_result.json'
KINDS = ('quote_menu', 'quote_stock', 'quote_recipe')
OPS = ('observe_quote_stock', 'read_quote_recipe', 'price_stock_quote')
NAMES = ('menu', 'stock', 'recipe')


def _keys(row, names):
    require(type(row) is dict and set(row)==set(names.split()),'green_quote_closed_record')


def _count(value, end=10000):
    return type(value) is int and 0<=value<=end


def record(row):
    kind=row.get('type')
    common='type world issuer evidence_sha256 observed_at valid_to captured_at '
    require(kind in KINDS and re.fullmatch(r'portable:[0-9a-f]{32}',row['world'])
        and re.fullmatch(r'[a-f0-9]{64}',row['evidence_sha256'])
        and type(row['observed_at']) is int and type(row['valid_to']) is int
        and type(row['captured_at']) is int and row['observed_at']<=row['captured_at']
        and 0<row['valid_to']-row['observed_at']<=3600,'green_quote_record_origin')
    if kind=='quote_menu':
        _keys(row,common+'revision currency mushroom lemonade body_sha256 roster_sha256')
        require(row['issuer']=='merchant' and row['revision']==2 and row['currency']=='GAME_EUR',
                'green_quote_menu_revision')
        require(all(re.fullmatch(r'[a-f0-9]{64}',row[k]) for k in ('body_sha256','roster_sha256')),
                'green_quote_menu_provenance')
        for name in ('mushroom','lemonade'):
            item=row[name]
            _keys(item,'available unit_price_minor')
            require(type(item['available']) is bool and _count(item['unit_price_minor'],100000) and
                    item['unit_price_minor']>0,'green_quote_price')
    elif kind=='quote_stock':
        _keys(row,common+'stock_unit mushroom_units other_pizza_capacity lemonade_units')
        require(row['issuer']=='kitchen' and row['stock_unit'] in ('whole_pizza','mushroom_portion')
                and all(_count(row[k]) for k in ('mushroom_units','other_pizza_capacity','lemonade_units')),
                'green_quote_stock_units')
    else:
        _keys(row,common+'input_unit output_unit portions_per_pizza recipe_id')
        require(row['issuer']=='kitchen' and row['input_unit']=='mushroom_portion' and
                row['output_unit']=='whole_pizza' and row['recipe_id']=='training:mushroom_pizza:v1'
                and _count(row['portions_per_pizza'],100) and row['portions_per_pizza']>0,'green_quote_recipe_units')
    return row


def is_quote(sources):
    return any(source['text'].startswith('{"') and '"type":"quote_' in source['text'] for source in sources)


def document(row):
    return canonical(record(row))


def verify_scope(selected, texts, *, participant):
    _keys(selected,'schema participant world goal criterion documents')
    require(selected['schema']==MODE and selected['participant']==participant=='customer'
        and (selected['goal'],selected['criterion'])==(GOAL,CRITERION)
        and type(selected['documents']) is list and 1<=len(texts)<=3
        and all(type(text) is str for text in (*selected['documents'],*texts))
        and len(set(texts))==len(texts)
        and sorted(selected['documents'])==sorted(texts),'green_quote_exact_participant_scope')
    records=[record(json.loads(text)) for text in texts]
    require(all(row['world']==selected['world'] and document(row).decode()==text
                for row,text in zip(records,texts,strict=True)),'green_quote_world_and_document')
    return records


def choose(rows,o,a):
    require(o.get('file_operation')=='assess_quote' and a.get('file_check')=='check_stock_quote',
            'green_quote_obligation_not_selected')
    by_id={row['fragment_id']:row for row in rows}
    selected={}
    for field,name,kind in zip(('left','right','packing'),NAMES,KINDS,strict=True):
        key=a['selection'][field]
        if key is None:
            continue
        require(key in by_id and by_id[key]['record']['type']==kind,'green_quote_typed_selection')
        row=by_id[key]
        span=('source_ref','revision','sha256','start','end')
        require(any(all(claim[k]==row[k] for k in (*span,'quote')) for claim in a['claims'])
            and any(all(request[k]==row[k] for k in span[:3]) and request['start']<=row['start']<row['end']<=request['end']
                    for request in o['evidence_requests']),'green_quote_source_not_selected')
        selected[name]=row
    require(selected,'green_quote_no_selected_evidence')
    return selected


def verify_fragment(row, kind):
    value=record(json.loads(row['quote']))
    span={key:row[key] for key in ('source_ref','revision','sha256','start','end')}
    require(value==row['record'] and value['type']==kind and document(value)==row['quote'].encode()
        and row['fragment_id']=='fragment:'+digest(span) and row['start']==0
        and row['end']==len(row['quote'].encode())==len(document(value))
        and digest(document(value))==row['sha256'],'green_quote_native_fragment')
    return value


def native_value(call):
    op=call['operation']
    tick=call['as_of']
    require(type(tick) is int,'green_quote_clock')
    if op in OPS[:2]:
        value=verify_fragment(call['fragment'],'quote_stock' if op==OPS[0] else 'quote_recipe')
        current=value['observed_at']<=tick<value['valid_to']
        return dict(current=current,record=value if current else None,source=call['fragment']['fragment_id'])
    require(op==OPS[2],'green_quote_native_operation')
    selected=verify_fragment(call['menu'],'quote_menu') if call['menu'] else None
    menu=call['current_menu']
    if menu is not None:
        record(menu)
        require(selected is not None and same_terms(selected,menu) and
                menu['evidence_sha256']!=selected['evidence_sha256'],'green_quote_fresh_terms_join')
    stock=call['stock']
    if stock is not None:
        record(stock)
        require(stock['type']=='quote_stock','green_quote_price_stock_type')
        if not stock['observed_at']<=tick<stock['valid_to']:
            stock=None
    current_menu=menu is not None and menu['observed_at']<=tick<menu['valid_to']
    result=dict(currency='GAME_EUR',party=4,ride_reserve_minor=1000,food_budget_minor=7000,as_of=tick,
                affordable_pizzas=None,confirmed_pizzas=None,total_minor=None,remaining_minor=None,
                confirmed_drinks=None,conditional_total_minor=None,menu_revision=menu['revision'] if current_menu else None,
                stock_unit=stock['stock_unit'] if stock else None,recipe_return=None,recipe_return_sha256=None,missing=[])
    if current_menu:
        prices=(menu['mushroom']['unit_price_minor'],menu['lemonade']['unit_price_minor'])
        drinks=prices[1]*4
        if menu['lemonade']['available'] and drinks<=7000:
            affordable=min(4,(7000-drinks)//prices[0]) if menu['mushroom']['available'] else 0
            result.update(affordable_pizzas=affordable,conditional_total_minor=drinks+affordable*prices[0])
        else:
            result['missing'].append('MENU_CANNOT_SUPPLY_FOUR_DRINKS_WITHIN_BUDGET')
    else:
        result['missing'].append('CURRENT_MENU')
    if stock is None:
        result['missing'].append('CURRENT_KITCHEN_STOCK')
        return result
    result['confirmed_drinks']=min(4,stock['lemonade_units'])
    if result['confirmed_drinks']<4:
        result['missing'].append('FOUR_LEMONADES_UNAVAILABLE')
        return result
    if stock['stock_unit']=='whole_pizza':
        available=stock['mushroom_units']
    else:
        child=call['recipe']
        if child is None or not child['value']['current']:
            result['missing'].append('CURRENT_MUSHROOM_RECIPE')
            return result
        recipe=record(child['value']['record'])
        require(recipe['type']=='quote_recipe' and recipe['world']==stock['world']
                and re.fullmatch(r'[a-f0-9]{64}',child['return_sha256']) and
                child['return_id']=='file-return:'+child['return_sha256'],'green_quote_child_recipe')
        if not recipe['observed_at']<=tick<recipe['valid_to']:
            result['missing'].append('CURRENT_MUSHROOM_RECIPE')
            return result
        available=min(stock['mushroom_units']//recipe['portions_per_pizza'],stock['other_pizza_capacity'])
        result['recipe_return']=child['return_id']
        result['recipe_return_sha256']=child['return_sha256']
    result['kitchen_pizza_capacity']=available
    if result['affordable_pizzas'] is not None:
        count=min(result['affordable_pizzas'],result['kitchen_pizza_capacity'])
        total=prices[1]*4+prices[0]*count
        result.update(confirmed_pizzas=count,total_minor=total,remaining_minor=8000-total)
    return result


def content(value):
    money=lambda amount: f'{amount//100}.{amount%100:02d} GAME EUR'
    observed=datetime.fromtimestamp(value['as_of'],timezone.utc).isoformat(timespec='seconds')
    if value['total_minor'] is not None:
        return (f"Confirmed in the {observed} observation: {value['confirmed_pizzas']} whole mushroom pizzas and four lemonades for "
                f"{money(value['total_minor'])}. Remaining: {money(value['remaining_minor'])}.")
    checked=('The current menu does not establish an affordable quantity.' if value['affordable_pizzas'] is None else
             f"The menu allows up to {value['affordable_pizzas']} pizzas and four lemonades for "
             f"{money(value['conditional_total_minor'])}, subject to availability.")
    return checked+' Unresolved: '+', '.join(value['missing'])+'.'


def same_terms(initial, current):
    return all(initial[k]==current[k] for k in
        ('type','world','issuer','revision','currency','mushroom','lemonade','body_sha256','roster_sha256'))


def confirmation_request(task, original, window_end):
    return dict(schema='green.quote_refresh_request.v01',task=task,world=original['world'],
                original_evidence_sha256=original['evidence_sha256'],menu_body_sha256=original['body_sha256'],
                roster_sha256=original['roster_sha256'],work_valid_to=window_end)
