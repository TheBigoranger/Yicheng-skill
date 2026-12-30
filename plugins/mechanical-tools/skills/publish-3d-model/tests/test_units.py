"""Privacy scan and STL comparison, a few seconds:
  uv run --with numpy --with scipy --with trimesh --with manifold3d --with rtree --with pillow --with shapely --with mapbox-earcut python tests/test_units.py"""
import os,sys,tempfile,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parents[1]/'scripts'))
os.environ['PUBLISH_3D_CONFIG']=str(Path(__file__).parents[1]/'config.example.json')
import privacy as p,solidworks as s,trimesh as tm
p.CONFIG.update(private_words=['ethan','@gmail'],printer_words=r'(?<![A-Za-z0-9])AD5M|Adventurer ?5|Flashforge')
def z(t):c=zlib.compressobj(9,8,-15);return c.compress(t)+c.flush()
u=lambda t:t.encode('utf-16-le')
for t in(rb'D:/Models/private/case.stl',rb'\\nas\share\case.stl',b'Flashforge Adventurer 5M',b'at 192.168.1.30.',b'10.0.0.37:80',b'172.20.1.5',b'/home/maker/x',rb'D:\Work\clamp\a.sldprt',u('ethan'),u('x 10.0.0.37'),u('E:\\项目\\夹子'),u('D:/Models/private/case.stl'),b'\1'+u(r'\\nas\share\case.stl'),rb'C:\_work\secret\local.stl',u(r'C:\_work\secret\local.stl'),rb'C:\_work\secret.stl',u('E:/项目/夹子.stl'),b'D:/Lab (2025)/Case.stl',b'jane.doe@alumni.uci.edu',b'Xu <xu@uci.edu>',b'jane@proton.me',b'ben@u.washington.edu',u(r'\\nas\设计\Martin\vise.SLDPRT'),r'\\nas\设计\Martin\vise.SLDPRT'.encode(),u(r'\\nas\설계\Martin\vise.SLDPRT'),r'\\nas\설계\Martin\vise.SLDPRT'.encode(),u(r'D:\Модели\Мария\a.stl'),u('EthanBoardVise.SLDPRT'),b'EthanBoardVise',b'MyEthan.stl',b'a@studio.design',rb'Source: \\nas\3D Models\Clients\vise.stl',u('\\\\nas\\3D Models\\Clients\\vise.stl'),u('j.smith@outlook.co.uk'),b'123456789@qq.com',u('123456789@qq.com'),'E:/项目/夹子.stl'.encode(),b'x AD5M x',u('AD5M'),b'maker@gmail.com'):assert p.hits(t),t
for t in(b'Sethane',b'ethanol',u('ethanol'),b'https://www.printables.com/model/1-a',b'1.2.3.4',b'172.40.1.1',b'src/data/x, 3/4, a/b',rb'"C:\Windows\system32\"',u('C:\\WINDOWS\\'),b'10.0.26300.1',rb'C:\_--------\color.p2m',u(r'C:\_--------\color.p2m'),rb'"C:\_-------"'):assert not p.hits(t),(t,p.hits(t))
for t in(b'ethan',b'10.0.0.37'):assert any(p.hits(r) for _,r in p.inflate(b'\x01'*40+z(t)+b'\xff'*40)),('short stream',t)
for t in(b'ethan',b'10.0.0.37',b'CAFE'):assert any(p.hits(r,('cafe',)) for _,r in p.inflate(b'\x01'*40+z(t))),('short stream at the end',t)
assert p.hits(u('作者：张伟'),('张伟',)) and any(p.hits(r,('张伟',)) for _,r in p.inflate(b'\x01'*40+z(u('张伟'))+b'\xff'*40)),'a name of two characters'
with tempfile.TemporaryDirectory() as d:
    d=Path(d)
    (d/'LidAD5M.stl').write_bytes(b'x');assert p.scan(d/'LidAD5M.stl'),'printer in a file name'
    def put(m,n):m.export(d/n);return d/n
    def plate(x,mirror=False):
        m=tm.boolean.difference([tm.creation.box((40,20,5)),*[tm.creation.cylinder(1.5,9,transform=tm.transformations.translation_matrix(c)) for c in((x,3,0),(-6,-7,4))]])
        if mirror:m.apply_transform(tm.transformations.reflection_matrix((0,0,0),(1,0,0)))
        return m
    a=put(plate(10),'a.stl');turned=plate(10);turned.apply_transform(tm.transformations.rotation_matrix(1.5707963,(1,0,0)))
    assert s.off(a,put(turned,'t.stl'))<.01,'a turned part is the same part'
    assert s.off(a,put(plate(12),'h.stl'))>.3,'a hole that moved'
    assert s.off(a,put(plate(10,True),'m.stl'))>.3,'a mirror image'
    assert s.off(put(tm.creation.box((4,10,55)),'x.stl'),put(tm.creation.box((5.5,10,40)),'y.stl'))>.3,'another part with the same volume'
    def drilled(r):return tm.boolean.difference([tm.creation.box((40,20,5)),tm.creation.cylinder(r,9,sections=64,transform=tm.transformations.translation_matrix((8,0,0)))])
    assert s.off(put(drilled(2.6),'w.stl'),put(drilled(2.4),'n.stl'))>s.SAME,'a hole that is .4 mm narrower'
    assert s.off(put(drilled(2.525),'w.stl'),put(drilled(2.475),'n.stl'))>s.SAME,'a pin that no longer fits'
    def grid(n,y4=84):   # many air holes, and screw holes at the corners
        at=[(x,y,1.5) for x in range(-88,89,4) for y in range(-76,77,4)]+[(94*a,84*b,1.7) for a,b in((1,1),(1,-1),(-1,-1),(-1,y4/84))[:n]]
        from shapely.geometry import Point,box
        from shapely.ops import unary_union
        return tm.creation.extrude_polygon(box(-100,-90,100,90).difference(unary_union([Point(x,y).buffer(r,quad_segs=6) for x,y,r in at])),1.4)
    full=put(grid(4),'g4.stl');assert s.off(full,full)<.001 and s.off(full,put(grid(3),'g3.stl'))>s.SAME,'one hole missing among 1700'
    assert s.off(full,put(grid(4,80),'g5.stl'))>s.SAME,'one hole of 1700 moved by 4 mm'
for f in('pages.mjs','gif.mjs'):assert 'rmSync' in (t:=(Path(s.__file__).parent/f).read_text(encoding='utf-8')) and t.index('must be named')<t.index('rmSync'),f
for t in('Élodie Martin','ÉLODIE MARTIN','élodie martin'):assert p.hits(u(t),('Élodie Martin',)) and p.hits(t.encode(),('Élodie Martin',)),t
import re
old='<property name="SW-Author" pid="9"><vt:lpstr>Jo</vt:lpstr></property><dc:creator>Jo</dc:creator><property name="DrawnBy" pid="3"><vt:lpstr>Jo</vt:lpstr></property><property name="SW_UnitsForce" pid="4"><vt:lpstr>6</vt:lpstr></property><property name="SW-File Name" pid="4"><vt:lpstr>Lid</vt:lpstr></property>'.encode()
assert [m[2] for m in re.finditer(p.FIELD,old)]==[b'Jo']*3 and p.clean(old).count(b'>--<')==3,'author fields'
# Earlier logins, as SolidWorks keeps them; also names of two letters, and nothing that only looks alike.
q=lambda t:b'\xff\xfe\xff'+bytes([len(t)])+u(t)
old=b'moLogs_c..CStringArray\2\0'+q('Li')+q('zxq')+q('')+q('Created')+q('jchen_vise')+q('Created')+q('Lid')+b'uiUserModelEnv_c'+q('jk')+q('Li')+q('\\\\nas\\설계\\Мария\\Vise.SLDPRT')+b'\1\2\3'+q('D:\\Ä\\b')+q('C:\\_客户项目\\Rev1\\ben_vise.SLDPRT')+q('D:\\sw\\color.p2m')+q('C:\\ProgramData\\SOLIDWORKS\\CAM\\jchen - Haas.cwdb')+q('D:\\sw\\jchen - Matte Black.p2m')+q('C:\\WINDOWS\\system32\\')+b'<x a="D:\\Kunden\\ben_vise.SLDPRT"/>'+b'<dc:lastModifiedBy>Jo</dc:lastModifiedBy>'+q('C:\\Users\\Al\\x\\a.SLDPRT')
who=p.logins([old]);assert who==['Al','Jo','Li','jk','zxq'],who
new=p.clean(old,(),3,who);assert not p.logins([new]) and q('Lid') in new and q('Li') not in new and len(new)==len(old) and not p.hits(new) and u('color.p2m') in new and q('C:\\WINDOWS\\system32\\') in new and b'\1\2\3' in new and not any(t in x for t in('ben','jchen','SLDPRT') for x in(new.decode('latin-1'),new.replace(b'\0',b'').decode('latin-1'))),new
loose=u('C:\\Users\\Al\\x\\Maria.SLDPRT');assert p.hits(p.clean(loose)),'a loose path keeps its file name, so the scan must report it'
import random;random.seed(1)
def one():return random.choice(['D:\\','C:\\Users\\','\\\\nas\\'])+''.join(random.choice('abcXYZ 09_-.ÄéЖяя中文件설계\u5c00\\') for _ in range(random.randint(3,40)))
for k in range(400):   # two paths in any script, binary data around them
    old=random.randbytes(k%9)+q(one())+random.randbytes(k%30)+q(one())+bytes(8);new=p.clean(old,(),k%7,p.logins([old]))
    assert len(new)==len(old) and p.hits(old) and not any('path' in w for w,_ in p.hits(new)),(old,new)
with tempfile.TemporaryDirectory() as d:
    f=Path(d)/'a.stl';b=bytearray(tm.creation.box((1,2,3)).export(file_type='stl'));b[:9]=b'by Jo Doe';f.write_bytes(b)
    assert 'the header says' in p.scan(f)[0];p.scrub(f,f);assert not p.scan(f)
    f.write_bytes(b'solid Jo Doe'+bytes(90));assert p.scan(f),'text STL'
    # A closed pocket for a magnet, and the same mesh after a repair that turned the pocket's shell inside out: it prints solid.
    plate=tm.boolean.difference([tm.creation.box((150,75,8)),tm.creation.cylinder(4.2,2.4)]);full=plate.copy();full.fix_normals()
    shells=plate.split(only_watertight=False);full=tm.util.concatenate([x if x.volume>0 else (x.invert(),x)[1] for x in shells])
    a,c=Path(d)/'p.stl',Path(d)/'q.stl';plate.export(a);full.export(c);assert len(shells)==2 and s.off(a,a)<.001 and s.off(a,c)>s.SAME,'a filled cavity'
try:p.words(('Li',));raise AssertionError('a name of two letters is taken without a word')
except SystemExit:pass
# Three bodies in one file: each is compared with its own export.
import json
with tempfile.TemporaryDirectory() as d:
    d=Path(d);good=tm.creation.box((40,20,5));other=tm.boolean.difference([good,tm.creation.box((3,3,9))]);good.export(d/'P.stl');(d/'a.SLDPRT').write_bytes(b'x');n=['A','B','C']
    def run(job,src,stl=None,**k):
        if job=='stl':[(good if i<2 else other).export(f) for i,f in enumerate(stl.values())];return
        if job=='compare':return {'lost':[],'public':{'versions':['18000'],'equations':[]},'sizes':[{'size':'as saved','difference':0,'overlaps':{},'bodies':{x:[-20,-10,-2.5,20,10,2.5,4000] for x in n}}]}
    s.run,s.privacy.scrub,s.privacy.scan=run,lambda a,b,w:Path(b).write_bytes(b'x'),lambda *a:[]
    (d/'plan.json').write_text(json.dumps({'source':'a.SLDPRT','target':'b.SLDPRT','stl':{x:'P.stl' for x in n}}))
    assert s.release(d/'plan.json') and 'is not the body C' in str(json.loads((d/'b.SLDPRT.report.json').read_text())['problems']),'the third body of one file'
print('ok')
