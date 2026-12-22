"""Render a static Markdown index from the extended pair."""
from pathlib import Path
from xml.etree import ElementTree as ET
import json
import argparse

base = Path(__file__).resolve().parent
manifest = json.loads((base / 'MACHINE_MANIFEST_2_0_EXTENDED.json').read_bytes())
root = ET.parse(base / 'MATH_APPENDIX_2_0_EXTENDED.xml')
sources = manifest['sources']
lines = ['# Evidence by rule', '', '[Reading guide](README.md) · [Equations](MATH_APPENDIX_2_0.xml) · [Topology](MACHINE_MANIFEST_2_0.json)', '',
         'The first link for each reference opens GitHub. The adjacent GL link opens GitLab at the same revision. Reports are scoped summaries. An empty report column means no specific published account is attached here.', '']


def links(keys):
    out = []
    for key in keys:
        row = sources[key]
        path = row['path']
        label = path.split('/')[-1].replace('_', r'\_')
        out.append(f"[{label} L{row['first']}][{key}] [GL][g{key}]")
    return ' · '.join(out) or '—'


for section in root.findall('section'):
    lines.extend(['## ' + section.get('id') + ' · ' + section.get('name'), '',
                  '| Rule | Status and boundary | Source or checker | Public record |', '|---|---|---|---|'])
    for f in section:
        rid = f.get('id')
        row = manifest['records'][rid]
        name = row['name'].replace('|', r'\|')
        scope = f.findtext('scope').replace('|', r'\|').replace('\n', ' ')
        lines.append(f"| **{rid}** {name} | {row['status']} · {scope} | {links(row['code'])} | {links(row['evidence'])} |")
    lines.append('')
lines += ['## Public record', '']
for row in manifest['history'].values():
    lines.append('- ' + row['title'] + ' · ' + links([row['source']]))
lines.append('')
for key, loc in sources.items():
    lines.extend([f"[{key}]: {loc['github']}", f"[g{key}]: {loc['gitlab']}"])
path = base / 'EVIDENCE.md'
result = ('\n'.join(lines)+'\n').encode()
cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument('--write', action='store_true')
if cli.parse_args().write:
    path.write_bytes(result)
if path.read_bytes() != result:
    raise SystemExit('Index differs')
print('Matched clickable index', len(manifest['records']), len(sources))
