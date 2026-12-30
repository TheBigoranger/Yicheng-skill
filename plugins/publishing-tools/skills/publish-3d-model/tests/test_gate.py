"""Plants every past mistake in a good release and expects the gate to name it.
  uv run <same packages as release.py> python tests/test_gate.py <good release>/Printables      (a copy: files are changed and put back)"""
import json,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parents[1]/'scripts'))
import release,privacy,trimesh
from PIL import Image
# The same file and the same motion give the same answer, so each is worked out once. This only saves time here.
import hashlib,motion
seen={};scan0,check0=privacy.scan,motion.check
def scan(p,w=()):
    k=(Path(p).name,hashlib.sha256(Path(p).read_bytes()).digest(),tuple(w));seen.setdefault(k,None);seen[k]=scan0(p,w) if seen[k] is None else seen[k];return seen[k]
def check(site,name,allow=()):
    k=(EN.read_text(encoding='utf-8'),tuple(allow));seen.setdefault(k,None);seen[k]=check0(site,name,allow) if seen[k] is None else seen[k];return seen[k]
privacy.scan,motion.check=scan,check
import solidworks;off0=solidworks.off
def off(a,b):
    k=(Path(a).read_bytes(),Path(b).read_bytes())
    if k not in seen:seen[k]=off0(a,b)
    return seen[k]
solidworks.off=off
def once(f):
    def g(s,*a,**k):
        key=(f.__name__,EN.read_bytes(),ZH.read_bytes(),str(s.names()),str(a),str(k))
        if key not in seen:seen[key]=f(s,*a,**k)
        return seen[key]
    return g
release.Release.data,release.Release.others=once(release.Release.data),once(release.Release.others)
import atexit
D=Path(sys.argv[1]).resolve();S=D/'build/site';J=D/'release.json';L=D/'listing.md';EN=S/'src/data/3Dmodels.ts';ZH=S/'src/i18n/data/models.ts'
# This test calls the publishing commands, so nothing here may reach the network.
real=release.sh
def sh(*a,**k):
    if a[0]=='ssh' or a[0]=='git' and {'push','fetch'}&set(a):raise SystemExit('the test tried to publish: '+' '.join(a)[:80])
    return real(*a,**k)
release.sh=sh
if real('git','remote',cwd=S).stdout.strip():sys.exit('use a copy of the release whose site has no remote')
def problems():return '\n'.join(f'[{a}] {b}' for a,b in release.Release(D).check())
r=json.loads(J.read_text(encoding='utf-8'));asm=r['assembly']['site'];main=r['site']['entries'];fails=[];count=0
def plant(name,expect,edits):
    """edits: {path: new bytes, None to delete, or a function of the text}"""
    global count
    old={p:p.read_bytes() if p.exists() else None for p in edits}
    try:
        for p,e in edits.items():
            p.parent.mkdir(parents=True,exist_ok=True)
            if e is None:p.unlink();continue
            if callable(e):t=old[p].decode('utf-8');n=e(t);assert n!=t,f'{name}: nothing planted';e=n.encode('utf-8')
            p.write_bytes(e)
        try:out=problems()
        except SystemExit as x:out=str(x)
        ok=bool(re.search(expect,out));count+=1;print('caught' if ok else 'MISSED',name)
        if not ok:fails.append((name,out))
    finally:
        for p,b in old.items():
            if b is None:
                p.unlink(missing_ok=True)
                if p.parent.name=='upload':p.parent.rmdir()
            else:p.write_bytes(b)
def js(f):
    def g(t):d=json.loads(t);f(d);return json.dumps(d)
    return g
base=problems();assert not base,'the release is not good to start with:\n'+base
part=D/r['sldprt']['file'];stl=D/next(iter(r['files']));gif=r['assembly']['gif'];steps=r['assembly']['steps']
def pic(**k):
    import io;f=io.BytesIO();im=Image.new('RGB',(9,9));e=im.getexif();e[0x013B]=k['artist'];im.save(f,'JPEG',exif=e);return f.getvalue()
def packed(t):import zlib;c=zlib.compressobj(9,8,-15);return part.read_bytes()+c.compress(t)+c.flush()
plant('1 user name in a compressed stream',r'\[privacy\].*stream at \d+\): '+privacy.CONFIG['private_words'][0],{part:packed(b'saved by '+privacy.CONFIG['private_words'][0].encode('utf-16-le')+bytes(range(90)))})
plant('2 printer address in a compressed stream',r'\[privacy\].*stream at \d+\): network address',{part:packed(b'host 10.0.0.37:80 '+bytes(range(90)))})
plant('1 local path in a compressed stream',r'\[privacy\].*stream at \d+\): absolute path',{part:packed('E:\\项目\\夹子.SLDPRT'.encode('utf-16-le')+bytes(range(90)))})
plant('2 photo metadata',r'\[privacy\].*metadata',{D/r['gallery'][0]:pic(artist='someone')})
plant('2 slicer project',r'3mf does not go public',{D/'x.3mf':b'PK'})
plant('3 private name in a site file',r'\[privacy\] site',{S/'public/3Dmodels'/(main[1]+'.STL'):(S/'public/3Dmodels'/(main[1]+'.STL')).read_bytes()+b' ethan '})
plant('4 straight way through',r'\[assembly\].*overlap',{EN:lambda t:re.sub(r'(file: "F401Case_Board.STL".*?explode: )\[0, 0, 22\]',r'\1[60, 0, 0]',t)})
plant('8 no print picture',r'pictures: print',{J:js(lambda d:d['pictures'].pop('print'))})
plant('8 picture not in the text',r'is not in the description',{L:lambda t:t.replace('print.jpg','measure.jpg')})
plant('10 example gone',r'not in the description',{L:lambda t:t.replace(r['sldprt']['examples'][0]['text'],'')})
plant('10 example never rebuilt',r'was not rebuilt',{J:js(lambda d:d['sldprt']['examples'][0].update(size='BoardL=99'))})
plant('11 label without a reason',r'still fit',{J:js(lambda d:d['sldprt']['inputs'][1].pop('why'))})
plant('12 no parametric part',r'\[sldprt\]',{J:js(lambda d:d.update(sldprt={'none':'there is no source here'}))})
plant('12 STEP offered',r'no MP4, STEP',{L:lambda t:t+'\nSee case.step'})
plant('13 part changed after its test',r'no report for exactly this file',{part:part.read_bytes()+b'\0'})
plant('15 no word on Selected bodies',r'Selected bodies',{L:lambda t:t.replace('Selected bodies','the part')})
plant('16 GIF below the steps',r'above the picture of the steps',{L:lambda t:t.replace(gif,'#').replace(steps,gif).replace('#',steps)})
plant('16 GIF not in the gallery',r'belongs in the gallery',{J:js(lambda d:d['gallery'].remove(gif))})
plant('16 GIF of an older motion',r'does not show this motion',{EN:lambda t:t.replace('explode: [0, 0, 22]','explode: [0, 0, 24]')})
plant('18 edit after the humanizer',r'humanizer',{L:lambda t:t.replace('This case holds','This robust case holds')})
plant('20 untested not said',r'not in the description',{L:lambda t:t.replace(r['untested'][0],'')})
plant('22 no Chinese entry',r'Chinese entry is missing',{ZH:lambda t:t.replace(f'  {main[1]}: {{','  Other_Thing: {')})
plant('22 other numbers in Chinese',r'numbers differ',{ZH:lambda t:t.replace('62 x 33 x 21.6','62 x 33 x 26.1')})
plant('25 his own model called AI-assisted',r'ai_assisted',{J:js(lambda d:d.update(ai_assisted=False))})
plant('26 STL is not the part',r'changed since it was compared',{stl:(D/list(r['files'])[1]).read_bytes()})
plant('27 no 3D preview file',r'preview_file',{J:js(lambda d:d.pop('preview_file'))})
plant('30 old part on the site',r'same SLDPRT',{S/'public/3Dmodels'/(asm+'.SLDPRT'):part.read_bytes()[:-9]})
plant('34 GIF as the cover',r'cover must not be the GIF',{J:js(lambda d:d['gallery'].reverse())})
plant('long summary',r'120 at most',{L:lambda t:t.replace('**Summary:** ','**Summary:** '+'very '*30)})
plant('Chinese file name',r'English file names',{D/'上盖.stl':stl.read_bytes()})
plant('viewer changed in silence',r'CadViewer.tsx changed',{J:js(lambda d:d['site'].pop('other_files',0)) if r['site'].get('other_files') else J})
plant('2 printer named in the text',r'listing.md: flashforge',{L:lambda t:t+'\nPrinted on a Flashforge.'})
plant('3 name in the commit message',r'site.commit',{J:js(lambda d:d['site'].update(commit='Add the case of Ethan'))})
plant('3 name in a test of the site',r'\[privacy\] site tests/',{S/'tests/new.test.mjs':b'// D:\\\\Work\\\\ethan\\\\case.SLDPRT\n'})
plant('21 text of another model changed',r'entry of another model changed: snowboard',{EN:lambda t:t.replace('holds a snowboard on','grips a snowboard on')})
plant('21 file of another model changed',r'belongs to none',{S/'public/3Dmodels/TM_FrontPlate.STL':stl.read_bytes()})
plant('3 slicer project hidden in the tests',r'no place in the repository',{S/'tests/plate.3mf':b'x'})
plant('12 no STL at all',r'at least one STL',{J:js(lambda d:d.update(files={r['sldprt']['file']:None},preview_file=r['sldprt']['file']))})
plant('30 old STL on the site',r'not the published STL',{S/'public/3Dmodels'/(main[1]+'.STL'):trimesh.creation.box((9,8,7)).export(file_type='stl')})
rep=D/(r['sldprt']['file']+'.report.json')
def one_size(d):
    v=d['sizes'][1]['size'];k,n=v.split(',')[0].split('=');d['sizes'][1:]=[{**d['sizes'][1],'size':v.replace(f'{k}={n}',f'{k}={n}{z}')} for z in('.0','.00','.000')]
plant('13 one size written three ways',r'1 other sizes tested',{rep:js(one_size)})
plant('public file in a folder',r'public files lie at the top',{D/'upload/x.stl':stl.read_bytes()})
plant('12 a second SLDPRT without a report',r'only STLs and the SLDPRT',{D/'extra.SLDPRT':part.read_bytes(),J:js(lambda d:d['files'].update({'extra.SLDPRT':None}))})
plant('2 printer by its short name',r'names a printer',{L:lambda t:t+'\nPrinted on an AD5M.'})
plant('2 HTML that loads something',r'no HTML',{L:lambda t:t+"\n<img src='https://example.com/a.png'>"})
plant('28 no unit',r'need their unit',{L:lambda t:re.sub(r'(\d) ?mm\b',r'\1',t)})
plant('15 no word on All bodies',r'All bodies',{L:lambda t:t.replace('All bodies','the other choice')})
plant('3 name in a file that is not UTF-8',r'not UTF-8',{S/'tests/new.json':'{"a":"ethan"}'.encode('utf-16')})
def moved():m=trimesh.load(S/'public/3Dmodels'/(main[1]+'.STL'));v=m.vertices.copy();k=(abs(v-m.bounds.mean(0))<m.extents*.35).all(1);v[k]+=(1.5,0,0);m.vertices=v;return m.export(file_type='stl')
plant('30 same box, other shape on the site',r'not the published STL',{S/'public/3Dmodels'/(main[1]+'.STL'):moved()})
plant('30 no STL on the site',r'no STL of that name',{S/'public/3Dmodels'/(main[1]+'.STL'):None})
plant('13 sizes that change nothing',r'0 other sizes tested',{rep:js(lambda d:[z.update(bodies=d['sizes'][0]['bodies']) for z in d['sizes']])})
plant('16 GIF made with another turn',r'does not show this motion',{EN:lambda t:re.sub(r'(name: "'+asm+r'",[\s\S]*?turn: \[)-0\.7',r'\g<1>0.7',t,count=1)})
plant('3 private word in the known address',r'no public Printables address',{J:js(lambda d:d.update(printables='https://www.printables.com/model/123-ethan'))})
plant('32 link to another listing',r'the Printables link must be',{J:js(lambda d:d.update(printables='https://www.printables.com/model/456'))})
plant('32 another entry waits for an address',r'belongs to another model, but holds',{EN:lambda t:re.sub(r'https://www\.printables\.com/model/(?!PENDING)[\w-]+',release.PENDING,t,count=1)})
plant('12 none and file together',r'not both',{J:js(lambda d:d['sldprt'].update(none='the rebuild was given up'))})
plant('12 SLDPRT only on the site',r'release.json says that there is none',{J:js(lambda d:(d.update(sldprt={'none':'the rebuild was given up'}),d['files'].pop(r['sldprt']['file'])))})
plant('21 file of a model with a like name',r'belongs to none',{S/'public/3Dmodels'/(main[1].split('_')[0]+'Old.STL'):stl.read_bytes()})
other=next(n for n in main[1:] if n not in r['site'].get('not_printed',{}) and n!=main[1])
def swap(d):q=d['site']['stl'];q[main[1]],q[other]=q[other],q[main[1]]
plant('30 two parts swapped on the site',r'is not the published STL',{S/'public/3Dmodels'/(a+'.STL'):(S/'public/3Dmodels'/(b+'.STL')).read_bytes() for a,b in((main[1],other),(other,main[1]))})
plant('30 two parts swapped in release.json',r'is not the published STL',{J:js(swap)})
plant('1 name in an STL header',r'the header says',{stl:b'by Jo Doe'+stl.read_bytes()[9:]})
plant('30 old zip in the project',r'may hold old files',{D.parent/'RevA/Print/old.zip':b'x'})
alien=next(n for n,v in release.Release(D).data(names=[]).items() if n not in main and not (v['en'] or {}).get('parts') and (S/'public/3Dmodels'/(n+'.STL')).exists())
plant('21 file that another model uses',re.escape(alien)+r' is another model that uses',{S/'public/3Dmodels'/(alien+'.STL'):stl.read_bytes()})
plant('30 one part twice, the other missing',r'is not the published STL',{S/'public/3Dmodels'/(other+'.STL'):(S/'public/3Dmodels'/(main[1]+'.STL')).read_bytes()})
plant('2 printer in a file name',r'file name .*: printer',{D/'Lid_AD5M.stl':stl.read_bytes()})
plant('2 printer in an STL header',r'\[privacy\].*printer',{stl:b'AD5M'+stl.read_bytes()[4:]})
plant('34 GIF as the cover, in capitals',r'cover must not be the GIF',{J:js(lambda d:d['gallery'].insert(0,'ASSEMBLY.GIF'))})
# 21, 32: approval
def refuses(name,f,expect):
    global count
    count+=1
    try:f();out='went through'
    except SystemExit as x:out=str(x)
    ok=bool(re.search(expect,out));print('caught' if ok else 'MISSED',name)
    if not ok:fails.append((name,out))
R=release.Release;stamps={f:(D/'build'/f).read_bytes() for f in('approval.json','preview.json','ledger.json') if (D/'build'/f).exists()}
atexit.register(lambda:[(D/'build'/f).write_bytes(b) for f,b in stamps.items()])
for f in('approval.json','preview.json','ledger.json'):(D/'build'/f).unlink(missing_ok=True)
refuses('21 publish without a yes',lambda:R(D).guard(),'NOT APPROVED')
refuses('21 approve without a preview',lambda:R(D).approve('ok'),'after the preview')
x=R(D);x.store('preview.json',x.shown())
for t in('不要发布','先不发','No, change the cover','可以，但是等一下','拒绝发布','不同意发布','先改一下封面','只发 Printables','看到了','预览就行','预览就好，谢谢。','可以，预览就行了','发布预览就行','取消发布','暂缓发布','可以发布吗？','I never said yes.','Yes, after I test the fit.','不错，封面亮一点就可以发了'):refuses('21 a no is no yes: '+t,lambda:R(D).approve(t),'no plain yes')
for t in('预览没问题，发布吧','可以，发布吧','没问题，都可以发布了，辛苦了','Looks good, publish it!'):
    (D/'build/approval.json').unlink(missing_ok=True);refuses('a plain yes is one: '+t,lambda:R(D).approve(t),'went through')
def swapped():   # another program writes a file while the check runs
    y=R(D);c=y.check;y.check=lambda:(c(),stl.write_bytes(b'10.0.0.37'+stl.read_bytes()[9:]))[0];keep=stl.read_bytes()
    try:y.approve('可以')
    finally:stl.write_bytes(keep)
refuses('21 file swapped during the approval',swapped,'during the check');(D/'build/ledger.json').unlink(missing_ok=True)
x.approve('可以发布');refuses('nothing changed',lambda:R(D).guard(),'went through')
keep=L.read_bytes();L.write_bytes(keep+b' ');refuses('21 change after the yes',lambda:R(D).guard(),'changed since his yes');L.write_bytes(keep)
keep=(D/'build/preview.html').read_bytes();(D/'build/preview.html').write_bytes(keep+b' ');refuses('21 preview replaced after the yes',lambda:R(D).guard(),'changed since his yes');(D/'build/preview.html').write_bytes(keep)
x=R(D);x.r['printables']='https://www.printables.com/model/123';x.guard=lambda:0;refuses('32 listing named in release.json',lambda:sys.exit(str(x.live('https://www.printables.com/model/456'))),'True')
refuses('site before Printables',lambda:R(D).push(),'Printables first')
R(D).live('https://www.printables.com/model/1-a')
before=len(fails);y=R(D);y.live('https://www.printables.com/model/2-b');count+=1
if y.load('ledger.json')['printables'].endswith('1-a'):print('caught 32 second listing')
else:fails.append(('32 second listing','took the new address'))
refuses('21 the listing made under this yes does not void it',lambda:R(D).guard(),'went through')
x=R(D);x.note(printables='https://www.printables.com/model/456',**{'for':'another day'});refuses('32 another listing put into the ledger',lambda:R(D).guard(),r"changed since his yes: \['listing'\]")
for f in('approval.json','preview.json','ledger.json'):(D/'build'/f).unlink(missing_ok=True)
# a second release of the same model needs its own yes
z=R(D);z.store('ledger.json',{'printables':'https://www.printables.com/model/1-a','commit':'0'*40,'site':'live'});z.store('preview.json',z.shown());z.approve('可以')
refuses('21 old commit counts as a yes',lambda:print(z.load('ledger.json')['commit']) if 'commit' in z.load('ledger.json') else sys.exit('cleared'),'cleared')
for f in('approval.json','preview.json','ledger.json'):(D/'build'/f).unlink(missing_ok=True)
for f,b in stamps.items():(D/'build'/f).write_bytes(b)
for n,o in fails:print('\nMISSED',n,'\n',o[:600])
print(count-len(fails),'of',count,'as expected');sys.exit(bool(fails))
