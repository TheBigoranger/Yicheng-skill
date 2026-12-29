"""Run from a clean checkout before sharing a marketplace snapshot. No network."""
from pathlib import Path
import json
import re
import sys

root = Path(__file__).resolve().parent
plugin = root / 'plugins/mechanical-tools'
skill = plugin / 'skills/solidworks-design'
atlas = skill / 'library/atlas'
sys.dont_write_bytecode = True
sys.path.insert(0, str(skill/'scripts'))
import search

def require(condition, message):
    if not condition:
        raise SystemExit(message)

def check():
    catalogs = ['.agents/plugins/marketplace.json','.claude-plugin/marketplace.json','.cursor-plugin/marketplace.json']
    bundles = {'lecture-tools':{'lecpdf-to-ada-tex'},'mechanical-tools':{'solidworks-design','solidworks-to-orca','orca-print-prep'},'shopping-tools':{'price-hunt'}}
    for path in catalogs:
        catalog = json.loads((root/path).read_text('utf-8'))
        entries = catalog['plugins']
        require(catalog['name']=='yicheng-skill' and len(entries)==len(bundles) and
                {entry['name'] for entry in entries}==bundles.keys(), f'Check entries in {path}')
        for entry in entries:
            src = entry['source']
            if path==catalogs[0]:
                require(src['source']=='local', 'Expected local plugin paths')
                src=src['path']
            require(src=='./plugins/'+entry['name'], f'Wrong plugin path in {path}')
    for name, expected in bundles.items():
        base = root/'plugins'/name
        manifests = [json.loads((base/f).read_text('utf-8')) for f in ('plugin.json','.cursor-plugin/plugin.json','.claude-plugin/plugin.json')]
        require(all(m['name']==name and m['version']==manifests[0]['version'] for m in manifests), f'Sync manifests for {name}')
        found = {f.parent.name for f in (base/'skills').rglob('SKILL.md')}
        require(found==expected, f'Check skill list for {name}')
        for key in expected:
            text=(base/'skills'/key/'SKILL.md').read_text('utf-8')
            require(('name: '+key) in text.split('---',2)[1].splitlines(), f'Check skill name for {key}')
    fixed = set()
    fixed.update(atlas/f for f in ('catalog.json','sources.md','index.html','bd/LICENSE',
                                  'STEMFIE/variants.csv','STEMFIE/CERN-OHL-W-2.0.txt'))
    data = json.loads((atlas/'catalog.json').read_text('utf-8'))
    require(len(data['rows'])==219 and 'local' not in data['sources'], 'Rebuild the public catalog without private records')
    table = list(search.variants(atlas))
    ids = {v['编号'] for v in table}
    require(len(table)==len(ids)==3394, 'Check variants.csv for absent or duplicate IDs')
    files = 0
    for v in table:
        require(re.fullmatch(r'p[0-9]+-[0-9]+',v['编号']), 'Invalid part ID')
        for name, url in search.links(v).items():
            require(re.fullmatch(r'https://get\.stemfie\.org/[^?#\\\s]+\.(?:stl|step|stpz|3mf)',url,re.I), f'Invalid source for {name}')
        for name in v['图鉴文件名'].split():
            require(name in search.links(v) and re.fullmatch('[a-f0-9]{64}',v[name.split('.')[1].upper()+' SHA256']), f'Check original fingerprint for {name}')
            files += 1
    require(files==419,'Check snapshot fingerprints')
    for r in data['rows']:
        require(r['src'] in data['sources'] and 'revision' not in r,'Unexpected project entry')
        if r['img']:
            require(re.fullmatch(r'views/(?:p\d+-\d+\.webp|(?:bar|d2f|gn|malta|yoke)\.svg)',r['img']), 'Unapproved image')
            fixed.add(atlas/r['img'])
        for part in r.get('parts',[]):
            require(part['id'] in ids and part['pic']==f"views/{part['id']}.webp" and not part['files'], 'Invalid preview reference')
            fixed.add(atlas/part['pic'])
        for name in r['files']:
            require(name.startswith('bd/') and (atlas/name).is_file() and (atlas/name).resolve().is_relative_to(atlas), 'Unexpected or missing data file')
    dims = list((atlas/'bd/src/bd_warehouse').glob('data*/*.csv'))
    require(len(dims)==65 and sum(f.suffix=='.webp' for f in fixed)==348,'Check parameter and preview counts')
    fixed.update(dims)
    for path in (skill/'library').rglob('*'):
        require(not path.is_symlink() and path.resolve().is_relative_to(root),f'Exclude links from the release: {path}')
        if not path.is_file():
            continue
        require(path in fixed, f'Exclude unexpected file from the release: {path}')
        fixed.remove(path)
        if path.suffix=='.webp':
            require(path.read_bytes()[8:12]==b'WEBP', f'Invalid WebP: {path}')
        else:
            text=path.read_text('utf-8-sig')
            require(not re.search(r'(?i)\b[a-z]:[\\/][\w\\]|/(?:home|Users)/[^/]+/|file:/{3}|\.\./[^/]+/[^/]+/note\.md',text),f'Remove local project references: {path}')
    require(not fixed,f'Missing release files: {fixed}')
    part, = search.lookup(skill/'library','SPN-NUT-0022',5)
    require(not part['missing'] and 'p34-003.step' in part['downloads'],'Check search and downloads')
    print('OK: 3 plugins, 5 skills, 219 entries, 3394 variants, 419 fingerprints, 348 previews, 65 dimension tables')

if __name__=='__main__':
    check()
