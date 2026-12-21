"""Station proposal projection. A receipt keeps the observation; only bound selections enter Work."""
import json
from decimal import Decimal, InvalidOperation
import re

from .contracts import canonical, digest
from .station_shift_domain import CHECKS


def schema(role, context, spec):
    from .dynamic_roles import CLAIM_KINDS, CRITIC_CHECKS, ROUTES

    def array(items):
        return {'type': 'array', 'items': items}

    def enum(values):
        return {'enum': list(values)}

    text = {'type': 'string'}
    properties = {'uncertainty': text}
    span_fields = {'source_ref': enum(spec.source_ids), 'revision': {'type': 'integer'},
                   'sha256': text, 'start': {'type': 'integer'}, 'end': {'type': 'integer'}, 'quote': text}
    if role == 'orchestrator':
        properties.update(route=enum([spec.required_route] if spec.required_route else ROUTES),
            station_needs=array(enum(CHECKS)), evidence_requests=array({'anyOf': [text,
                {'type': 'object', 'properties': span_fields}]}))
    elif role == 'architect':
        previous = context['predecessor']
        properties.update(statement=text, station_checks=array(enum(previous['orchestrator']['station_needs'])),
            claims=array({'type': 'object', 'properties': dict(span_fields,
                fragment_id=enum(row['id'] for row in context['admitted_fragments']), kind=enum(CLAIM_KINDS))}),
            program={'type': 'object', 'properties': {'route': enum([previous['projection']['route']]),
                                                      'optional_exceptions': {'type': 'boolean'}}})
    else:
        properties.update(verdict=enum(('ACCEPT', 'REVISE')), checks=array({'type': 'object',
            'properties': {'name': enum(CRITIC_CHECKS), 'passed': {'type': 'boolean'}}}),
            supporting_claims=array({'type': 'integer'}))
        if 'local_training_intents' in context['work']:
            properties['station_action'] = enum(context['work']['local_training_intents'])
    return {'type': 'object', 'properties': properties}


def _rows(value):
    if isinstance(value, list):
        return value
    return () if value is None else (value,)


def _names(value, allowed):
    return list(dict.fromkeys(row for row in _rows(value) if isinstance(row, str) and row in allowed))


def _text(value):
    if isinstance(value, str):
        try:
            value.encode('utf-8')
            return value
        except UnicodeEncodeError:
            pass
    return ''


def _unique_keys(items):
    value = dict(items)
    if len(value) != len(items):
        raise ValueError('ambiguous JSON object')
    return value


def _finite(_):
    raise ValueError('nonfinite JSON value')


def _project_integer(token):
    try:
        return int(token)
    except ValueError:
        # Keep the original numeral in the receipt. It cannot select a representable index.
        return None


def _parts(text):
    """Separate narrative from whole JSON blocks, keeping malformed blocks opaque."""
    from .stream_observation import decode_event_json
    start, cursor, nesting, quoted, escaped = 0, 0, [], False, False
    for index, char in enumerate(text):
        if not nesting:
            if char not in '{[':
                continue
            if cursor < index:
                yield None, text[cursor:index]
            start = index
            nesting.append(char)
        elif quoted:
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in '{[':
            nesting.append(char)
        elif char in '}]':
            nesting.pop()
            if not nesting:
                cursor = index + 1
                raw = text[start:cursor]
                try:
                    try:
                        doc = json.loads(raw, object_pairs_hook=_unique_keys, parse_constant=_finite, parse_int=_project_integer)
                    except RecursionError:
                        doc = decode_event_json(raw, parse_int=_project_integer)
                except (ValueError, UnicodeError):
                    continue
                yield doc, raw
    if not nesting and cursor < len(text):
        yield None, text[cursor:]


def _fields(observation, source):
    # Multiple explicit selections contribute independently. Conflicting scalar
    # decisions have no unique projection, including conflicting training intents.
    lists = ('evidence_requests', 'station_needs', 'claims', 'station_checks', 'checks', 'supporting_claims')
    scalars = ('route', 'program', 'station_action', 'statement', 'uncertainty', 'verdict',
               'task_id', 'source_scope_sha256', 'candidate_sha256', 'work_sha256', 'subject')
    binding_fields = {'kind','fragment_id','source_ref','revision','sha256','start','end','quote','name','passed'}
    result, conflicts, notes = {}, set(), []
    documents, prose = False, False
    parts = _parts(observation) if isinstance(observation, str) else ((observation, ''),)
    for part, raw in parts:
        if part is None:
            if raw.strip():
                notes.append(raw)
                prose = True
            continue
        documents = True
        for doc in _rows(part):
            if not isinstance(doc, dict):
                continue
            # A bound citation is checked as a unit. A failed quote or fragment
            # cannot regain a different identity by being scanned as narrative.
            if not binding_fields.intersection(doc):
                notes.extend(v for k,v in doc.items() if k not in lists and k not in scalars and isinstance(v,str))
            if 'channel' in doc and raw and raw in source['text']:
                notes.append(raw)
            for key in lists:
                if key in doc:
                    result.setdefault(key, []).extend(_rows(doc[key]))
            for key in scalars:
                if key in doc and key not in conflicts:
                    if key not in result:
                        result[key] = doc[key]
                        continue
                    try:
                        equal = canonical(result[key]) == canonical(doc[key])
                    except (ValueError, UnicodeError, RecursionError):
                        equal = False
                    if not equal:
                        result[key] = None
                        conflicts.add(key)
    default_note = observation if isinstance(observation,str) and (prose or not documents) else ''
    return result, notes, _text(result.get('uncertainty', default_note))


class _Fragments:
    """Resolve citations to exact UTF-8 offsets within the predecessor's admitted intervals."""
    def __init__(self, source, offered):
        self.raw = source['text'].encode()
        self.source = {key: source[key] for key in ('source_ref', 'revision', 'sha256')}
        self.by_id = {'fragment:' + digest(span): span for span in offered}
        self.intervals = []
        for span in sorted(offered, key=lambda row: row['start']):
            start, end = span['start'], span['end']
            if self.intervals and start <= self.intervals[-1][1]:
                self.intervals[-1] = self.intervals[-1][0], max(self.intervals[-1][1], end)
            else:
                self.intervals.append((start, end))

    def resolve(self, row):
        if isinstance(row, str):
            row = {'fragment_id': row} if row in self.by_id else {'quote': row}
        if not isinstance(row, dict):
            return None
        if any(key in row and (type(row[key]) is not type(val) or row[key] != val)
               for key, val in self.source.items()):
            return None
        if 'fragment_id' in row:
            ident = row['fragment_id']
            fragment = self.by_id.get(ident) if isinstance(ident, str) else None
            if fragment is None:
                return None
            intervals = [(fragment['start'], fragment['end'])]
        else:
            intervals = self.intervals
        if 'start' in row or 'end' in row:
            start, end = row.get('start'), row.get('end')
            if type(start) is not int or type(end) is not int or not any(
                    lower <= start < end <= upper for lower, upper in intervals):
                return None
        elif 'fragment_id' in row:
            start, end = intervals[0]
        elif _text(row.get('quote')):
            needle = row['quote'].encode()
            location = None
            for lower, upper in intervals:
                found = self.raw.find(needle, lower, upper)
                if found >= 0:
                    if location is not None or self.raw.find(needle, found + 1, upper) >= 0:
                        return None
                    location = found
            if location is None:
                return None
            start, end = location, location + len(needle)
        else:
            return None
        try:
            text = self.raw[start:end].decode()
        except UnicodeDecodeError:
            return None
        if 'quote' in row and row['quote'] != text:
            return None
        return dict(self.source, start=start, end=end)


def selected_spans(source, offered, rows):
    fragments, selected = _Fragments(source, offered), {}
    for row in _rows(rows):
        span = fragments.resolve(row)
        if span is not None:
            selected[span['start'],span['end']] = span
    return list(selected.values())


def _measurement_mentions(text, source):
    """Resolve a verbatim record or an unambiguous channel/value/unit mention to its source bytes."""
    from .station_evidence_coverage import _window_fields
    window_text = source['text']
    raw = window_text.encode()
    offsets = _window_fields(window_text)
    records = {}
    mentions = []
    for i, row in enumerate(json.loads(window_text, parse_float=Decimal)['rows']):
        for j, obs in enumerate(row['observations']):
            start, end = offsets['rows', i, 'observations', j]
            span = dict(start=start, end=end)
            literal = raw[start:end].decode()
            position = text.find(literal)
            if position >= 0 and raw.count(literal.encode()) == 1:
                mentions.append((position, span))
            key = obs['channel'], Decimal(str(obs['value'])), obs['unit']
            records.setdefault(key, []).append(span)
    channels = '|'.join(re.escape(name) for name in sorted({key[0] for key in records}, key=len, reverse=True))
    units = '|'.join(re.escape(name) for name in sorted({key[2] for key in records}, key=len, reverse=True))
    # Unknown prose is a citation only. No diagnosis, verdict or permission follows from a literal match.
    pattern = rf'(?<![\w.-])({channels})\s*[:=]?\s+([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s+({units})(?![\w/])'
    for match in re.finditer(pattern, text):
        try:
            key = match[1], Decimal(match[2]), match[3]
        except InvalidOperation:
            continue
        if len(records.get(key, ())) == 1:
            mentions.append((match.start(), records[key][0]))
    return [span for _, span in sorted(mentions, key=lambda pair: pair[0])]


def project(role, observation, context, spec):
    from .dynamic_roles import CLAIM_KINDS, CRITIC_CHECKS, ROUTES
    source = context['sources'][0]
    fields, notes, commentary = _fields(observation, source)
    mentions = [m for note in notes for m in _measurement_mentions(note, source)] if role != 'critic' else []
    if role == 'orchestrator':
        # Where the proposal leaves routing open, use the task's required or least structured route.
        route = spec.required_route or fields.get('route')
        transition = context.get('source_successor')
        if transition:
            route = transition['route']
        spans = selected_spans(source, context['available_exact_spans'], [*_rows(fields.get('evidence_requests')), *mentions])
        needs = _names(fields.get('station_needs', list(CHECKS) if mentions else []), CHECKS)
        from .station_evidence_coverage import covered_checks
        return dict(route=route if route in ROUTES else 'short', uncertainty=commentary,
                    station_needs=covered_checks(context['sources'][0]['text'], spans, needs), evidence_requests=spans)
    if role == 'architect':
        previous = context['predecessor']
        fragments = _Fragments(source, previous['orchestrator']['evidence_requests'])
        claims = {}
        mentioned = [dict(row, kind='unknown') for row in mentions]
        for proposed in (*_rows(fields.get('claims')), *mentioned):
            if not isinstance(proposed, dict) or proposed.get('kind') not in CLAIM_KINDS:
                continue
            span = fragments.resolve(proposed)
            if span is None:
                continue
            start, end, kind = span['start'], span['end'], proposed['kind']
            claims[start, end, kind] = dict(span, quote=fragments.raw[start:end].decode(), kind=kind)
        program = fields.get('program')
        needs = previous['orchestrator']['station_needs']
        checks = _names(fields.get('station_checks'), needs)
        if mentions and 'station_checks' not in fields:
            from .station_evidence_coverage import covered_checks
            checks = covered_checks(source['text'], list(claims.values()), needs)
        return dict(claims=list(claims.values()), statement=_text(fields.get('statement')),
            uncertainty=commentary, station_checks=checks,
            program=dict(route=previous['projection']['route'],
                         optional_exceptions=isinstance(program, dict) and program.get('optional_exceptions') is True))

    subject = context['subject']
    def matches_subject(row):
        return all(key not in row or row[key] == value for key, value in subject.items() if key != 'version') and (
            'subject' not in row or row['subject'] == subject)

    checks = {}
    for row in _rows(fields.get('checks')):
        if isinstance(row, dict) and row.get('name') in CRITIC_CHECKS:
            name = row['name']
            checks[name] = checks.get(name, True) and row.get('passed') is True and matches_subject(row)
    count = len(context['candidate']['claims'])
    indices = list(dict.fromkeys(index for index in _rows(fields.get('supporting_claims'))
                                 if type(index) is int and 0 <= index < count))
    accepted = (fields.get('verdict') == 'ACCEPT' and all(checks.get(name) for name in CRITIC_CHECKS)
                and bool(indices) and matches_subject(fields))
    product = dict(verdict='ACCEPT' if accepted else 'REVISE', uncertainty=commentary, supporting_claims=indices,
                   checks=[dict(name=name, passed=checks[name]) for name in CRITIC_CHECKS if name in checks])
    if 'local_training_intents' in context['work']:
        action = fields.get('station_action')
        product['station_action'] = action if accepted and action in context['work']['local_training_intents'] else 'monitor'
    return product
