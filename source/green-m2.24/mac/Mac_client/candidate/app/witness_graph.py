"""Versioned archival JSON graphs, never execution authority.

Node identities describe exact JSON values. Native nominal/type validation is
the producer's responsibility and precedes projection. No proof is enrolled by
Python identity across calls: the per-projection identity map only avoids
expanding the same object twice during one callback-free projection.
"""
from dataclasses import fields
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import time
from types import MappingProxyType

SCHEMA = 'radik.archival_json_graph.v01'
ROOT_SCHEMA = 'radik.archival_json_graph_root.v02'
MANIFEST_SCHEMA = 'radik.archival_json_graph_manifest.v01'
MAX_NODES = 1048576
MAX_DEPTH = 80
MAX_CHUNKS = 128
MAX_BODY = 67108864
MAX_EXPANDED = 67108864


def require(value, code):
    if not value:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=False, allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'witness_duplicate_json_key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError('witness_nonfinite')))


def identifier(value):
    require(type(value) is str and re.fullmatch('[a-f0-9]{64}', value) is not None,
        'witness_node_identifier')
    return value


def relative(name):
    require(type(name) is str and name and not name.startswith('/')
        and '\\' not in name and all(part not in ('', '.', '..', 'private',
            '.git', '.aws', '.codex', 'Arena') for part in name.split('/')),
        'witness_storage_path')
    return name


def _parent(root, name):
    """An anchored FD per directory; no path/mtime freshness shortcut."""
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root,
        'witness_storage_root')
    parts = relative(name).split('/')
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                dir_fd=directory)
            os.close(directory)
            directory = child
        return directory, parts[-1]
    except BaseException:
        os.close(directory)
        raise


def body_reference(reference):
    require(type(reference) is dict and set(reference) == {
        'object_path', 'object_sha256', 'object_bytes'}, 'witness_body_reference')
    identifier(reference['object_sha256'])
    require(type(reference['object_path']) is str and re.fullmatch(
        r'witness_(?:bodies|manifests)/[0-9]{3}_' + reference['object_sha256'] + r'\.json',
        reference['object_path']) is not None, 'witness_body_namespace')
    require(type(reference['object_bytes']) is int
        and 0 <= reference['object_bytes'] <= MAX_BODY, 'witness_body_bound')
    return reference


def read_body(root, reference):
    body_reference(reference)
    directory, name = _parent(root, reference['object_path'])
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
            dir_fd=directory)
        with os.fdopen(fd, 'rb') as stream:
            before = os.fstat(stream.fileno())
            require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size == reference['object_bytes'], 'witness_body_file')
            raw = stream.read(before.st_size + 1)
            after = os.fstat(stream.fileno())
        named = os.stat(name, dir_fd=directory, follow_symlinks=False)
        identity = lambda item: (item.st_dev, item.st_ino, item.st_mode,
            item.st_nlink, item.st_size, item.st_mtime_ns, item.st_ctime_ns)
        require(identity(before) == identity(after) == identity(named)
            and len(raw) == reference['object_bytes']
            and sha(raw) == reference['object_sha256'], 'witness_body_changed')
        return raw
    finally:
        os.close(directory)


def write_body(root, name, raw):
    require(type(raw) is bytes and len(raw) <= MAX_BODY, 'witness_body_bound')
    require(type(name) is str and re.fullmatch(
        r'witness_(?:bodies|manifests)/[0-9]{3}_' + sha(raw) + r'\.json', name) is not None,
        'witness_body_namespace')
    directory, leaf = _parent(root, name)
    try:
        fd = os.open(leaf, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600, dir_fd=directory)
        with os.fdopen(fd, 'wb') as stream:
            require(stream.write(raw) == len(raw), 'witness_body_short_write')
            stream.flush()
            os.fsync(stream.fileno())
        os.fsync(directory)
    finally:
        os.close(directory)
    reference = dict(object_path=name, object_sha256=sha(raw), object_bytes=len(raw))
    require(read_body(root, reference) == raw, 'witness_body_readback')
    return reference


def read_registry(workspace, reference, *, name='nominal_registry.json'):
    """Only fixed registry/predecessor headers belong to this metadata reader."""
    require(name in ('nominal_registry.json', 'public_consumers/produced_retained_bundle.json'),
        'witness_metadata_namespace')
    require(type(reference) is dict and set(reference) == {'path', 'sha256', 'size_bytes'}
        and type(reference['size_bytes']) is int and 0 <= reference['size_bytes'] <= MAX_BODY,
        'witness_metadata_reference')
    identifier(reference['sha256'])
    directory, leaf = _parent(workspace, name)
    try:
        fd = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, 'rb') as stream:
            before = os.fstat(stream.fileno())
            require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size == reference['size_bytes'], 'witness_registry_file')
            raw = stream.read(before.st_size + 1)
            after = os.fstat(stream.fileno())
        named = os.stat(leaf, dir_fd=directory, follow_symlinks=False)
        identity = lambda item: (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
            item.st_size, item.st_mtime_ns, item.st_ctime_ns)
        require(identity(before) == identity(after) == identity(named)
            and len(raw) == reference['size_bytes'] and sha(raw) == reference['sha256'],
            'witness_registry_changed')
        return decode(raw)
    finally:
        os.close(directory)


def node_children(node):
    require(type(node) is dict and set(node) == {'kind', 'value'},
        'witness_node_shape')
    kind, value = node['kind'], node['value']
    if kind == 'scalar':
        require(value is None or type(value) in (str, int, bool, float),
            'witness_scalar_type')
        require(type(value) is not float or math.isfinite(value), 'witness_scalar_type')
        return ()
    if kind == 'array':
        require(type(value) is list, 'witness_array_type')
        return tuple(identifier(item) for item in value)
    require(kind == 'object' and type(value) is list, 'witness_node_type')
    require(all(type(pair) is list and len(pair) == 2 and type(pair[0]) is str
        for pair in value), 'witness_object_type')
    keys = [pair[0] for pair in value]
    require(keys == sorted(keys) and len(set(keys)) == len(keys), 'witness_object_keys')
    return tuple(identifier(pair[1]) for pair in value)


def canonical_parts(nodes, root):
    """Stream the exact expanded JSON without allocating repeated trees."""
    pending = [('NODE', identifier(root), 0)]
    active = set()
    size = 0
    while pending:
        kind, value, depth = pending.pop()
        if kind == 'EXIT':
            active.remove(value)
            continue
        if kind == 'RAW':
            size += len(value)
            require(size <= MAX_EXPANDED, 'witness_expanded_bound')
            yield value
            continue
        require(depth <= MAX_DEPTH and value not in active, 'witness_cycle_or_depth')
        require(value in nodes, 'witness_missing_node')
        node = nodes[value]
        node_children(node)
        active.add(value)
        pending.append(('EXIT', value, depth))
        if node['kind'] == 'scalar':
            pending.append(('RAW', canonical(node['value']), depth))
            continue
        obj = node['kind'] == 'object'
        pending.append(('RAW', b'}' if obj else b']', depth))
        for index in reversed(range(len(node['value']))):
            item = node['value'][index]
            pending.append(('NODE', item[1] if obj else item, depth + 1))
            if obj:
                pending.append(('RAW', canonical(item[0]) + b':', depth))
            if index:
                pending.append(('RAW', b',', depth))
        pending.append(('RAW', b'{' if obj else b'[', depth))


def logical_identity(nodes, root):
    digest, size = hashlib.sha256(), 0
    for part in canonical_parts(nodes, root):
        digest.update(part)
        size += len(part)
    return dict(canonical_sha256=digest.hexdigest(), canonical_bytes=size)


def load_graph(root, descriptor, *, read_chunk=None, observation=None):
    require(type(descriptor) is dict and set(descriptor) == {
        'schema', 'root_node', 'manifest', 'canonical_sha256',
        'canonical_bytes', 'closure_mode'}, 'witness_graph_descriptor')
    require(descriptor['schema'] == ROOT_SCHEMA
        and descriptor['closure_mode'] == 'COMPLETE_OWNED_CAPTURE_PREFIX', 'witness_graph_schema')
    identifier(descriptor['root_node']);identifier(descriptor['canonical_sha256'])
    require(type(descriptor['canonical_bytes']) is int
        and 0 <= descriptor['canonical_bytes'] <= MAX_EXPANDED, 'witness_expanded_bound')
    def exact(reference):
        body_reference(reference)
        raw = read_body(root, reference) if read_chunk is None else read_chunk(reference)
        require(type(raw) is bytes and len(raw) == reference['object_bytes']
            and sha(raw) == reference['object_sha256'], 'witness_body_changed')
        return raw
    manifest_ref=descriptor['manifest']
    body_reference(manifest_ref)
    require(manifest_ref['object_path'].startswith('witness_manifests/'),'witness_manifest_namespace')
    manifest=decode(exact(manifest_ref))
    require(type(manifest)is dict and set(manifest)=={'schema','chunks','node_count'}
        and manifest['schema']==MANIFEST_SCHEMA and type(manifest['chunks'])is list
        and 0<len(manifest['chunks'])<=MAX_CHUNKS,'witness_manifest_shape')
    require(type(manifest['node_count'])is int and 0<manifest['node_count']<=MAX_NODES,
        'witness_node_bound')
    nodes,paths={},set()
    total=manifest_ref['object_bytes']
    for reference in manifest['chunks']:
        body_reference(reference)
        require(reference['object_path'].startswith('witness_bodies/'),'witness_chunk_namespace')
        total+=reference['object_bytes'];require(total<=3221225472,'witness_capture_byte_bound')
        require(reference['object_path']not in paths,'witness_duplicate_chunk')
        paths.add(reference['object_path'])
        chunk=decode(exact(reference))
        require(type(chunk)is dict and set(chunk)=={'schema','nodes'}
            and chunk['schema']==SCHEMA and type(chunk['nodes'])is list,'witness_chunk_schema')
        for entry in chunk['nodes']:
            require(type(entry)is dict and set(entry)=={'id','node'},'witness_entry')
            key,node=identifier(entry['id']),entry['node'];node_children(node)
            require(sha(canonical(node))==key,'witness_node_digest')
            require(key not in nodes,'witness_duplicate_or_conflicting_node')
            nodes[key]=node;require(len(nodes)<=MAX_NODES,'witness_node_bound')
    require(len(nodes)==manifest['node_count'],'witness_node_count')
    for node in nodes.values():
        require(all(child in nodes for child in node_children(node)),'witness_missing_node')
    require(logical_identity(nodes,descriptor['root_node'])=={
        key:descriptor[key]for key in('canonical_sha256','canonical_bytes')},'witness_logical_digest')
    if observation is not None:
        observation.update(chunks=len(manifest['chunks']),nodes=len(nodes),body_bytes=total,
            manifest_bytes=manifest_ref['object_bytes'],closure_mode=descriptor['closure_mode'])
    return nodes


def materialize(root, descriptor):
    nodes = load_graph(root, descriptor)
    return json.loads(b''.join(canonical_parts(nodes, descriptor['root_node'])))


REPORT_SCHEMAS = {
    'radik.g2e.passive_produced_consumer.v02': 'radik.g2e.passive_produced_consumer.v01',
    'radik.g2e.selected_native_report.v02': 'radik.g2e.selected_native_report.v01'}


def verify_report(workspace, value, *, expected_source_identity=None):
    """Full declared body closure, not a header-only availability ACK."""
    require(type(value) is dict and value.get('schema') in REPORT_SCHEMAS
        and value.get('reporting_profile') == 'FULL_WITNESS_GRAPH_V02'
        and 'material' not in value and 'material_graph' in value,
        'witness_report_profile')
    passive = value['schema'] == 'radik.g2e.passive_produced_consumer.v02'
    common = {'schema', 'kind', 'status', 'material_graph', 'reporting_profile',
        'reporting_binding', 'prerequisite_public_refs', 'omissions',
        'native_acceptance_or_authority_restored'}
    expected = common | ({'terminal_bundle_validation',
        'InitVar_public_binding_and_observed_context'} if passive else
        {'kind_attempt', 'observation_scope', 'entrypoint_contract'})
    if value.get('kind') == 'D_TERMINAL_VALIDATION' and not passive:
        expected |= {'preceding_produced_bundle_verified_ref',
            'preceding_produced_bundle_ref_status', 'same_value_association_basis'}
    require(set(value) == expected and type(value['kind']) is str
        and value['native_acceptance_or_authority_restored'] is False,
        'witness_report_header_shape')
    if passive:
        require(value['kind'] in ('RETAINED_CALL_INPUT', 'RUNTIME_BOUND_SOURCE',
            'RETAINED_ADMISSION', 'RETAINED_CONSUMPTION', 'FRESH_CHILD_COMPLETION',
            'PARENT_COMPLETION', 'PRODUCED_RETAINED_BUNDLE'), 'witness_report_kind_binding')
    binding = value['reporting_binding']
    require(type(binding) is dict and set(binding) == {'e_call_id',
        'source_identity_sha256', 'nominal_registry_ref', 'entrypoint'}
        and type(binding['e_call_id']) is str and binding['e_call_id']
        and type(binding['entrypoint']) is str and binding['entrypoint'],
        'witness_report_producer_binding')
    identifier(binding['source_identity_sha256'])
    if expected_source_identity is not None:
        require(binding['source_identity_sha256'] == identifier(expected_source_identity),
            'witness_report_source_identity')
    registry = binding['nominal_registry_ref']
    require(type(registry) is dict and set(registry) == {'path', 'sha256', 'size_bytes'}
        and type(registry['path']) is str
        and registry['path'].endswith('/' + Path(workspace).name + '/nominal_registry.json')
        and Path(workspace).name == 'native_e_' + binding['e_call_id']
        and type(registry['size_bytes']) is int and 0 < registry['size_bytes'] <= MAX_BODY,
        'witness_report_registry_binding')
    identifier(registry['sha256'])
    observed_registry = read_registry(workspace, registry)
    require(type(observed_registry) is dict
        and observed_registry.get('schema') == 'radik.p28.native_observer_registry.v01'
        and type(observed_registry.get('modules')) is list
        and observed_registry['entrypoint_binding']['contract']['entrypoint'] == binding['entrypoint'],
        'witness_report_registry_provenance')
    if not passive:
        require(type(value['entrypoint_contract']) is dict
            and value['entrypoint_contract'] == observed_registry['entrypoint_binding']['contract']
            and type(value['entrypoint_contract'].get('required_kinds')) is list
            and value['kind'] in value['entrypoint_contract']['required_kinds'],
            'witness_report_kind_binding')
    if value['kind'] == 'D_TERMINAL_VALIDATION' and not passive:
        previous = value['preceding_produced_bundle_verified_ref']
        require(type(previous) is dict and previous.get('path') ==
            'public_consumers/produced_retained_bundle.json'
            and value['preceding_produced_bundle_ref_status'] == 'VERIFIED_RAW_REF_AVAILABLE',
            'witness_terminal_predecessor_reference')
        predecessor = read_registry(workspace, previous,
            name='public_consumers/produced_retained_bundle.json')
        require(predecessor.get('schema') == 'radik.g2e.passive_produced_consumer.v02'
            and predecessor.get('kind') == 'PRODUCED_RETAINED_BUNDLE'
            and predecessor.get('reporting_binding') == binding,
            'witness_terminal_predecessor_binding')
        verify_report(workspace, predecessor, expected_source_identity=expected_source_identity)
    observation={}
    nodes = load_graph(workspace, value['material_graph'],observation=observation)
    require(nodes[value['material_graph']['root_node']]['kind'] == 'object',
        'witness_report_material_type')
    return dict(profile='FULL_WITNESS_GRAPH_V02',
        chunks=observation['chunks'], nodes=len(nodes),body_bytes=observation['body_bytes'],
        material_sha256=value['material_graph']['canonical_sha256'],
        material_bytes=value['material_graph']['canonical_bytes'])


def reconstruct_report(workspace, value):
    verify_report(workspace, value)
    record = {key: item for key, item in value.items()
        if key not in ('material_graph', 'reporting_profile', 'reporting_binding')}
    record['schema'] = REPORT_SCHEMAS[value['schema']]
    record['material'] = materialize(workspace, value['material_graph'])
    return record


class GraphStore:
    """One owned capture; every call captures current values, not prior authority."""
    def __init__(self, workspace, *, budget=None):
        self.workspace = Path(workspace)
        require(self.workspace.is_absolute() and self.workspace.is_dir()
            and not self.workspace.is_symlink()
            and self.workspace.resolve(strict=True) == self.workspace,
            'witness_storage_root')
        self.directory = self.workspace / 'witness_bodies'
        self.directory.mkdir(mode=0o700, exist_ok=False)
        (self.workspace/'witness_manifests').mkdir(mode=0o700,exist_ok=False)
        fd = os.open(self.workspace, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        self.budget = budget
        self.closed = False
        self.first_failure = None
        self.nodes, self.chunks = {}, []
        self.manifest_ref=None
        self.manifest_bytes=0
        self.counters = dict(project_calls=0, object_visits=0,
            intra_call_shared_hits=0, distinct_nodes=0, repeated_nodes=0,
            physical_body_bytes=0, expanded_bytes=0, body_readbacks=0,
            project_inclusive_wall_ns=0, project_inclusive_cpu_ns=0,
            chunk_write_readback_wall_ns=0, chunk_write_readback_cpu_ns=0,
            failed_project_calls=0,manifest_write_readback_wall_ns=0,manifest_write_readback_cpu_ns=0)

    def project(self, value, *, allowed=(), frozen_types=()):
        require(not self.closed, 'witness_capture_closed_no_retry')
        started, cpu = time.monotonic_ns(), time.process_time_ns()
        try:
            return self._project(value, allowed=allowed, frozen_types=frozen_types)
        except BaseException as error:
            self.counters['failed_project_calls'] += 1
            self.closed = True
            self.first_failure = dict(error_class=type(error).__name__,
                code=error.args[0] if type(error) is ValueError and len(error.args) == 1
                    and type(error.args[0]) is str
                    and re.fullmatch('[a-z][a-z0-9_]{0,95}', error.args[0]) else None)
            raise
        finally:
            self.counters['project_inclusive_wall_ns'] += time.monotonic_ns() - started
            self.counters['project_inclusive_cpu_ns'] += time.process_time_ns() - cpu

    def _project(self, value, *, allowed, frozen_types):
        # Identity reuse expires at return. A callback can change the next call's
        # input; that call recaptures it and hashes the resulting exact nodes.
        memo, active, additions = {}, set(), {}
        visits = [0]

        def visit(current, depth):
            visits[0] += 1
            require(visits[0] <= MAX_NODES and depth <= MAX_DEPTH, 'witness_projection_bound')
            typ = type(current)
            scalar = current is None or typ in (bool, int, str, float)
            if scalar:
                require(typ is not float or math.isfinite(current), 'witness_scalar_type')
                node = dict(kind='scalar', value=current)
            else:
                key = id(current)
                require(key not in active, 'witness_cycle_or_depth')
                if key in memo:
                    require(memo[key][0] is current, 'witness_projection_identity')
                    self.counters['intra_call_shared_hits'] += 1
                    return memo[key][1]
                active.add(key)
                if typ in frozen_types:
                    pairs = current.items
                    require(type(pairs) is tuple and all(type(pair) is tuple
                        and len(pair) == 2 and type(pair[0]) is str for pair in pairs),
                        'witness_frozen_shape')
                    require(len({pair[0] for pair in pairs}) == len(pairs), 'witness_object_keys')
                    values = dict(pairs)
                elif typ in allowed:
                    definitions = fields(current)
                    require(all(not field.name.startswith('_') for field in definitions),
                        'witness_nominal_fields')
                    values = {field.name: getattr(current, field.name) for field in definitions}
                elif typ in (dict, MappingProxyType):
                    require(all(type(name) is str for name in current), 'witness_object_keys')
                    values = current
                elif typ in (list, tuple):
                    values = None
                else:
                    raise ValueError('witness_nominal_type')
                if values is None:
                    node = dict(kind='array', value=[visit(item, depth + 1) for item in current])
                else:
                    node = dict(kind='object', value=[[name, visit(values[name], depth + 1)]
                        for name in sorted(values)])
                active.remove(key)
            raw = canonical(node)
            require(len(raw) <= MAX_BODY, 'witness_body_bound')
            identity = sha(raw)
            prior = self.nodes.get(identity, additions.get(identity))
            if prior is not None:
                require(prior == node, 'witness_content_conflict')
                self.counters['repeated_nodes'] += 1
            else:
                additions[identity] = node
                require(len(self.nodes) + len(additions) <= MAX_NODES, 'witness_node_bound')
            if not scalar:
                memo[id(current)] = (current, identity)
            return identity

        root = visit(value, 0)
        merged = dict(self.nodes, **additions)
        logical = logical_identity(merged, root)
        if additions:
            require(len(self.chunks) < MAX_CHUNKS, 'witness_chunk_bound')
            raw = canonical(dict(schema=SCHEMA, nodes=[dict(id=key, node=additions[key])
                for key in sorted(additions)]))
            require(self.counters['physical_body_bytes'] + self.manifest_bytes + len(raw) <= 3221225472,
                'witness_capture_byte_bound')
            name = 'witness_bodies/' + str(len(self.chunks) + 1).zfill(3) + '_' + sha(raw) + '.json'
            ticket = None if self.budget is None else self.budget.reserve('graph', name, len(raw))
            started, cpu = time.monotonic_ns(), time.process_time_ns()
            try:
                reference = write_body(self.workspace, name, raw)
            finally:
                self.counters['chunk_write_readback_wall_ns'] += time.monotonic_ns() - started
                self.counters['chunk_write_readback_cpu_ns'] += time.process_time_ns() - cpu
            if ticket is not None:
                self.budget.observed_write(ticket, len(raw))
                self.budget.acknowledge(ticket)
            self.chunks.append(reference)
            self.nodes.update(additions)
            self.counters['physical_body_bytes'] += len(raw)
            self.counters['body_readbacks'] += 1
            manifest_raw=canonical(dict(schema=MANIFEST_SCHEMA,
                chunks=[dict(row)for row in self.chunks],node_count=len(self.nodes)))
            require(self.counters['physical_body_bytes']+self.manifest_bytes+len(manifest_raw)<=3221225472,
                'witness_capture_byte_bound')
            manifest_name='witness_manifests/'+str(len(self.chunks)).zfill(3)+'_'+sha(manifest_raw)+'.json'
            ticket=None if self.budget is None else self.budget.reserve('graph',manifest_name,len(manifest_raw))
            started,cpu=time.monotonic_ns(),time.process_time_ns()
            try:self.manifest_ref=write_body(self.workspace,manifest_name,manifest_raw)
            finally:
                self.counters['manifest_write_readback_wall_ns']+=time.monotonic_ns()-started
                self.counters['manifest_write_readback_cpu_ns']+=time.process_time_ns()-cpu
            self.manifest_bytes+=len(manifest_raw)
            if ticket is not None:
                self.budget.observed_write(ticket,len(manifest_raw));self.budget.acknowledge(ticket)
        self.counters['project_calls'] += 1
        self.counters['object_visits'] += visits[0]
        self.counters['distinct_nodes'] = len(self.nodes)
        self.counters['expanded_bytes'] += logical['canonical_bytes']
        self.counters['manifest_bytes']=self.manifest_bytes
        return dict(schema=ROOT_SCHEMA,root_node=root,manifest=dict(self.manifest_ref),
            closure_mode='COMPLETE_OWNED_CAPTURE_PREFIX',**logical)
