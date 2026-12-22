"""Reproduce and test the reference from its two extended editions. Standard library only."""
import argparse
import collections
import copy
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import urllib.parse
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
PIN = '00dfe1963f0b43af90467b33aebbb2e01491dbb9'
X = 'MATH_APPENDIX_2_0'
J = 'MACHINE_MANIFEST_2_0'
GH = 'https://github.com/AAkhtanin/radiolaria-radik/blob/' + PIN + '/'
GL = 'https://gitlab.com/radiolaria/radik/-/blob/' + PIN + '/'
FIELDS = ('name', 'equation', 'inputs', 'rule', 'example', 'scope')


def check(ok, where):
    if not ok:
        raise ValueError(str(where))


def unique(items):
    result = {}
    for k, v in items:
        check(k not in result, ('duplicate JSON key', k))
        result[k] = v
    return result


def parse_json(data):
    return json.loads(data, object_pairs_hook=unique)


def as_xml(root):
    ET.indent(root, space='  ')
    return ET.tostring(root, encoding='utf-8', xml_declaration=True) + b'\n'


def as_json(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode()


def reduce_pair(root, data):
    x, j = copy.deepcopy((root, data))
    x.remove(x.find('sources'))
    x.set('edition', 'compact')
    for rule in x.iter('formula'):
        rule.remove(rule.find('refs'))
    del j['sources']
    j['edition'] = 'compact'
    for row in j['records'].values():
        del row['code'], row['evidence']
    for row in j['history'].values():
        del row['source']
    return as_xml(x), as_json(j)


def verify(root, data):
    check(data['release']['commit'] == PIN and data['edition'] == root.get('edition') == 'extended', 'edition')
    check(root.find('release').attrib == {k: str(v).lower() if isinstance(v, bool) else v
                                        for k, v in data['release'].items()}, 'release')
    check([e.text for e in root.findall('reading')] == data['reading'], 'reading guide')
    check(unique([(e.get('key'), e.text) for e in root.findall('status')]) == data['status'], 'status')
    check(set(data['status']) == {'IMPLEMENTED', 'PARTIAL', 'LIMITATION', 'VERIFIED', 'THEORETICAL'}, 'vocabulary')
    sources = data['sources']
    check(len(sources) == len(root.findall('./sources/source')), 'source count')
    for e, (sid, value) in zip(root.findall('./sources/source'), sources.items(), strict=True):
        check(e.attrib == dict(id=sid, **{k: str(v) for k, v in value.items()}), sid)
        p, a, b = value['path'], value['first'], value['last']
        check(p.startswith(('source/green-m2.24/', 'docs/public/green-m2.24/')) and
              '..' not in Path(p).parts and str(Path(p)) == p and 1 <= a <= b, sid)
        anchor = urllib.parse.quote(p) + '#L' + str(a)
        for key, base, sep in [('github', GH, '-L'), ('gitlab', GL, '-')]:
            check(value[key] == base + anchor + (sep + str(b) if b > a else ''), (sid, key))
        for field in ('file_sha256', 'span_sha256'):
            check(re.fullmatch('[0-9a-f]{64}', value[field]), sid)
    ids, links = set(), set()
    check([e.get('id') for e in root.findall('section')] == list(data['nodes']), 'sections')
    for section in root.findall('section'):
        name = section.get('id')
        node = data['nodes'][name]
        check(section.get('layer') == node['layer'] and section.get('name') == node['label'], name)
        check(node['formulas'] and [r.get('id') for r in section] == node['formulas'], name)
        for r in section:
            rid = r.get('id')
            check(rid not in ids and re.fullmatch(name + r'\.\d{2}', rid), rid)
            ids.add(rid)
            row = data['records'][rid]
            check(row['node'] == name and row['status'] == r.get('status') in data['status'], rid)
            check(row['name'] == r.findtext('name') and [e.tag for e in r] == [*FIELDS, 'refs'], rid)
            check(all(r.findtext(f).strip() for f in FIELDS), rid)
            check(row['code'] and (row['evidence'] or row['status'] not in ('VERIFIED', 'PARTIAL')), rid)
            for key, kinds in [('code', {'implementation', 'configuration', 'public_checker'}),
                               ('evidence', {'history', 'public_aggregate'})]:
                check(r.find('refs').get(key).split() == row[key], rid)
                check(all(k in sources and sources[k]['kind'] in kinds for k in row[key]), (rid, key))
                links.update(row[key])
    check(ids == set(data['records']), 'rule index')
    nodes = set(data['nodes']) | set(data['roles'])
    check(len(nodes) == len(data['nodes']) + len(data['roles']), 'role collision')
    seen = set()
    for edge in data['edges']:
        check(edge['origin'] in nodes and edge['target'] in nodes and edge['rule'] in ids, edge)
        check(edge['authority_flow_allowed'] is False, 'authority')
        seen.update([edge['origin'], edge['target']])
    check(seen == nodes, ('isolated', nodes - seen))
    check(len(data['avf_families']) == len({a['name'] for a in data['avf_families']}) == 16, 'families')
    check(all(a['rule'] in ids for a in data['avf_families']), 'family binding')
    check([a['id'] for a in data['criteria']] == [f'{i}.{j}' for i, n in
          enumerate((6, 4, 4, 5, 3, 4), 1) for j in range(1, n+1)], 'criteria')
    check(len({a['label'] for a in data['application_rows']}) == 41, 'rows')
    check([a['row'] for a in data['application_rows']] == list(range(1, 42)), 'order')
    for a in data['criteria'] + data['application_rows']:
        check(set(a['nodes']) <= data['nodes'].keys() and set(a['history']) <= data['history'].keys(), a)
    check(set(data['history']) == {f'{i:02}' for i in range(1, 25)} | {'scope', 'checks'}, 'history')
    for key, row in data['history'].items():
        links.add(row['source'])
        check(sources[row['source']]['path'].endswith('/history/' + key + '.md'), key)
    check(links == sources.keys(), 'unbound source')


def check_git(repo, sources):
    def git(*args):
        return subprocess.check_output(['git', '-C', str(repo), *args])
    check(git('rev-parse', PIN + '^{commit}').decode().strip() == PIN, 'commit absent')
    cache = {}
    for s in sources.values():
        path = s['path']
        if path not in cache:
            raw = git('show', PIN + ':' + path)
            cache[path] = sha256(raw).hexdigest(), raw.splitlines(keepends=True)
        digest, lines = cache[path]
        check(digest == s['file_sha256'] and s['last'] <= len(lines), path)
        span = b''.join(lines[s['first'] - 1:s['last']])
        check(sha256(span).hexdigest() == s['span_sha256'], (path, s['first']))
    print('Git objects checked', len(cache), PIN)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write', action='store_true', help='Derive only the two compact files')
    cli.add_argument('--repo', type=Path, help='Local Git clone containing the release commit')
    args = cli.parse_args()
    data = parse_json((HERE / (J + '_EXTENDED.json')).read_bytes())
    root = ET.fromstring((HERE / (X + '_EXTENDED.xml')).read_bytes())
    verify(root, data)
    for name, content in zip([X+'.xml', J+'.json'], reduce_pair(root, data), strict=True):
        path = HERE / name
        check(b'http://' not in content and b'https://' not in content, 'unexpected link in ' + name)
        if args.write:
            path.write_bytes(content)
        check(path.read_bytes() == content, 'projection mismatch in ' + name)
    if args.repo:
        check_git(args.repo, data['sources'])
    print('Matched', len(data['records']), 'records,', len(data['sources']), 'ranges,',
          len(data['edges']), 'edges, 16 families, 26 criteria and 41 rows')
    print(dict(collections.Counter(v['status'] for v in data['records'].values())))


if __name__ == '__main__':
    main()
