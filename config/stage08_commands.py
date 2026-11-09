"""Finite user commands shared by stdin and the labelled exam input source.

This module has no application imports or execution authority. Parameters name
admitted logical inputs; they never contain paths, grants or model instructions.
"""
import json


def require(value, code):
    if not value:
        raise ValueError(code)


PARAMETERS = {
    'create-primary': {'sources': 'comparison'},
    'run-primary': {'task': 'primary'},
    'qualify-experience': {'task': 'primary'},
    'use-experience': {'task': 'primary'},
    'switch-topic': {'sources': 'archive-desk'},
    'run-secondary': {'task': 'secondary'},
    'return-primary': {'task': 'primary'},
    'change-source': {'source': 'comparison-left', 'revision': 2},
    'continue-primary': {'task': 'primary'},
    'peer-current': {'source': 'rowan-support'},
    'archive-label': {'source': 'archive-shelf'},
    'compose-final': {'task': 'primary'},
    'save-once': {'scope_sha256': None},
    'peer-revoke': {'source': 'rowan-support'},
    'cancel-pending': {'sources': 'archive-desk'},
    'replay': {'evidence': 'current-session'},
    'exit': {},
}
PREREQUISITES = {
    'create-primary': (), 'run-primary': ('create-primary',),
    'qualify-experience': ('run-primary',), 'switch-topic': (),
    'run-secondary': ('switch-topic',), 'return-primary': ('run-primary',),
    'use-experience': ('qualify-experience',),
    'change-source': ('run-primary',), 'continue-primary': ('change-source',),
    'peer-current': ('continue-primary',), 'archive-label': ('continue-primary',),
    'compose-final': ('peer-current', 'archive-label'), 'save-once': ('compose-final',),
    'peer-revoke': ('peer-current',), 'cancel-pending': ('switch-topic',),
    'replay': ('compose-final',), 'exit': (),
}
EXAM_ACTIONS = tuple(PARAMETERS)


def request(action, *, save_consent):
    require(action in PARAMETERS, 'stage08_command_unknown')
    parameters = dict(PARAMETERS[action])
    if action == 'save-once':
        parameters['scope_sha256'] = save_consent
    return {'action': action, 'parameters': parameters}


def parse(value, *, save_consent):
    if type(value) is str:
        require(0 < len(value.encode('utf-8')) <= 4096, 'stage08_command_size')
        def unique(pairs):
            result = {}
            for key, item in pairs:
                require(key not in result, 'stage08_command_duplicate_field')
                result[key] = item
            return result
        value = json.loads(value, object_pairs_hook=unique)
    require(type(value) is dict and set(value) == {'action', 'parameters'}
        and type(value['action']) is str and type(value['parameters']) is dict,
        'stage08_command_shape')
    expected = request(value['action'], save_consent=save_consent)
    require(value == expected and all(type(value['parameters'][k]) is type(v)
        for k, v in expected['parameters'].items()), 'stage08_command_parameters')
    return expected


class Dispatcher:
    """Prerequisite-based mutations, with the same handlers for every input source."""
    def __init__(self, handlers, *, save_consent):
        require(set(handlers) == set(PARAMETERS) and all(callable(v) for v in handlers.values()),
            'stage08_command_handlers')
        self.handlers, self.save_consent = dict(handlers), save_consent
        self.completed = set()
        self.history = []

    def dispatch(self, value):
        command = parse(value, save_consent=self.save_consent)
        action = command['action']
        require('exit' not in self.completed, 'stage08_command_after_exit')
        require(action not in self.completed, 'stage08_command_already_completed')
        require(set(PREREQUISITES[action]) <= self.completed, 'stage08_command_prerequisite')
        result = self.handlers[action](**command['parameters'])
        self.completed.add(action)
        self.history.append(command)
        return command, result


def exam_inputs(*, save_consent):
    """Data only: every request enters the ordinary parser and dispatcher."""
    return tuple(request(action, save_consent=save_consent) for action in EXAM_ACTIONS)


def verify_exam(dispatcher):
    require(tuple(row['action'] for row in dispatcher.history) == EXAM_ACTIONS,
        'stage08_exam_sequence_incomplete')
