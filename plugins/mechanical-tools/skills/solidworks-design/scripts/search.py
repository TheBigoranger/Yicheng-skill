"""Offline mechanism search. Use --fetch ID or --fetch ID.format for on-demand files."""
import argparse
import csv
import gzip
import hashlib
from http.client import HTTPSConnection, HTTPException
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from zipfile import ZipFile, BadZipFile
from zlib import error as ZlibError

FORMATS = {'stl': '官网 STL', 'step': '官网 STEP 或压缩 STEP', '3mf': '官网 3MF'}
MAX_BYTES = 64 * 1024 * 1024

def variants(atlas):
    with (atlas/'STEMFIE'/'variants.csv').open(encoding='utf-8-sig', newline='') as f:
        for v in csv.DictReader(f):
            yield v

def links(v):
    return {v['编号']+'.'+fmt:v[col] for fmt,col in FORMATS.items() if v[col]}

def read_model(stream):
    body = stream.read(MAX_BYTES + 1)
    if not body or len(body) > MAX_BYTES:
        raise ValueError('模型为空或超过 64 MiB')
    return body

BUNDLED = Path(__file__).resolve().parents[1]/'library'
CONFIG = Path(os.environ.get('APPDATA') or os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'mechanical-atlas'/'config.json'

def setting(key):
    if CONFIG.is_file():
        return json.loads(CONFIG.read_text('utf-8-sig')).get(key)
    return None

def cache_root():
    return Path(os.environ.get('LOCALAPPDATA') or os.environ.get('XDG_CACHE_HOME') or Path.home()/'.cache')/'mechanical-atlas'

def save(path, body):
    path.parent.mkdir(parents=True,exist_ok=True)
    f = NamedTemporaryFile(dir=path.parent,delete=False)
    tmp = Path(f.name)
    try:
        with f:
            f.write(body)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)

def archive_url(url):
    return url=='https://jochen-gros.de/A/C-Lab_files/Digital_Wood_Joints_Complete.zip' or bool(
        re.fullmatch(r'https://codeload\.github\.com/[\w.-]+/[\w.-]+/zip/[0-9a-f]{40}',url))

def download(url, archive=False):
    target = urlsplit(url)
    if archive:
        if not archive_url(url):
            raise ValueError('非指定的上游压缩包')
    elif (target.scheme, target.netloc) != ('https', 'get.stemfie.org') or target.query or target.fragment:
        raise ValueError('只允许 STEMFIE 官网直链')
    conn = HTTPSConnection(target.netloc, timeout=45)
    try:
        conn.request('GET', target.path, headers={'User-Agent':'MechanicalAtlas/0.1'})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f'官网返回 HTTP {response.status}，请核对型号表')
        body = read_model(response)
        if response.length:
            raise ValueError('下载不完整')
    finally:
        conn.close()
    if target.path.lower().endswith('.stpz'):
        if body.startswith(b'PK'):
            with ZipFile(BytesIO(body)) as z:
                names = [f for f in z.namelist() if f.lower().endswith(('.step','.stp'))]
                if len(names) != 1:
                    raise ValueError('压缩包需要恰好一个 STEP 文件')
                with z.open(names[0]) as f:
                    return read_model(f)
        with gzip.GzipFile(fileobj=BytesIO(body)) as f:
            return read_model(f)
    return body

def verify(body, fmt, expected):
    digest = hashlib.sha256(body).hexdigest()
    if expected:
        if digest != expected:
            raise ValueError('SHA-256 与归档原件不符，请核对官网版本')
    elif fmt == 'step':
        if not body.lstrip().startswith(b'ISO-10303-21;') or b'END-ISO-10303-21;' not in body[-1024:]:
            raise ValueError('STEP 文件不完整')
    elif fmt == '3mf':
        with ZipFile(BytesIO(body)) as z:
            if not any(n.lower().startswith('3d/') and n.lower().endswith('.model') for n in z.namelist()):
                raise ValueError('3MF 缺少模型')
    elif not (len(body) > 84 and len(body) == 84 + 50 * int.from_bytes(body[80:84], 'little')
              or body.lstrip().startswith(b'solid ') and b'endsolid' in body[-1024:]):
        raise ValueError('STL 格式或长度错误')
    return digest

def fetch(atlas, name):
    name = name.lower()
    if not re.fullmatch(r'p[0-9]+-[0-9]+\.(stl|step|3mf)', name):
        raise ValueError('请指定单个文件名，如 p34-003.step')
    key, fmt = name.split('.')
    v = next((x for x in variants(atlas) if x['编号']==key), None)
    if not v or name not in links(v):
        raise ValueError('无该编号或格式，请查 variants.csv')
    url = links(v)[name]
    expected = v[fmt.upper()+' SHA256']
    if expected and not re.fullmatch('[a-f0-9]{64}', expected):
        raise ValueError('型号表 SHA-256 无效')
    folder = cache_root()/'STEMFIE'/(expected or hashlib.sha256(url.encode()).hexdigest())
    path = folder/name
    if path.is_symlink():
        raise ValueError('拒绝使用符号链接缓存')
    cached = path.is_file()
    if cached:
        with path.open('rb') as f:
            body = read_model(f)
    else:
        body = download(url)
    digest = verify(body, fmt, expected)
    if not cached:
        save(path,body)
    return dict(file=str(path), source=url, cached=cached, sha256=digest, verified_original=bool(expected))

def relative_file(name):
    return all(re.fullmatch(r'[\w. -]+',part) and not part.endswith(('.', ' ')) for part in name.split('/'))

def materialize(key, pack, selected):
    url = pack['url']
    if not re.fullmatch('[a-z]+',key) or not archive_url(url):
        raise ValueError('无效来源')
    root = cache_root()/'sources'/hashlib.sha256(url.encode()).hexdigest()[:16]
    folder = root/{'bosl':'BOSL2','nop':'NopSCADlib'}.get(key,key)
    expected = pack['files']
    pending = {}
    parents = set()
    cache = cache_root().resolve()
    if any(n not in expected for n in selected):
        raise ValueError('文件不在上游清单内')
    for name in (expected if pack.get('shared') else selected):
        if not relative_file(name) or not re.fullmatch('[0-9a-f]{64}',expected[name]):
            raise ValueError('无效路径或指纹')
        path = folder/name
        if path.parent not in parents:
            if not path.parent.resolve().is_relative_to(cache):
                raise ValueError('无效缓存目录')
            parents.add(path.parent)
        if path.is_symlink():
            raise ValueError('无效缓存路径')
        if path.is_file():
            with path.open('rb') as f:
                verify(read_model(f),'',expected[name])
        else:
            pending[name] = path
    if pending:
        with ZipFile(BytesIO(download(url,archive=True))) as z:
            members = {n.partition('/')[2]:n for n in z.namelist()}
            for name,path in pending.items():
                with z.open(members[name]) as stream:
                    body = read_model(stream)
                verify(body,'',expected[name])
                save(path,body)
    return folder, not pending

def render_stl(source, recipe):
    exe = os.environ.get('OPENSCAD_EXE') or setting('openscad') or shutil.which('openscad')
    if not exe or not Path(exe).is_absolute() or not Path(exe).is_file() or Path(exe).suffix.lower() in ('.cmd','.bat'):
        raise ValueError('需安装 OpenSCAD，或设置 OPENSCAD_EXE 为程序绝对路径')
    with NamedTemporaryFile(dir=source.parent,suffix='.stl',delete=False) as f:
        tmp = Path(f.name)
    try:
        run = subprocess.run([exe,'--export-format','binstl','-o',str(tmp),str(source)],
                             cwd=source.parent,capture_output=True,timeout=180,
                             creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if run.returncode or b'ERROR:' in run.stderr:
            raise ValueError('OpenSCAD 生成失败 '+run.stderr.decode('utf-8','replace')[-500:])
        with tmp.open('rb') as f:
            body = read_model(f)
        digest = verify(body,'stl',None)
        count = int.from_bytes(body[80:84],'little')
        if not count or len(body)!=84+count*50:
            raise ValueError('OpenSCAD 输出不是有效的二进制 STL')
        target = source.with_suffix('.stl')
        tmp.replace(target)
        return dict(file=str(target),sha256=digest,verified_original=digest==recipe['sha256'],
                    triangles=count,reference_triangles=recipe['triangles'])
    finally:
        tmp.unlink(missing_ok=True)

def fetch_card(atlas, ident, render=False):
    db = json.loads((atlas/'models.json').read_text('utf-8'))
    key = next((k for k in db['cards'] if k.lower()==ident.lower()),None)
    if not key or not re.fullmatch(r'[\w-]+',key):
        raise ValueError('该编号没有可下载文件，请查看卡片来源。STEMFIE 需指定文件名，如 p34-003.step')
    recipe = db['recipes'].get(key)
    if render and (not recipe or atlas.resolve()!=(BUNDLED/'atlas').resolve()):
        raise ValueError('--render 仅用于内置 BOSL2 示例')
    files, urls = [], []
    cached = True
    for name, selected in db['cards'][key].items():
        pack = db['packs'][name]
        folder, hit = materialize(name,pack,selected)
        cached &= hit
        urls.append(pack['url'])
        files.extend(str(folder/n) for n in selected)
        if name=='bosl':
            source = folder.parent/'examples'/(key+'.scad')
            if not source.resolve().is_relative_to(folder.parent.resolve()):
                raise ValueError('无效示例路径')
            save(source,recipe['source'].encode('utf-8'))
            files.append(str(source))
    result = dict(id=key,file=files[0],files=files,sources=urls,cached=cached,verified_sources=True)
    if render:
        result.update(render_stl(source,recipe))
        files.append(result['file'])
    return result

def norm(value):
    return re.sub(r'[\s_\-·]+', '', value.lower())

def invalidate(row, message):
    row['status'] = message
    row['cons'] = '旧版结论暂不引用，核对本版试验条件与局限'


def lookup(root, query, limit, notes_root=None, include_notes=True):
    root = root.resolve()
    atlas = root / 'atlas'
    data = json.loads((atlas / 'catalog.json').read_text(encoding='utf-8'))
    table = {}
    exact = []
    ident = re.sub(r'\.(stl|step|3mf)$', '', query.strip().lower())
    if re.fullmatch(r'p[0-9]+-[0-9]+|sp[nr][-–][a-z0-9]+[-–][0-9]+', ident) and any(
        r['src']=='stem' and not r['files'] for r in data['rows']):
        code = re.compile(r'(?<!\w)'+re.escape(ident)+r'(?!\w)', re.I)
        exact = [v for v in variants(atlas) if ident == v['编号'] or code.search(v['名称'])]
        if not exact:
            return
        table = {v['编号']:v for v in exact}
    terms = set()
    for part in re.findall(r'[\u3400-\u9fff]+|[a-zA-Z0-9_\-]+',query):
        word = norm(part)
        if len(word) >= 2:
            terms.add(word)
        if '\u3400' <= part[0] <= '\u9fff':
            terms.update(word[i:i+2] for i in range(len(word)-1))
    synonyms = []
    for line in data['aliases']:
        keys = [norm(k) for k in line.split()]
        if any(k in norm(query) for k in keys):
            synonyms.append(keys)
    rows = data['rows']
    private = notes_root.resolve() if notes_root else root
    if include_notes:
        if not private.is_dir():
            raise ValueError('找不到私人笔记目录。仅查内置图鉴可用 --no-notes')
        data['sources']['local'] = dict(name='本机项目记录',license='以笔记中的试件版本和工况为准',url='')
        cards = private/'cards.json'
        if cards.is_file():
            rows.extend(r for r in json.loads(cards.read_text('utf-8-sig')) if r['src']=='local')
    else:
        rows = [r for r in rows if r['src']!='local']
    known = {f:r for r in rows for f in r['files'][:1] if f.endswith('/note.md')}
    for path in (private.glob('*/*/note.md') if include_notes else ()):
        if path.is_symlink() or not path.resolve().is_relative_to(private.resolve()) or path.relative_to(private).parts[0] in ('references','atlas'):
            continue
        raw = path.read_bytes()
        note = raw.decode('utf-8-sig',errors='replace')
        link = '../'+path.relative_to(private).as_posix()
        if link in known:
            r = known.pop(link)
            if r.get('revision') != hashlib.sha256(raw).hexdigest():
                invalidate(r, '笔记已更新，先读原文确认状态')
        else:
            title = next((line.strip('# ') for line in note.splitlines() if line.strip()),path.parent.name)
            images = [p for p in path.parent.glob('preview.*') if p.is_file()]
            r = dict(id=path.parent.relative_to(private).as_posix(),title=title,src='local',files=[link],
                     status='核对最新笔记',img='../'+images[0].relative_to(private).as_posix() if images else '',
                     why='',adv='',cons='',uses='')
            rows.append(r)
        r['note'] = norm(note)
    for row in known.values():
        invalidate(row, '缺少本版笔记，实测结论待核对')
    scored = []
    for r in rows:
        if exact:
            for v in exact:
                if r['id'] == v['分类']:
                    part = next((t for t in r['parts'] if t['id']==v['编号']), None)
                    scored.append((100,r,part or dict(id=v['编号'],pic='',files=[])))
            continue
        title = norm(r['title'])
        use = norm(r['uses']+' '+r['id'])
        other = norm(' '.join([r['why'],r['adv'],r['cons']]))
        note = r.get('note','')
        score = 0
        for w in terms:
            score += min(4,len(w)-1)*(9 if w in title else 6 if w in use else 3 if w in other else 1 if w in note else 0)
        for keys in synonyms:
            score += max((4 if w in title else 3 if w in use else 1 if w in other else 0 for w in keys),default=0)
        if norm(query)==norm(r['id']):score+=100
        for keys in synonyms:
            if any(norm(query).startswith(w) and len(w)>6 for w in keys) and keys[0] in title:
                score+=15
        matched = next((t for t in r.get('parts',[]) if norm(query) in norm(t['name'])),None) if len(norm(query))>=5 else None
        if matched:score+=80
        if score:
            if r['src']=='local':score+=2
            scored.append((score,r,matched))
    for _,r,matched in sorted(scored,key=lambda x:-x[0])[:limit]:
        key = r['id']
        source = data['sources'][r['src']]
        picture = matched['pic'] if matched else r['img']
        missing = []

        def local(ref):
            if not ref:
                return ''
            base = private if r['src']=='local' else root
            path = (base/'atlas'/ref.split('#')[0]).resolve()
            if path.is_relative_to(base) and path.is_file():
                return str(path)
            missing.append(ref)
            return ''

        files = [p for ref in (matched or r)['files'] if (p := local(ref))]
        notes = [p for p in files if Path(p).name == 'note.md']
        link = (atlas/'index.html').as_uri()+'#'+key if r['src']!='local' else Path(notes[0]).as_uri() if notes else ''
        result = dict(id=key,title=r['title'],status=r['status'],principle=r['why'],benefit=r['adv'],risk=r['cons'],use=r['uses'],
                   image=local(picture), files=files[:3], notes=notes, link=link, missing=missing,
                   source=source['name'],license=source['license'],source_url=r.get('url') or source['url'])
        if r['src']=='stem' and not r['files']:
            if not table:
                table = {v['编号']:v for v in variants(atlas)}
            v = table[(matched or r['parts'][0])['id']]
            result.update(variant=v['编号'],name=v['名称'],downloads=links(v))
            result['link'] = (atlas/'index.html').as_uri()+'#'+v['编号'] if picture else (atlas/'STEMFIE/variants.csv').as_uri()
            if v.get('网格包围盒 X×Y×Z'):
                result['mesh_extents'] = v['网格包围盒 X×Y×Z']
        if r.get('packages'):
            result.update(packages=r['packages'],formats=r['formats'],fetch=key)
            if r['src']=='bosl':
                result['render'] = True
        yield result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('query',nargs='*')
    p.add_argument('--fetch',metavar='ID',help='例如 draw 或 p34-003.step，按需下载到用户缓存')
    p.add_argument('--render',action='store_true',help='用 OpenSCAD 生成 BOSL2 示例的 STL')
    group=p.add_mutually_exclusive_group()
    group.add_argument('--notes',type=Path,help='合并检索私人笔记目录')
    group.add_argument('--no-notes',action='store_true',help='忽略私人笔记')
    p.add_argument('--limit',type=int,default=5,choices=range(1,21))
    p.add_argument('--library',type=Path,default=os.environ.get('SOLIDWORKS_LIBRARY') or BUNDLED)
    p.add_argument('--json',action='store_true')
    a=p.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    if bool(a.fetch)==bool(a.query) or a.render and not a.fetch:
        p.error('指定检索词或 --fetch ID [--render]')
    if a.fetch:
        try:
            if '.' in a.fetch and not a.render:
                item = fetch(a.library/'atlas',a.fetch)
            else:
                item = fetch_card(a.library/'atlas',a.fetch,a.render)
        except (OSError,subprocess.TimeoutExpired,ValueError,KeyError,HTTPException,EOFError,BadZipFile,ZlibError,csv.Error) as exc:
            p.error('下载或校验失败。'+str(exc))
        if a.json:
            print(json.dumps(item,ensure_ascii=False))
        else:
            print(*item.get('files',[item['file']]),sep='\n')
            if item.get('verified_original') is False:
                print('本地生成结果与原件字节不同，请核对几何。' if a.render else '该规格无原件指纹，仅检查文件格式。',file=sys.stderr)
        sys.exit(0)
    try:
        private = None if a.no_notes else a.notes or os.environ.get('SOLIDWORKS_NOTES') or setting('notes')
        results=list(lookup(a.library,' '.join(a.query),a.limit,Path(private) if private else None,not a.no_notes))
    except (OSError,ValueError,KeyError,csv.Error) as exc: p.error('结构图鉴不可用，请检查库目录及索引。'+str(exc))
    if a.json: print(json.dumps(results,ensure_ascii=False))
    elif not results:
        print('无匹配。换功能词或失效词，或查以下索引。')
        for name in ['index.md','atlas/index.html','atlas/index.md','references/catalog.md','atlas/STEMFIE/variants.csv']:
            if (a.library/name).is_file(): print(a.library/name)
    else:
        for a in results:
            print(f"[{a['id']}] {a['title']}　{a['status']}　{a['source']} · {a['license']}")
            print('　'.join(s for s in [a['principle'],a['benefit'],a['risk'],a['use']] if s))
            print(*filter(None,dict.fromkeys([a['image'],*a['files'],*a['notes'],a['link']])),sep='\n')
            if 'downloads' in a:
                print(a['variant'], a['name'])
                if a.get('mesh_extents'):
                    print('网格包围盒 X×Y×Z（STL 按 mm 解释）',a['mesh_extents'])
                print('按需下载', '  |  '.join('--fetch '+n for n in a['downloads']))
            elif 'fetch' in a:
                print('按需获取', '/'.join(a['formats']), '--fetch', a['fetch'], '加 --render 生成 STL' if a.get('render') else '')
            elif not a['files'] and a['source_url']:
                print(a['source_url'])
            if a['missing']:
                print('未找到或超出库范围，勿据此判断实测结果。', *a['missing'])
