"""Project station inputs and conditional Work onto the frozen window and current local grant."""
from decimal import Decimal
import json
import re
from .exhibition_domain import CHECKS, CHANNELS, basis, followup, measure


def _window_fields(text):
    """Locate observation objects in the admitted source, including its literal JSON encoding."""
    decoder = json.JSONDecoder()
    space = re.compile(r'\s*')
    offsets = [0]
    for char in text:
        offsets.append(offsets[-1] + len(char.encode('utf-8')))
    fields = {}

    def skip(index):
        return space.match(text, index).end()

    def visit(start, path):
        token = text[start]
        if token in ('{', '['):
            obj = token == '{'
            close = '}' if obj else ']'
            index = skip(start + 1)
            ordinal = 0
            while text[index] != close:
                if ordinal:
                    index = skip(index + 1)  # comma in already validated JSON
                key = ordinal
                if obj:
                    key, end = decoder.raw_decode(text, index)
                    index = skip(skip(end) + 1)  # colon
                index = skip(visit(index, (*path, key)))
                ordinal += 1
            end = index + 1
        else:
            _, end = decoder.raw_decode(text, start)
        if (len(path) == 4 and path[0] == 'rows' and path[2] == 'observations'
                or len(path) == 3 and path[0] == 'rows' and path[2] == 'operational_context'):
            fields[path] = (offsets[start], offsets[end])
        return end

    visit(skip(0), ())
    return fields


def covered_checks(text, selected_spans, checks):
    """Project requested operations onto their measured inputs in this frozen window."""
    ranges = []
    for row in sorted(selected_spans, key=lambda span: (span['start'], span['end'])):
        first, last = row['start'], row['end']
        if ranges and first <= ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], max(ranges[-1][1], last))
        else:
            ranges.append((first, last))
    requested = list(dict.fromkeys(check for check in checks if check in CHECKS))
    if not ranges or not requested:
        return []
    if ranges == [(0, len(text.encode('utf-8')))]:
        return requested
    fields = _window_fields(text)
    window = json.loads(text, parse_float=Decimal)
    rows = window['rows']
    current = len(rows) - 1
    positions = {(i, v['channel']): fields['rows', i, 'observations', j]
                 for i, row in enumerate(rows) for j, v in enumerate(row['observations'])}

    def covers(field):
        first, last = field
        return any(lo <= first and last <= hi for lo, hi in ranges)

    def includes(check):
        required = [positions[current, channel] for channel in CHANNELS[check]]
        if check == 'balance':
            required.extend((positions[current - 1, 'inventory'], positions[current, 'checkFlow'],
                             fields['rows', current, 'operational_context']))
        return all(covers(field) for field in required)

    eligible = []
    for name in requested:
        if includes(name):
            needed = followup(name, measure(name, basis(window, name)))
            if needed is None or includes(needed):
                eligible.append(name)
    return eligible


def funded_checks(window, checks, policy, previous):
    """Budget complete branches; each selected measurement can have one observed follow-up."""
    remaining = min(policy['cells'], policy['cumulative_cells'] - previous) - 1
    enabled, deferred = [], []
    for check in checks:
        size = 1 + (followup(check, measure(check, basis(window, check))) is not None)
        if size <= remaining:
            enabled.append(check)
            remaining -= size
        else:
            deferred.append(check)
    return enabled, deferred


