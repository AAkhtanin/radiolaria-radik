"""Exact local inventory records offered to Green's semantic roles."""
import json

from .contracts import canonical, digest, require

SPAN = ('source_ref', 'revision', 'sha256', 'start', 'end')
LIMIT = 1_000_000


def _distinct(pairs):
    result = {}
    for k, v in pairs:
        require(k not in result, 'green_duplicate_json_field')
        result[k] = v
    return result


def record(text):
    value = json.loads(text, object_pairs_hook=_distinct)
    from . import green_quote
    if type(value) is dict and value.get('type') in green_quote.KINDS:
        require(green_quote.document(value)==text.encode(),'green_quote_canonical_document')
        return value
    require(type(value) is dict and type(value.get('item')) is str and
            0 < len(value['item'].strip()) <= 96 and value['item'] == value['item'].strip(), 'green_item')
    if value.get('type') == 'stock':
        require(set(value) == {'type', 'item', 'unit', 'usable'} and
                value['unit'] in ('piece', 'box') and type(value['usable']) is int
                and 0 <= value['usable'] <= LIMIT, 'green_stock_record')
    else:
        require(value.get('type') == 'packing' and set(value) == {'type','item','unit','pieces_per_unit'}
                and value['unit'] == 'box' and type(value['pieces_per_unit']) is int
                and 1 <= value['pieces_per_unit'] <= LIMIT, 'green_packing_record')
    return value


def fragments(sources):
    """Parse each complete nonblank UTF-8 JSON line inside the supplied file scope."""
    from . import green_quote
    quote_mode = green_quote.is_quote(sources)
    require(type(sources) in (tuple, list) and (1 if quote_mode else 2) <= len(sources) <= 3, 'green_file_count')
    rows = []
    seen = set()
    for source in sources:
        raw = source['text'].encode('utf-8')
        require(0 < len(raw) <= 16_384 and digest(raw) == source['sha256'] and
                type(source['revision']) is int and source['revision'] > 0 and
                type(source['source_ref']) is str and source['source_ref'] not in seen, 'green_source_bytes')
        seen.add(source['source_ref'])
        start = 0
        previous_count = len(rows)
        for line in raw.split(b'\n'):
            content = line.removesuffix(b'\r')
            if content.strip():
                require(len(rows) < 3 and len(content) <= 1024, 'green_record_bound')
                quote = content.decode('utf-8')
                span = {key: source[key] for key in SPAN[:3]}
                span.update(start=start, end=start+len(content))
                rows.append(dict(**span, fragment_id='fragment:'+digest(span), quote=quote, record=record(quote)))
            start += len(line)+1
        require(len(rows) > previous_count, 'green_empty_document')
    if quote_mode:
        kinds = [row['record']['type'] for row in rows]
        require(len(rows)==len(sources)==len(set(kinds)) and set(kinds)<=set(green_quote.KINDS)
                and len({row['record']['world'] for row in rows})==1, 'green_quote_distinct_sources')
        return rows
    stocks = [r for r in rows if r['record']['type'] == 'stock']
    require(len(stocks) == 2 and len({s['source_ref'] for s in stocks}) == 2 and
            any(s['record']['unit'] == 'piece' for s in stocks) and
            len({r['record']['item'] for r in rows}) == 1, 'green_stock_pair')
    return rows


def supported(sources):
    try:
        fragments(sources)
        return True
    except (KeyError, TypeError, ValueError, UnicodeError, RecursionError):
        return False


def chosen(sources, orchestrator, architect):
    from . import green_quote
    if green_quote.is_quote(sources):
        return green_quote.choose(fragments(sources),orchestrator,architect)
    require(orchestrator.get('file_operation') == 'aggregate_units' and
            architect.get('file_check') == 'reconcile_units', 'green_obligation_not_requested')
    by_id = {r['fragment_id']:r for r in fragments(sources)}
    selection = architect['selection']
    require(type(selection) is dict and set(selection) == {'left','right','packing'}, 'green_selection')
    claims = architect['claims']
    evidence = orchestrator['evidence_requests']
    selected = {}
    for name in ('left','right','packing'):
        key = selection[name]
        if name == 'packing' and key is None:
            continue
        require(type(key) is str and key in by_id and key not in (v['fragment_id'] for v in selected.values()),
                'green_selected_fragment')
        row = by_id[key]
        require(any(all(s[k] == row[k] for k in (*SPAN,'quote')) for s in claims) and
                any(all(s[k] == row[k] for k in SPAN[:3]) and s['start'] <= row['start'] < row['end'] <= s['end']
                    for s in evidence), 'green_fragment_not_admitted')
        selected[name] = row
    require(selected['left']['record']['type'] == selected['right']['record']['type'] == 'stock'
            and selected['left']['record']['unit'] == 'piece'
            and selected['left']['source_ref'] != selected['right']['source_ref'], 'green_unusable_contribution')
    if 'packing' in selected:
        p = selected['packing']
        require(p['record']['type'] == 'packing' and p['source_ref'] != selected['right']['source_ref'],
                'green_conversion_evidence_scope')
    return selected


def sources_scope(sources):
    return [{k: r[k] for k in SPAN[:3]} for r in sources]


def work_value(call):
    """One checked operation. Values passed up the tree always identify their producer."""
    name = call['operation']
    if name in ('read_stock', 'read_packing'):
        row = call['fragment']
        value = record(row['quote'])
        span = {k:row[k] for k in SPAN}
        require(row['fragment_id'] == 'fragment:'+digest(span) and value == row['record'] and
                len(row['quote'].encode()) == row['end']-row['start'], 'green_work_fragment')
        if name == 'read_stock':
            require(value['type'] == 'stock', 'green_work_stock')
            return dict(item=value['item'],unit=value['unit'],usable=value['usable'],source=row['fragment_id'])
        require(value['type'] == 'packing' and value['item'] == call['item'] and value['unit'] == call['unit'],
                'green_work_conversion')
        return dict(item=value['item'],unit=value['unit'],pieces_per_unit=value['pieces_per_unit'],source=row['fragment_id'])
    if name == 'convert_stock':
        stock = call['stock']; packing = call['packing']['value']
        require(stock['unit'] == packing['unit'] == 'box' and stock['item'] == packing['item']
                and type(packing['pieces_per_unit']) is int and 1 <= packing['pieces_per_unit'] <= LIMIT
                and type(stock['usable']) is int and 0 <= stock['usable'] <= LIMIT, 'green_conversion_input')
        return dict(item=stock['item'],unit='piece',usable=stock['usable']*packing['pieces_per_unit'],
                    source=stock['source'],packing_return=call['packing']['return_id'])
    require(name == 'sum_stock', 'green_work_operation')
    left, right = [call[k]['value'] for k in ('left','right')]
    require(left['unit'] == right['unit'] == 'piece' and left['item'] == right['item'] and
            all(type(x['usable']) is int and 0 <= x['usable'] <= LIMIT**2 for x in (left,right)), 'green_sum_input')
    return dict(item=left['item'],unit='piece',usable=left['usable']+right['usable'],
                contributors=[call['left']['return_id'],call['right']['return_id']])
