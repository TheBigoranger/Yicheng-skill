"""The gate between a finished folder and the public. Run it as
  uv run --with numpy --with scipy --with trimesh --with manifold3d --with rtree --with pillow --with markdown python scripts/release.py <command> <project>/Printables
  check                    every rule that a program can decide; exit 1 with a list of problems
  humanized                stamp the English texts, right after the humanizer pass; any later change voids it
  preview                  check, take pictures of the site pages, write build/preview.html
  approve "<his words>"    after ethan's yes to that preview: freeze the hashes of everything he saw
  guard                    exit 1 unless ethan approved exactly these files
  live <url>               note the Printables address, so that a second run edits that listing
  site                     push the site, wait for it, pull on the Raspberry Pi, compare all of it
release.json is described in references/release-json.md."""
import base64,hashlib,html,io,json,re,shutil,subprocess,sys,tarfile,tempfile,time,urllib.request
from pathlib import Path
import privacy
HERE=Path(__file__).parent;CONFIG=privacy.CONFIG;PENDING='https://www.printables.com/model/PENDING'
sha=lambda b:hashlib.sha256(b).hexdigest()
CODE=('.ts','.tsx','.mjs','.js','.astro','.css','.json')
LISTING=r'https://www\.printables\.com/model/\d+[\w-]*'
digest=lambda f,b:sha(b.replace(b'\r\n',b'\n') if f.endswith(CODE) else b)   # git may change line ends
def sh(*a,cwd=None,ok=True):
    r=subprocess.run(a,cwd=cwd,capture_output=True,text=True,encoding='utf-8',errors='replace',shell=a[0] in('npm','npx'))
    if ok and r.returncode:raise SystemExit(f'{" ".join(a)[:200]}\n{r.stdout[-1500:]}{r.stderr[-1500:]}')
    return r
DATA='''const u=p=>import(new URL(p,process.argv[1]).href);const{modelsMetaByBaseName:M}=await u("src/data/3Dmodels.ts"),{getModelMeta:g}=await u("src/i18n/data/models.ts");
const names=process.argv.slice(2);
console.log(JSON.stringify(Object.fromEntries((names.length?names:Object.keys(M)).map(n=>{let zh=null;try{zh=g(n,"zh")}catch(e){}return[n,{en:M[n]??null,zh}]}))))'''

class Release:
    def __init__(s,folder):
        s.dir=Path(folder).resolve();s.build=s.dir/'build';s.site=s.build/'site';s.r=json.loads((s.dir/'release.json').read_text(encoding='utf-8'));s.bad=[]
        s.text=(s.dir/'listing.md').read_text(encoding='utf-8');s.words=s.r.get('private_words',[])
        f=lambda k:(re.search(rf'\*\*{k}:\*\*[ \t]*(.*)',s.text) or [0,''])[1].strip()
        s.title,s.summary,s.tags=f('Title'),f('Summary'),f('Tags');s.body=s.text.split('**Description:**',1)[-1].strip()
    def no(s,where,what):s.bad.append((where,what))
    def need(s,ok,where,what):ok or s.no(where,what)
    def names(s):return s.r['site']['entries']
    def load(s,name):p=s.build/name;return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
    def store(s,name,d):(s.build/name).write_text(json.dumps(d,indent=1,ensure_ascii=False),encoding='utf-8')
    def data(s,site=None,names=None):
        site=site or s.site;r=sh('node','--input-type=module','-e',DATA,site.as_uri()+'/',*(s.names() if names is None else names),cwd=site);return json.loads(r.stdout)
    def others(s):
        """Entries of other models that this change touches."""
        with tempfile.TemporaryDirectory() as t:
            sh('git','archive','-o',f'{t}/a.tar','HEAD','src','package.json',cwd=s.site)
            with tarfile.open(f'{t}/a.tar') as a:a.extractall(t,filter='data')
            old=s.data(Path(t),[])
        now=s.data(names=[]);return sorted(n for n in {*old,*now}-set(s.names()) if old.get(n)!=now.get(n))
    def changed(s):
        out=sh('git','-c','core.quotepath=off','status','--porcelain','-uall',cwd=s.site).stdout.splitlines();return sorted(l[3:].strip('"') for l in out)
    def public(s):return {p.name:p for p in sorted(s.dir.iterdir()) if p.is_file() and p.name not in('release.json','listing.md') and not p.name.endswith('.report.json')}
    def english(s):
        d=s.data();return s.title+s.summary+s.body+''.join(str((v['en'] or {}).get(k,'')) for v in d.values() for k in('title','description','imageAlt'))
    def state(s):
        """Hashes of all that goes public: listing, files, order of the gallery, website change."""
        d={n:sha(p.read_bytes()) for n,p in s.public().items()};d['listing.md']=sha(s.text.encode());d['release.json']=sha(json.dumps(s.r,sort_keys=True).encode())
        for f in s.changed():p=s.site/f;d['site/'+f]=digest(f,p.read_bytes()) if p.exists() else 'deleted'
        d['site base']=sh('git','rev-parse','HEAD',cwd=s.site).stdout.strip();return d

    def check(s):
        import trimesh
        def shape(p):
            try:m=trimesh.load(p,file_type='stl');s.need(m.is_watertight,'files',f'{p.name} is not watertight');return [*sorted(m.extents),abs(m.volume)**(1/3)]
            except Exception as x:s.no('files',f'{p.name} cannot be read: {x}');return [0]*4
        r=s.r;pub=s.public();pics=re.findall(r'!\[(.*?)\]\((.*?)\)',s.body);inpage=[f for _,f in pics]
        def given(v,where):   # a value, or {"none": "reason"}
            if isinstance(v,dict) and 'none' in v:s.need(len(v['none'])>15,where,'"none" needs a reason');return None
            s.need(bool(v),where,'missing in release.json: give it, or {"none": "reason"}');return v or None
        for d in s.dir.iterdir():s.need(d.is_file() or d.name=='build','files',f'folder {d.name}: public files lie at the top, all else in build/')
        # files
        for z in [z for z in s.dir.parent.rglob('*.zip') if s.dir not in z.parents]:s.need(z.name in ' '.join(r.get('notes',[])),'files',f'{z.name} in the project may hold old files: leave it, and say in notes whether it matches what goes live')
        listed=set(r['files'])|set(r['gallery'])|set(inpage)
        for n in sorted(set(pub)-listed):s.no('files',f'{n} is in the public folder but nothing uses it; move it to build/')
        for n in sorted(listed-set(pub)):s.no('files',f'{n} is missing')
        for n,p in pub.items():
            s.need(re.fullmatch(r'[A-Za-z0-9._-]+',n),'files',f'{n}: English file names without spaces')
            for x in privacy.hits(n.encode(),s.words):s.no('privacy',f'file name {n}: {x[0]}')
            for x in privacy.scan(p,s.words):s.no('privacy',x)
        for x in privacy.hits(s.text.encode(),s.words):s.no('privacy',f'listing.md: {x[0]} "{x[1]}"')
        s.need(r['files'] and all(isinstance(c,int) for n,c in r['files'].items() if n.lower().endswith('.stl')),'files','say how many of each STL to print')
        part=r.get('sldprt',{}).get('file');s.need(not(part and 'none' in r['sldprt']),'sldprt','either "file" or "none", not both')
        for n in r['files']:s.need(n.lower().endswith('.stl') or n==part,'files',f'{n}: only STLs and the SLDPRT named under sldprt.file are uploaded')
        for n in {*r['gallery'],*inpage}:s.need(n.lower().endswith(tuple(privacy.PICTURES)),'files',f'{n} is no picture')
        L=s.load('ledger.json').get('printables');s.need(not L or r.get('printables') in(None,L),'files',f'two listings for this model: {L} in the ledger, {r.get("printables")} in release.json')
        for u in filter(None,(L,r.get('printables'))):s.need(re.fullmatch(LISTING,u) and not privacy.hits(u.encode(),s.words),'files',f'{u} is no public Printables address, or holds a private word')
        shapes={n:shape(p) for n,p in pub.items() if n.lower().endswith('.stl')};s.need(any(n in r['files'] for n in shapes),'files','at least one STL')
        s.need(r.get('preview_file') in r['files'] and str(r.get('preview_file')).lower().endswith('.stl'),'files','preview_file: the main visible part, for the 3D preview of Printables')
        # text
        s.need(s.title and s.tags,'text','Title and Tags are missing');s.need(0<len(s.summary)<=120,'text',f'the summary has {len(s.summary)} characters, 120 at most')
        words=len(re.findall(r'\w+',re.sub(r'!\[.*?\]\(.*?\)','',s.body)));s.need(words<=750,'text',f'{words} words; keep it under 750')
        for alt,f in pics:s.need(len(alt)>15,'pictures',f'{f} needs a real alt text')
        s.need(not re.search(r'\.(mp4|step|stp|scad|3mf)\b',s.text,re.I),'text','no MP4, STEP, OpenSCAD or 3MF')
        s.need(not re.search(r'<[a-z/!]',s.body,re.I),'text','no HTML in listing.md, only Markdown')
        s.need(re.search(r'\d ?mm\b',s.body),'text','sizes need their unit, mm')
        s.need(not re.search(CONFIG['printer_words'],s.text,re.I),'privacy','listing.md names a printer')
        s.need(not re.search(r'[\u3400-\u9fff]',s.text),'text','Chinese characters in the English listing')
        ai=bool(re.search(r'\bAI\b',s.body));s.need(ai==r['ai_assisted'],'text','release.json says ai_assisted '+str(r['ai_assisted'])+', the text says '+('it is' if ai else 'nothing'))
        s.need(r.get('ai_source'),'text','ai_source: where the project or ethan says who designed it')
        s.need(r['untested'],'text','untested: at least one sentence on what was not tested, in printing or in CAD')
        for t in r['untested']:s.need(t in s.body,'text',f'not in the description: "{t}"')
        s.need(s.load('humanized.json').get('sha')==sha(s.english().encode()),'text','run humanizer:humanizer on the English texts, then `release.py humanized`')
        # pictures
        cover=r['gallery'][0];s.need(not cover.lower().endswith('.gif'),'pictures','the cover must not be the GIF')
        for k in('sizes','print'):
            f=given(r['pictures'].get(k),'pictures: '+k)
            if f:s.need(f in inpage,'pictures',f'{f} is not in the description')
        # parametric part
        c=given(r.get('sldprt'),'sldprt')
        if c:
            # A model that ethan drew himself may have no variables. An AI-assisted one must have them.
            sized=bool(r['ai_assisted'] or c.get('inputs'));s.need(c.get('inputs') or not sized,'sldprt','an AI-assisted part needs variables: list them in inputs')
            p=pub.get(c['file']);rep=s.dir/(c['file']+'.report.json');q=json.loads(rep.read_text(encoding='utf-8')) if rep.exists() else {}
            if not p or q.get('sha256')!=sha(p.read_bytes()):s.no('sldprt','no report for exactly this file: run solidworks.py release')
            else:
                for x in q['problems']:s.no('sldprt',x)
                eq=' '.join(q['public']['equations']);saved={k:float(v) for k,v in re.findall(r'"([^"]+)"\s*=\s*([\d.]+)(?:mm)?(?= \[|\s*$)',eq)}
                full=lambda t:tuple(sorted({**saved,**{k.strip():float(v) for k,v in(x.split('=') for x in t.split(',') if '=' in x)}}.items()))
                good={full('' if z['size']=='as saved' else z['size']) for z in q['sizes'] if 'error' not in z};forms={json.dumps([[round(x,3) for x in b] for b in z['bodies'].values()]) for z in q['sizes'] if 'bodies' in z}
                s.need(min(len(good),len(forms))>=4 or not sized,'sldprt',f'{min(len(good),len(forms))-1} other sizes tested that change the shape; test 3 or more, the limits included')
                for n,h in q['stl_sha256'].items():
                    if n in pub:s.need(sha(pub[n].read_bytes())==h,'sldprt',f'{n} changed since it was compared with the part')
                for n in r['files']:s.need(not n.lower().endswith('.stl') or n in q['stl_sha256'] or n in c.get('not_in_part',{}),'sldprt',f'{n} was not compared with a body; compare it or explain it in not_in_part')
                for b in q['public']['bodies']:s.need(not re.match(r'(?i)ref|boss|cut|body|fillet|imported|split|mirror|实体|凸台|切除',b) or 'do not print' in b,'sldprt',f'body "{b}": name the part, or say "do not print"')
                for v in c.get('inputs',[]):
                    s.need(len({dict(g).get(v['name']) for g in good})>1,'sldprt',f'{v["name"]} was never changed in a test')
                    m=re.search(rf'"{re.escape(v["name"])}"\s*=\s*([\d.]+)',eq);s.need(m and abs(float(m[1])-v['model'])<1e-6,'sldprt',f'{v["name"]} is not {v["model"]} in the file')
                    s.need(f'`{v["name"]}`' in s.body or re.search(rf'\b{re.escape(v["name"])}\b',s.body),'sldprt',f'{v["name"]} is not explained');s.need(v['label']==v['model'] or v.get('why'),'sldprt',f'{v["name"]}: why does the label {v["label"]} still fit?')
                s.need(len(c.get('examples',[]))>=2 or not sized,'sldprt','two worked examples or more')
                for e in c.get('examples',[]):
                    s.need(full(e['size']) in good,'sldprt',f'example {e["size"]} was not rebuilt');s.need(e['text'] in s.body,'sldprt',f'not in the description: "{e["text"]}"')
            many=len(q.get('public',{}).get('bodies',{}))>1
            for w in('SolidWorks 2025','2027',*(('Equations','Ctrl+Q') if sized else ()),*(('Solid Bodies','Save As','triangle','Selected bodies','All bodies') if many else ()),*(('do not print',) if any('do not print' in b for b in q.get('public',{}).get('bodies',{})) else ())):s.need(w.lower() in s.body.lower(),'sldprt',f'the description does not mention "{w}"')
        elif r['ai_assisted']:s.need(len(r['sldprt']['none'])>60,'sldprt','an AI-assisted model needs a parametric part; explain in the preview why there is none and what you tried')
        # website
        d=s.data();allowed=('public/3Dmodels/','src/data/3Dmodels.ts','src/i18n/data/models.ts','tests/');ch=s.changed();other=r['site'].get('other_files',{})
        def uses(n,v):return {'public/3Dmodels/'+x for x in(n+'.STL',n+'.stl',n+'.SLDPRT')}|{'public/3Dmodels/'+str(x) for x in[(v['en'] or {}).get('image'),*(q.get(k) for q in (v['en'] or {}).get('parts',[]) for k in('file','mesh'))] if x}
        mine=set().union(*(uses(n,v) for n,v in d.items()))
        for f in ch:
            for x in privacy.hits(f.encode(),s.words):s.no('privacy',f'site file name {f}: {x}')
            s.need(f.startswith('public/') or f.endswith(CODE),'site',f'{f}: this kind of file has no place in the repository')
            s.need(f.startswith(allowed) or f in other,'site',f'{f} changed; name it in site.other_files with a reason that ethan will read')
            if f.startswith('public/') and (s.site/f).exists():
                for x in privacy.scan(s.site/f,s.words):s.no('privacy','site '+x)
            elif (s.site/f).exists() and f.endswith(CODE):   # the repository is public, so tests and code count as well
                try:(s.site/f).read_text(encoding='utf-8')
                except UnicodeDecodeError:s.no('privacy',f'site {f} is not UTF-8 text');continue
                new=sh('git','diff','--text','HEAD','--',f,cwd=s.site).stdout or ''.join('+'+l+'\n' for l in (s.site/f).read_text(encoding='utf-8').splitlines())
                for x in privacy.hits('\n'.join(l[1:] for l in new.splitlines() if l[0]=='+' and l[:3]!='+++').encode(),s.words):s.no('privacy',f'site {f}: {x}')
            if f.startswith('public/3Dmodels/'):s.need(f in mine or f in other,'site',f'{f} belongs to none of the entries; undo it, or name it in site.other_files')
        for n,v in s.data(names=[]).items():
            hit=sorted(uses(n,v)&set(ch)) if n not in d else [];s.need(not hit or n in other,'site',f'{n} is another model that uses {hit}: give yours a new file name, or run motion.py on that entry, look at it, and name it in site.other_files')
        for n in s.others():s.need(n in other,'site',f'the entry of another model changed: {n}; undo it, or name it in site.other_files')
        for x in privacy.hits(r['site']['commit'].encode(),s.words):s.no('privacy',f'site.commit: {x}')
        s.need(ch or r['site'].get('unchanged'),'site','nothing changed on the site')
        num=lambda t:sorted(set(re.findall(r'\d+(?:\.\d+)?',t or '')))
        for n,v in d.items():
            en,zh=v['en'],v['zh']
            if not en or not zh:s.no('site',f'{n}: the {"English" if not en else "Chinese"} entry is missing');continue
            for k in('description','imageAlt'):
                a,b=num(en.get(k)),num(zh.get(k));s.need(a==b,'site',f'{n} {k}: numbers differ, en {a} zh {b}')
            own={l['url'] for l in en.get('modelLinks',[]) if 'printables.com' in l['url']};s.need(own=={L or r.get('printables') or PENDING} or L and own=={PENDING},'site',f'{n}: the Printables link must be {L or r.get("printables") or PENDING}, not {sorted(own)}')
            s.need(not re.search(CONFIG['printer_words'],json.dumps(v),re.I),'privacy',f'site text {n} names a printer')
            for x in privacy.hits(json.dumps(v,ensure_ascii=False).encode(),s.words):s.no('privacy',f'site text {n}: {x}')
            s.need(ai or not re.search(r'\bAI\b',en['description']) and 'AI' not in zh['description'],'site',f'{n}: calls his own model AI-assisted')
            s.need(not ai or 'parts' not in en and len(s.names())>1 or 'AI' in en['description'] and 'AI' in zh['description'],'site',f'{n}: say AI in both languages')
        for n,v in s.data(names=[]).items():s.need(n in d or PENDING not in json.dumps(v),'site',f'{n} belongs to another model, but holds {PENDING}; it would get the address of this one')
        if not c:
            for n in s.names():s.need(not (s.site/f'public/3Dmodels/{n}.SLDPRT').exists(),'site',f'{n}.SLDPRT is on the site, but release.json says that there is none')
        if c:s.need(c['file'] in pub and (s.site/f'public/3Dmodels/{s.names()[0]}.SLDPRT').exists() and {sha(p.read_bytes()) for n in s.names() if (p:=s.site/f'public/3Dmodels/{n}.SLDPRT').exists()}=={sha(pub[c['file']].read_bytes())},'site','the site must offer the same SLDPRT as Printables')
        # An STL on the site is one of the published ones, moved to its middle and perhaps turned.
        import solidworks
        shows=r['site'].get('stl',{})
        for n in s.names():
            found=[*(s.site/'public/3Dmodels').glob(n+'.[sS][tT][lL]')];s.need(found or (d[n]['en'] or {}).get('parts'),'site',f'{n}: no STL of that name on the site')
            for p in found:
                if n in r['site'].get('not_printed',{}):continue
                q=pub.get(shows.get(n));s.need(q and max(abs(a-b) for a,b in zip(shape(p),shapes[q.name]))<.1 and solidworks.off(p,q)<solidworks.SAME,'site',f'{p.name} is not the published STL {shows.get(n)}: copy the right one, and say in site.stl which file this entry shows')
        for n in shapes:s.need(n in shows.values() or n in r['site'].get('not_shown',{}),'site',f'{n} is printed but not on the site; add it, or name it in site.not_shown')
        # assembly
        a=given(r.get('assembly'),'assembly')
        if a:
            import motion
            m=motion.check(s.site,a['site'],a.get('allow',[]))
            for q in m['overlaps']:s.need(q['ok'],'assembly',f'{q["parts"]} overlap by {q["mm3"]} mm3 at step {q["step"]}')
            s.need(m['moving'],'assembly','nothing moves')
            s.need(a['gif'] in inpage and a['steps'] in inpage and inpage.index(a['gif'])<inpage.index(a['steps']),'assembly','the GIF belongs in the description, above the picture of the steps')
            s.need(a['gif'] in r['gallery'],'assembly','the GIF belongs in the gallery too')
            s.need(s.load('gif.json')=={'gif':sha(pub[a['gif']].read_bytes()),'motion':s.motion(m)} if a['gif'] in pub else False,'assembly','the GIF does not show this motion: make it again with `release.py gif`')
        t=s.load('site-test.json');s.need(t.get('state')==s.site_state(),'site','run `release.py test` on this state of the site')
        for x in t.get('failed',[]):s.no('site','failed: '+x)
        return s.bad
    def site_state(s):return sha(json.dumps({k:v for k,v in s.state().items() if k.startswith('site')}).encode())

    def test(s):
        """The site's own tests and build. Tests that fail without the change too are named in config.json."""
        with __import__('concurrent.futures').futures.ThreadPoolExecutor() as ex:
            t,b=ex.submit(sh,'npm','test',cwd=s.site,ok=False),ex.submit(sh,'npm','run','build',cwd=s.site,ok=False);t,b=t.result(),b.result()
        out=re.sub(r'\x1b\[[0-9;]*m','',t.stdout+t.stderr);s.need(re.search(r'tests [1-9]\d',out),'site','the tests did not run')
        bad=sorted({m.strip() for m in re.findall(r'^\s*(?:✖|not ok \d+ -) (.*?)(?: \([\d.]+ms\))?$',out,re.M)}-{'failing tests:'}-set(CONFIG['known_test_failures']))
        n=re.findall(r'\bfail (\d+)',out);n=[0,sum(map(int,n))] if n else None;known=len(set(CONFIG['known_test_failures'])&{re.sub(r' \([\d.]+ms\)$','',m.strip()) for m in re.findall(r'^\s*(?:✖|not ok \d+ -) (.*)$',out,re.M)})
        if not n or int(n[1])>len(bad)+known or (t.returncode!=0)!=(int(n[1])>0) or t.returncode not in(0,1):bad.append('npm test ended in a way that this script cannot read: '+out[-300:])
        if b.returncode:bad.append('build: '+(b.stdout+b.stderr)[-400:])
        s.store('site-test.json',{'state':s.site_state(),'failed':bad+[x[1] for x in s.bad]});print('site tests and build:',bad or 'ok');return bool(bad)
    def serve(s):
        port=4400+sum(map(ord,str(s.dir)))%500;p=subprocess.Popen(['node',str(s.site/'node_modules/astro/bin/astro.mjs'),'preview','--port',str(port)],cwd=s.site,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:urllib.request.urlopen(f'http://localhost:{port}/project/3d-models/',timeout=2);return p,f'http://localhost:{port}'
            except OSError:time.sleep(.5)
        p.kill();raise SystemExit('the site preview did not start')
    def motion(s,m):return sha(json.dumps([m['parts'],m['files'],s.data()[s.r['assembly']['site']]['en'].get('turn')]).encode()+(s.site/'src/components/three/motion.ts').read_bytes())
    def gif(s):
        import motion
        a=s.r['assembly']
        if not re.fullmatch(r'[\w-]+\.gif',a['gif']):raise SystemExit('assembly.gif is a file name like assembly.gif, without a folder')
        with tempfile.TemporaryDirectory() as t:
            p,url=s.serve()
            try:sh('node',str(HERE/'gif.mjs'),str(s.site),url,a['site'],f'{t}/frames')
            finally:p.terminate()
            print(sh('uv','run','-q','--with','numpy','--with','pillow','python',str(HERE/'gif.py'),f'{t}/frames',str(s.dir/a['gif'])).stdout)
        m=motion.check(s.site,a['site'],a.get('allow',[]));s.store('gif.json',{'gif':sha((s.dir/a['gif']).read_bytes()),'motion':s.motion(m)})

    def preview(s):
        if s.check():return report(s)
        import markdown
        before=s.state()
        (s.build/'approval.json').unlink(missing_ok=True)   # a new preview needs a new yes
        from PIL import Image
        shots=s.build/'shots';p,url=s.serve()
        try:print(sh('node',str(HERE/'pages.mjs'),str(s.site),url,str(shots),*s.names()).stdout)
        finally:p.terminate()
        def img(p,w=1400):
            b=Path(p).read_bytes();kind='gif' if p.suffix=='.gif' else 'jpeg'
            if kind!='gif':
                im=Image.open(io.BytesIO(b)).convert('RGB');im.thumbnail((w,3*w));f=io.BytesIO();im.save(f,'JPEG',quality=85);b=f.getvalue()
            return f'data:image/{kind};base64,'+base64.b64encode(b).decode()
        e=html.escape;pub=s.public();desc=markdown.markdown(s.body);whole=desc
        for n in set(re.findall(r'src="([^"]+)"',desc)):whole=whole.replace(f'src="{n}"',f'src="data:image/{n.rsplit(".",1)[1].replace("jpg","jpeg")};base64,{base64.b64encode(pub[n].read_bytes()).decode()}"')
        (s.build/'description.html').write_text(whole,encoding='utf-8')   # to paste into Printables
        for n in set(re.findall(r'src="([^"]+)"',desc)):desc=desc.replace(f'src="{n}"',f'src="{img(pub[n])}"')
        r=s.r;c=r['sldprt'];none=lambda k,v:f'<li>{k}：{e(v["none"])}</li>' if isinstance(v,dict) and 'none' in v else ''
        notes=[none('没有参数化 SLDPRT',c),none('没有装配动画',r['assembly']),*(none({'sizes':'没有尺寸图','print':'没有打印摆放图'}[k],v) for k,v in r['pictures'].items()),*(f'<li>没有实测：{e(t)}</li>' for t in r['untested'])]
        notes+=[f'<li>设计来源：{e(r["ai_source"])}</li>']+[f'<li>图上写 {v["name"]} {v["label"]}，文件里是 {v["model"]}：{e(v["why"])}</li>' for v in c.get('inputs',[]) if v['label']!=v['model']]
        notes+=[f'<li>动画里允许的重叠：{e(x)}</li>' for x in (r['assembly'].get('allow',[]) if 'none' not in r['assembly'] else [])]
        notes+=[f'<li>网站条目 {e(k)} 用的是文件 {e(v)}</li>' for k,v in r['site'].get('stl',{}).items()]
        notes+=[f'<li>网站还改了 {e(k)}：{e(v)}</li>' for k,v in r['site'].get('other_files',{}).items()]+[f'<li>{e(x)}</li>' for x in r.get('notes',[])]
        rows=''.join(f'<tr><td>{e(n)}<td>{"打印 %d 件"%k if isinstance(k,int) else "SolidWorks 源文件"}{"，3D 预览默认显示" if n==r["preview_file"] else ""}<td>{pub[n].stat().st_size/1e6:.2f} MB' for n,k in r['files'].items())
        live=s.listing()
        (s.build/'preview.html').write_text(f'''<!doctype html><html lang=zh><meta charset=utf-8><meta http-equiv=Content-Security-Policy content="default-src 'none'; img-src data:; style-src 'unsafe-inline'"><meta name=viewport content="width=device-width"><title>预览：{e(s.title)}</title>
<style>body{{margin:0;overflow-wrap:anywhere;background:#eef1f2;font:17px/1.5 "Segoe UI","Microsoft YaHei",sans-serif;color:#2b3f4a}}section{{max-width:892px;margin:24px auto;padding:20px 36px;background:#fff;border-radius:8px}}img{{max-width:100%;display:block;border-radius:4px;margin:0 0 12px}}.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:10px}}td{{padding:4px 18px 4px 0}}code{{background:#808080;color:#fff;padding:1px 5px;border-radius:3px}}@media(max-width:600px){{section{{padding:14px}}}}</style>
<section><h1>发布预览</h1><p>同意后会{"更新现有页面 "+e(live) if live else "在 Printables 新建页面"}，推送网站中英文条目，同步树莓派，上线检查通过后删除这份预览。现在什么都没有公开。</p><ul>{"".join(notes)}</ul></section>
<section><h1>Printables</h1><h2>{e(s.title)}</h2><p><i>{e(s.summary)}</i></p><p>Tags: {e(s.tags)} · {e(r["license"])}{" · AI-assisted" if r["ai_assisted"] else ""}</p><h3>图库顺序（第一张是封面）</h3><div class=g>{"".join(f"<div><img src='{img(pub[n],700)}'>{i+1}. {e(n)}</div>" for i,n in enumerate(r["gallery"]))}</div><h3>文件</h3><table>{rows}</table></section>
<section>{desc}</section>
<section><h1>网站</h1>{"".join(f"<h3>{e(q.stem)}</h3><img src='{img(q)}'>" for q in sorted(shots.glob("*.png")))}</section>''',encoding='utf-8')
        if s.state()!=before:raise SystemExit('something changed while the preview was made: another program is writing here; make it again')
        s.store('preview.json',s.shown());print('preview:',s.build/'preview.html');return 0
    def approve(s,said):
        # Only words that say yes, and nothing else. Anything more is a question, a wish or a condition: ask him again.
        yes=r"可以|同意|发布|发吧|上线吧|好的?|行|没问题|\b(?:yes|ok|okay|approved|go ahead|publish)\b";also=r"[\s,.!~，。！、～👍]|不错|很好|挺好|看起来|看着|预览(?=没问题|不错|很好|看起来|看着)|这样|这版|这一版|直接|全部|都|就|那|了|的|吧|公开|上线|谢谢|辛苦|\b(?:it|all|this|please|looks|good|great|thanks|thank you)\b"
        if '预览' in said and not re.search('同意|发布|发吧|上线',said) or not re.search(yes,said,re.I) or not re.fullmatch(f'(?:{yes}|{also})+',said,re.I):raise SystemExit('that is no plain yes to everything: quote his whole message; if it holds a question, a wish or a condition, deal with that and ask again')
        now=s.shown()
        if s.load('preview.json')!=now:raise SystemExit('something changed after the preview: make a new one and ask again')
        if s.check():return report(s)
        if s.shown()!=now:raise SystemExit('something changed during the check: another program is writing here; make a new preview')
        s.store('approval.json',{'said':said,'at':time.strftime('%F %T'),'state':now})
        s.store('ledger.json',{k:v for k,v in s.load('ledger.json').items() if k in('printables','started')});print('approved')   # a new yes starts a new push
    def listing(s):return s.load('ledger.json').get('printables') or s.r.get('printables')
    def shown(s):   # what he saw: the files, the preview, the text to paste, and which listing it goes to
        L=s.load('ledger.json');new=L.get('for') and L['for']==s.load('approval.json').get('at')   # a listing made under this yes
        return {**s.state(),'listing':None if new else s.listing(),**{n:sha((s.build/n).read_bytes()) for n in('preview.html','description.html') if (s.build/n).exists()}}
    def guard(s):
        a=s.load('approval.json').get('state')
        if not a:raise SystemExit('NOT APPROVED: show ethan build/preview.html and wait for his yes')
        now=s.shown();diff=[k for k in {*a,*now} if a.get(k)!=now.get(k)]
        if diff:raise SystemExit(f'NOT APPROVED: changed since his yes: {sorted(diff)}')
        old=s.listing();L=s.load('ledger.json')
        print('approved, unchanged.',f'Update {old}' if old else 'An upload was started before: look for a draft or a finished listing among his models first' if L.get('started') else 'He approved a NEW page. If his models hold this one already, stop: put its address into release.json and show a new preview')
        if not old:s.note(started=True)
        return 0
    def note(s,**k):s.store('ledger.json',{**s.load('ledger.json'),**k})
    def live(s,url):
        s.guard();s.need(re.fullmatch(LISTING,url) and not privacy.hits(url.encode(),s.words),'live','not a public Printables address, or a private word in it')
        old=s.listing();s.need(old in(None,url),'live',f'this model already has the listing {old}')
        if s.bad:return report(s)
        if not old:s.note(printables=url,**{'for':s.load('approval.json')['at']})
        print('noted')
    def verify(s,c,url):
        """The commit holds what ethan approved, file by file. Only the Printables address may be filled in."""
        a=s.load('approval.json').get('state') or {};git=lambda *x:sh('git','-c','core.quotepath=off',*x,cwd=s.site).stdout
        want={k[5:]:v for k,v in a.items() if k.startswith('site/')};got={}
        for f in git('diff','--name-only','--no-renames',c+'~1',c).splitlines():
            b=subprocess.run(['git','show',f'{c}:{f}'],cwd=s.site,capture_output=True);t=b.stdout.replace(url.encode(),PENDING.encode()) if f.endswith('3Dmodels.ts') and want.get(f)!=digest(f,b.stdout) else b.stdout
            got[f]='deleted' if b.returncode else digest(f,t)
        if not want or got!=want or git('rev-parse',c+'~1').strip()!=a.get('site base') or git('log','-1','--format=%s',c).strip()!=s.r['site']['commit']:
            raise SystemExit(f'NOT APPROVED: the commit is not what he saw: {sorted(k for k in {*want,*got} if want.get(k)!=got.get(k)) or "base or message"}')
    def push(s):
        L=s.load('ledger.json');url=s.listing()
        if not s.load('approval.json').get('state'):s.guard()
        if not L.get('commit'):   # else go on with the commit that this yes made; verify looks at it again
            s.guard();mine=s.changed()
            if not url:raise SystemExit('publish on Printables first, then `release.py live <url>`')
            sh('git','fetch','origin','main',cwd=s.site)
            if sh('git','rev-parse','origin/main',cwd=s.site).stdout!=sh('git','rev-parse','HEAD',cwd=s.site).stdout:raise SystemExit('the site moved on since the preview: bring the change on to origin/main, and show a new preview')
            p=s.site/'src/data/3Dmodels.ts';t=p.read_bytes();p.write_bytes(t.replace(PENDING.encode(),url.encode()))   # the one change that ethan has not seen
            if s.test() or s.bad:p.write_bytes(t);raise SystemExit('tests fail, nothing pushed')
            who=sh('git','log','-1','--format=%an%n%ae',cwd=s.site).stdout.split('\n')
            sh('git','reset','-q',cwd=s.site);sh('git','add','-A','--',*mine,cwd=s.site);sh('git','-c',f'user.name={who[0]}','-c',f'user.email={who[1]}','commit','-qm',s.r['site']['commit'],cwd=s.site)
            c=sh('git','rev-parse','HEAD',cwd=s.site).stdout.strip()
            try:s.verify(c,url)
            except SystemExit:sh('git','reset','-q','--soft','HEAD~1',cwd=s.site);raise
            s.note(commit=c)
        L=s.load('ledger.json');s.verify(L['commit'],url);sh('git','push','origin',L['commit']+':main',cwd=s.site);print('pushed',L['commit'][:7])
        files=[f for f in sh('git','-c','core.quotepath=off','diff','--name-only','--diff-filter=d',L['commit']+'~1',L['commit'],cwd=s.site).stdout.splitlines() if f.startswith('public/')]
        d=s.data();texts=[(CONFIG['site_page'][l],v[l]['description']) for v in d.values() for l in('en','zh')]+[(CONFIG['site_page']['en'],url)]
        new={q:re.findall(r'props="[^"]*"',(s.site/'dist'/q.lstrip('/')/'index.html').read_text(encoding='utf-8')) for q in CONFIG['site_page'].values()}   # positions and motion too
        for _ in range(60):
            raw={q:online(q.lstrip('/')).decode('utf-8','replace') for q in new};page={q:html.unescape(t).replace('\\"','"') for q,t in raw.items()}
            late=[f'the page {q} still shows the old data' for q,t in new.items() if any(x not in raw[q] for x in t)]+[f for f in files if sha(online(f[7:]))!=sha((s.site/f).read_bytes())]+[t[:40] for q,t in texts if t not in page[q]]
            if not late:break
            time.sleep(10)
        else:raise SystemExit(f'not live after 10 minutes: {late}')
        print(len(files),'files live');pi=CONFIG['pi'];g=f"git -c safe.directory={pi['dir']} -C {pi['dir']}"
        # Only ethan's own root session can write there. It never needs a password from here.
        cmd=f'''G="{g}"; D="$($G status --porcelain)" || {{ echo NO STATUS; exit 5; }}; [ -z "$D" ] || {{ echo DIRTY; $G status --short | head; exit 3; }}
[ "$(tmux display -p -t {pi['tmux']} '#{{pane_current_command}}')" = bash ] || {{ echo NO SESSION; exit 4; }}
tmux send-keys -t {pi['tmux']} "clear; {g} fetch origin main && {g} merge --ff-only {L['commit']}; echo PULL_EXIT=\\$?" Enter
for i in $(seq 40); do sleep 1; tmux capture-pane -p -t {pi['tmux']} | grep -q "PULL_EXIT=[0-9]" && break; done; $G rev-parse HEAD; $G status --porcelain | head'''
        r=sh('ssh','-o','BatchMode=yes','-o','ConnectTimeout=15',pi['host'],cmd,ok=False);s.need(r.returncode==0 and r.stdout.strip()==L['commit'],'pi',f'not on {L["commit"][:7]}: {r.stdout} {r.stderr}')
        sh('git','fetch','origin','main',cwd=s.site);s.need(sh('git','rev-parse','origin/main',cwd=s.site).stdout.strip()==L['commit'],'pi','someone pushed to the site after this: the live site is further than the Raspberry Pi, tell ethan')
        if s.bad:return report(s)
        print('Raspberry Pi on',L['commit'][:7]);print(sh('node',str(HERE/'pages.mjs'),str(s.site),CONFIG['site_url'],str(s.build/'live'),*s.names()).stdout);s.note(site='live',pi=L['commit'])
        print('now look at build/live/*.png in both languages and at the Printables page')

def online(path):
    try:return urllib.request.urlopen(urllib.request.Request(f'{CONFIG["site_url"]}/{path}?{time.time():.0f}',headers={'User-Agent':'curl/8'}),timeout=60).read()
    except OSError:return b''
def report(s):
    for w,x in s.bad:print(f'[{w}] {x}')
    print(len(s.bad),'problems' if s.bad else 'problems, ready');return bool(s.bad)
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');do,folder,*a=sys.argv[1:];s=Release(folder)
    if do=='check':s.check();sys.exit(report(s))
    if do=='humanized':s.store('humanized.json',{'sha':sha(s.english().encode())});sys.exit()
    sys.exit({'test':s.test,'gif':s.gif,'preview':s.preview,'approve':s.approve,'guard':s.guard,'live':s.live,'site':s.push}[do](*a))
