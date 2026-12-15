"""A bounded supplier computation guest. The host owns the exam and every effect."""
import hashlib
import io
import json
import re
import sqlite3
import tarfile
from contextlib import closing


CONTRACT = 'mushroom_stock_delivery'
VERSION = 'green.stock.delivery.v01'
FORMAT = 'green.supplier.relation.v1'
MEMBERS = ('manifest.json', 'handler.sql', 'stock.json')
LIMITS = (2048, 2048, 8192)
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._()-]{0,63}")
FIELD = re.compile(r"[a-zA-Z][a-zA-Z0-9_]{0,39}")


def require(condition, code):
    if not condition:
        raise ValueError(code)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def json_body(raw):
    def unique(pairs):
        value = dict(pairs)
        require(len(pairs) == len(value), 'supplier_duplicate_field')
        return value
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=unique,
                          parse_constant=lambda _: require(False, 'supplier_json_number'))
    except (UnicodeError, RecursionError, json.JSONDecodeError) as exc:
        raise ValueError('supplier_json') from exc


def archive_bytes(bodies):
    """Canonical, plain USTAR. No PAX extensions, links or path interpretation."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode='w', format=tarfile.USTAR_FORMAT) as archive:
        for name in MEMBERS:
            body = bodies[name]
            entry = tarfile.TarInfo(name)
            entry.mode = 0o644
            entry.size = len(body)
            archive.addfile(entry, io.BytesIO(body))
    return buffer.getvalue()


def _open(raw):
    require(type(raw) is bytes and 0 < len(raw) <= 32768, 'supplier_archive_bound')
    # Match each physical header against the canonical USTAR header before
    # reading its body. Extended tar records never enter a general tar parser.
    bodies = {}
    cursor = 0
    for name, limit in zip(MEMBERS, LIMITS):
        header = raw[cursor:cursor + 512]
        require(len(header) == 512 and re.fullmatch(b'[0-7]{11}\x00', header[124:136]),
                'supplier_archive_header')
        size = int(header[124:135], 8)
        require(0 < size <= limit, 'supplier_member_bound')
        entry = tarfile.TarInfo(name)
        entry.mode = 0o644
        entry.size = size
        require(header == entry.tobuf(format=tarfile.USTAR_FORMAT), 'supplier_canonical_member')
        bodies[name] = raw[cursor + 512:cursor + 512 + size]
        cursor += 512 + ((size + 511) // 512) * 512
    require(raw == archive_bytes(bodies), 'supplier_canonical_archive')
    m = json_body(bodies['manifest.json'])
    require(type(m) is dict and set(m) == {'format','contract','contract_version','publisher','version',
            'collection','portions','files'}, 'supplier_manifest')
    require(m['format'] == FORMAT and m['contract'] == CONTRACT and m['contract_version'] == VERSION,
            'supplier_contract_version')
    require(all(type(m[k]) is str and LABEL.fullmatch(m[k]) for k in ('publisher','version')),
            'supplier_public_label')
    require(all(type(m[k]) is str and FIELD.fullmatch(m[k]) for k in ('collection','portions')),
            'supplier_record_mapping')
    require(m['files'] == {k:sha(bodies[k]) for k in MEMBERS[1:]}, 'supplier_package_hash')
    data = json_body(bodies['stock.json'])
    require(type(data) is dict and set(data) == {m['collection']}, 'supplier_catalogue')
    rows = data[m['collection']]
    require(type(rows) is list and len(rows) <= 128, 'supplier_rows')
    quantities = []
    for row in rows:
        require(type(row) is dict and m['portions'] in row and len(row) <= 8, 'supplier_row')
        for key, value in row.items():
            require(FIELD.fullmatch(key) and (type(value) is str and len(value) <= 80 or
                    type(value) is int and 0 <= value <= 1000), 'supplier_record_field')
        n = row[m['portions']]
        require(type(n) is int and 0 <= n <= 1000, 'supplier_lot_quantity')
        quantities.append(n)
    try:
        sql = bodies['handler.sql'].decode('utf-8')
    except UnicodeError as exc:
        raise ValueError('supplier_handler_encoding') from exc
    require(sql.strip() and '\x00' not in sql, 'supplier_handler_text')
    meta = dict(contract=CONTRACT, contract_version=VERSION, package=sha(bodies['manifest.json']),
                archive_sha256=sha(raw), handler_sha256=sha(bodies['handler.sql']),
                basis_sha256=sha(bodies['stock.json']), publisher=m['publisher'], version=m['version'])
    return meta, sql, quantities


def inspect_package(raw):
    return _open(raw)[0]


def _guest(sql, quantities, requested):
    # An author receives only integers, no connection object, file names or owner capability.
    def authorize(action, arg1, arg2, database, cause):
        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ and database == 'main' and arg1 == 'lots' and arg2 in ('portions','position',''):
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION and arg2 in ('sum','min','max','count','coalesce','ifnull'):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    with closing(sqlite3.connect(':memory:', cached_statements=0)) as conn:
        conn.execute('PRAGMA temp_store=MEMORY')
        conn.execute('PRAGMA trusted_schema=OFF')
        conn.execute('CREATE TABLE lots(position INTEGER PRIMARY KEY, portions INTEGER NOT NULL)')
        conn.executemany('INSERT INTO lots VALUES (?,?)', enumerate(quantities))
        conn.execute('PRAGMA query_only=ON')
        # Finite instruction quota for this package ABI, independent of wall-clock time.
        require(hasattr(conn, 'setlimit'), 'supplier_sqlite_limits_required')
        for category, limit in ((sqlite3.SQLITE_LIMIT_LENGTH, 16384),
                                (sqlite3.SQLITE_LIMIT_SQL_LENGTH, 2048),
                                (sqlite3.SQLITE_LIMIT_COLUMN, 12),
                                (sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 24),
                                (sqlite3.SQLITE_LIMIT_COMPOUND_SELECT, 4),
                                (sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 4),
                                (sqlite3.SQLITE_LIMIT_VDBE_OP, 4096),
                                (sqlite3.SQLITE_LIMIT_ATTACHED, 0)):
            conn.setlimit(category, limit)
        conn.set_progress_handler(lambda: 1, 65536)
        conn.set_authorizer(authorize)
        try:
            cursor = conn.execute(sql, {'requested': requested})
            require(cursor.description and len(cursor.description) == 1, 'supplier_result_columns')
            rows = cursor.fetchmany(2)
        except (sqlite3.Error, MemoryError) as exc:
            raise ValueError('supplier_handler_refused') from exc
    require(len(rows) == 1 and type(rows[0][0]) is int and rows[0][0] in (0, requested),
            'supplier_result_shape')
    expected = requested if sum(quantities) >= requested else 0
    if rows[0][0] != expected:
        error = ValueError('supplier_result_disagrees_with_stock')
        error.counterexample = dict(quantities=list(quantities), requested=requested, expected=expected, actual=rows[0][0])
        raise error
    return rows[0][0]


def exam_package(raw):
    meta, sql, actual = _open(raw)
    scenarios = [('single_lot',[2]), ('split_lots',[1,1]), ('short',[1]), ('empty',[]),
                 ('zero_and_surplus',[0,4]), ('package_data',actual)]
    controls = [dict(name=name, quantities=rows, result=_guest(sql, rows, 2)) for name,rows in scenarios]
    return dict(**meta, controls=controls, passed=True)


def evaluate(raw, expected_package, expected_archive_sha256, quantity=2):
    meta, sql, rows = _open(raw)
    require(meta['package'] == expected_package and meta['archive_sha256'] == expected_archive_sha256,
            'supplier_admitted_bytes_changed')
    require(type(quantity) is int and quantity == 2, 'supplier_quantity_scope')
    n = _guest(sql, rows, quantity)
    require(n == quantity, 'supplier_insufficient')
    return dict(quantity=n, **{k:meta[k] for k in ('basis_sha256','handler_sha256','package','archive_sha256')})
