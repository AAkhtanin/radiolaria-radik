"""State and text layout for the English pilot, independent of terminal I/O."""
from dataclasses import dataclass, field
import textwrap

from .pilot_terminal_view import inert, width

DEFAULT = ('Answer from the selected documents only; distinguish supported facts, '
           'differences, and unknown information.')


def lines(value, columns):
    for paragraph in inert(value).split('\n'):
        chunks = textwrap.wrap(paragraph, max(1, columns // (2 if any(width(c) == 2 for c in paragraph) else 1)),
                               replace_whitespace=False, drop_whitespace=False)
        yield from chunks or ['']


def clip(text, columns):
    used = 0
    for index, char in enumerate(text):
        used += width(char)
        if used > columns:
            return text[:index]
    return text


@dataclass
class Record:
    title: str
    summary: object
    disclosure: object = None
    command: str | None = None
    key: tuple | None = None
    group: str = 'Execution'
    _cache: dict = field(default_factory=dict, init=False)

    def read(self, exact=False):
        if exact not in self._cache:
            value = self.disclosure if exact else self.summary
            try:
                self._cache[exact] = str(value() if callable(value) else value)
            except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
                self._cache[exact] = ('Evidence unavailable: ' + type(error).__name__ +
                                      '. Other verified records can still be opened.')
        return self._cache[exact]


class Workspace:
    def __init__(self, mode, *, goal='', status='Preparing session'):
        self.mode, self.goal, self.status = mode, goal, status
        self.records = []
        self.selection = self.top = self.scroll = 0
        self.detail, self.exact, self.focus = mode == 'Recorded', False, 'steps'
        self.duration = self.budget = ''
        self.follow = False
        self.notice = ''
        self.index = {}
        self.result_ready = None

    def reset(self):
        self.records.clear()
        self.index.clear()
        self.selection = self.top = self.scroll = 0
        self.result_ready = None
        self.exact = False

    def add(self, record, *, activate=False, replace=False):
        index = self.index.get(record.key) if record.key is not None else None
        if index is not None:
            if replace:
                self.records[index] = record
            return index
        index = len(self.records)
        self.records.append(record)
        if record.key is not None:
            self.index[record.key] = index
        if activate and self.follow:
            self.selection, self.scroll, self.exact = index, 0, False
        return index

    def result(self, index, *, requested=False):
        if requested or self.follow or not self.detail:
            self.open(index)
            self.result_ready = None
        else:
            self.result_ready = index

    def open(self, index=None):
        if self.records:
            if index is not None:
                self.selection = index
            self.detail, self.exact, self.scroll, self.focus = True, False, 0, 'detail'
            self.follow = False

    def key(self, key):
        if key == 'o' and self.result_ready is not None:
            self.result(self.result_ready, requested=True)
        elif key == 'tab' or key == 'shift_tab':
            self.follow = False
            self.focus = 'detail' if self.focus == 'steps' else 'steps'
            if self.focus == 'detail':
                self.detail = True
        elif key == 'esc':
            self.follow = False
            self.detail, self.exact, self.focus, self.scroll = False, False, 'steps', 0
        elif key == 'enter' and self.focus == 'steps':
            self.open()
        elif key == 'x' and self.detail and self.records and self.records[self.selection].disclosure:
            self.follow = False
            self.exact, self.scroll = not self.exact, 0
        elif key == 'f' and self.records and self.mode == 'Live':
            self.follow = True
            last = next((i for i in reversed(range(len(self.records)))
                         if self.records[i].group == 'Execution'), len(self.records)-1)
            self.selection, self.scroll, self.exact = last, 0, False
            self.detail, self.focus = True, 'detail'
        elif key in ('up','down','pageup','pagedown'):
            delta = dict(up=-1, down=1, pageup=-10, pagedown=10)[key]
            if self.detail and self.focus == 'detail':
                self.scroll = max(0, self.scroll + delta)
            elif self.records:
                self.follow = False
                order = self.order()
                position = order.index(self.selection)
                self.selection = order[max(0, min(len(order)-1, position + delta))]
                self.scroll, self.exact = 0, False

    def order(self):
        groups = ('Execution', 'Evidence & boundaries', 'History')
        return sorted(range(len(self.records)), key=lambda i: groups.index(self.records[i].group))

    def render(self, columns, rows):
        wide = columns >= 112 and rows >= 28
        columns = max(1, columns-1)  # Leave the terminal's autowrap cell empty.
        prefix = 'RADIK  /  ' + self.mode + '  /  ' + self.status
        head = [prefix, *list(lines(self.goal or 'New task', columns))[:2]]
        if self.duration or self.budget:
            head.append('   '.join(filter(None, (self.duration, self.budget))))
        count = sum(record.group == 'Execution' for record in self.records)
        head.append(f'Execution · {count} stages' if self.records else '')
        hints = 'Tab  Switch focus   ' + '↑↓  ' + (
            'Scroll   Esc  Back' if self.detail and self.focus == 'detail' else 'Select   Enter  Open')
        if self.detail and self.records and self.records[self.selection].disclosure:
            hints += '   x  ' + ('Summary' if self.exact else 'Exact evidence')
        if self.mode == 'Live' and self.records:
            hints += '   f  Latest'
        if self.mode == 'Recorded':
            hints += '   q  Close'
        area = max(1, rows-len(head)-2)
        menu = []
        active_row = 0
        group = None
        for i in self.order():
            record = self.records[i]
            if group != record.group:
                group = record.group
                menu.append(group)
            if i == self.selection:
                active_row = len(menu)
            menu.append(('› ' if i == self.selection else '  ')+record.title)
        if active_row >= self.top+area:
            self.top = active_row-area+1
        if active_row < self.top:
            self.top = active_row
        menu = menu[self.top:self.top+area]
        left_width = 31 if wide else columns
        if self.records:
            record = self.records[self.selection]
            if self.detail:
                text = list(lines(record.title + '\n\n' + record.read(self.exact), columns-left_width-3 if wide else columns))
                self.scroll = min(self.scroll, max(0, len(text)-area))
                detail = text[self.scroll:self.scroll+area]
            else:
                detail = ['Enter opens the selected record.']
        else:
            detail = list(lines(self.notice or self.status, columns-left_width-3 if wide else columns))[:area]
        if wide:
            content = []
            for i in range(area):
                left = clip(menu[i], left_width) if i < len(menu) else ''
                right = detail[i] if i < len(detail) else ''
                content.append(left + ' '*(left_width-width(left)+3) + right)
        else:
            content = detail if self.detail or not menu else menu
        notice = 'Result ready — o Open' if self.result_ready is not None else self.notice
        return frame(head, content, clip(inert(notice), columns), clip(hints, columns), rows)


def frame(head, body, notice, footer, rows):
    room = max(1, rows-len(head)-2)
    return (head + list(body)[:room] + ['']*max(0, room-len(body)) + [notice, footer])[:rows]
