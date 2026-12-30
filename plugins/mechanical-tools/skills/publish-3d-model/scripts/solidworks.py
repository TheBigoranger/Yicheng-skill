"""Parametric parts. Works on copies, in a hidden SolidWorks of its own; one at a time, because each takes about 4 GB.
  uv run --with numpy --with scipy --with trimesh --with rtree --with pillow python scripts/solidworks.py inspect <part.SLDPRT>
  ... stl     <part.SLDPRT> <folder> "<body>=<file.stl>"...   one body each, fine, in the coordinates of the part
  ... place   <part.SLDPRT> "<body>=<file.stl>"...            position and rotation of each STL in the part, for the website
  ... release <plan.json>      save for 2025, clean, scan, reopen, compare with the source at every size, write <target>.report.json
plan.json: {"source": "…raw.SLDPRT", "target": "…_parametric.SLDPRT", "bodies": {"old name": "new name"}, "folders": [["Base features", "first feature", "last feature"]],
            "sizes": ["L=100,W=20", …], "stl": {"new body name": "file.stl"}, "overlaps": {"body|body": "why it is meant to be so"}, "iif_checked": "", "private_words": [as in release.json]}"""
import hashlib,json,shutil,subprocess,sys,tempfile
from pathlib import Path
import privacy
HERE=Path(__file__).parent

def install():
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\SolidWorks') as k:
        names=[winreg.EnumKey(k,i) for i in range(winreg.QueryInfoKey(k)[0])]
        for n in sorted((n for n in names if n.upper().startswith('SOLIDWORKS 20')),reverse=True):
            try:
                with winreg.OpenKey(k,n+r'\Setup') as s:p=Path(winreg.QueryValueEx(s,'SolidWorks Folder')[0])
            except OSError:continue
            if (p/'SLDWORKS.exe').exists():return p
    raise SystemExit('SolidWorks is not installed here')

def run(job,source,**plan):
    """Copies the part, so that the file of the project is never opened, and returns the report."""
    sw=install()
    with tempfile.TemporaryDirectory(prefix='sw',ignore_cleanup_errors=True) as t:
        t=Path(t);exe=t/'SwRelease.exe';dlls=[sw/'api/redist'/f'SolidWorks.Interop.{n}.dll' for n in('sldworks','swconst')]
        for d in dlls:shutil.copy(d,t)
        subprocess.run([r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe','-nologo','-platform:x64','-optimize+',f'-out:{exe}','-r:System.Web.Extensions.dll',*[f'-r:{d}' for d in dlls],str(HERE/'solidworks.cs')],check=True)
        copy=t/'source.SLDPRT';shutil.copy(source,copy);report=t/'report.json'
        if job=='compare':shutil.copy(plan['target'],t/'public.SLDPRT');plan['target']=str(t/'public.SLDPRT')
        (t/'plan.json').write_text(json.dumps({'job':job,'exe':str(sw/'SLDWORKS.exe'),'source':str(copy),'report':str(report),**plan}),encoding='utf-8')
        if subprocess.run([exe,t/'plan.json']).returncode:raise SystemExit(f'{job} failed')
        return json.loads(report.read_text(encoding='utf-8')) if report.exists() else None

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def mesh_facts(p):
    import trimesh
    m=trimesh.load(p);return m.is_watertight,abs(m.volume),sorted((m.bounds[1]-m.bounds[0]).tolist())

SAME=.045   # mm. Two exports of one part differ by up to .033; a hole that is .1 wider differs by .05
def fit(a,b):
    """(largest distance in mm, 4x4 turn) that lays mesh a on mesh b, over the quarter turns. A mirror image does not fit."""
    import itertools,numpy as np,trimesh
    a,b=trimesh.load(a),trimesh.load(b);best=1e9;turn=np.eye(4)
    # Corners alone miss a hole that moved: its rim lies on the flat faces of both parts.
    pick=lambda m:np.concatenate([v[np.linspace(0,len(v)-1,min(len(v),3000)).astype(int)] for v in(m.vertices,m.triangles_center,trimesh.sample.sample_surface(m,3000,seed=1)[0])])
    for m in(a,b):m.apply_translation(-m.bounds.mean(0))
    for p in itertools.permutations(range(3)):
        for s in itertools.product((1,-1),repeat=3):
            R=np.zeros((4,4));R[3,3]=1;R[range(3),p]=s
            if np.linalg.det(R)<0:continue
            c=a.copy();c.apply_transform(R)
            if abs(c.extents-b.extents).max()>.3:continue
            d=max(trimesh.proximity.closest_point(x,pick(y))[1].max() for x,y in((b,c),(c,b)))
            if d<best-1e-3:best,turn=d,R
    return best,turn
def off(a,b):
    """Largest distance in mm between two STLs of one part, in any quarter turn. 9 if one has a hole or a closed cavity more than the other."""
    import numpy as np,trimesh;from scipy.spatial import cKDTree
    d,R=fit(a,b);a,b=trimesh.load(a),trimesh.load(b)
    hollow=lambda m:sum(x.volume<0 for x in m.split(only_watertight=False))   # a closed cavity is a shell turned inside out
    if a.euler_number!=b.euler_number or hollow(a)!=hollow(b):return max(d,9.)
    if d>=SAME:return d
    for m in(a,b):m.apply_translation(-m.bounds.mean(0))
    a.apply_transform(R)
    every=lambda m:np.concatenate([m.vertices,m.triangles_center])
    for x,y in((a,b),(b,a)):   # fit() looks at a sample; here every corner and the middle of every triangle counts
        far=every(y);far=far[cKDTree(every(x)).query(far)[0]>SAME]
        for i in range(0,len(far),5000):d=max(d,trimesh.proximity.closest_point(x,far[i:i+5000])[1].max())
    return d

def same(body,p):
    """Does the STL show this body? A mesh cuts the corners of curves, so 1 % of volume and .1 mm are fine."""
    ok,v,size=mesh_facts(p);box=sorted(body[i+3]-body[i] for i in range(3))
    return bool(ok and abs(v-body[6])<=.01*body[6] and max(abs(a-b) for a,b in zip(size,box))<.1),{'watertight':ok,'mm3':round(v,1),'body mm3':round(body[6],1),'mm':[round(x,2) for x in size],'body mm':[round(x,2) for x in box]}

def release(file):
    plan=json.loads(Path(file).read_text(encoding='utf-8'));base=Path(file).resolve().parent
    src,dst=base/plan['source'],base/plan['target']
    if dst.exists() and (dst.samefile(src) or not Path(str(dst)+'.report.json').exists()):raise SystemExit(f'{dst} exists and is not an earlier result of this script; choose another target, the files of the project stay as they are')
    keep={k:plan.get(k,d) for k,d in(('bodies',{}),('folders',[]),('sizes',[]))}
    with tempfile.TemporaryDirectory(prefix='sw',ignore_cleanup_errors=True) as t:
        raw=Path(t)/dst.name;run('save2025',src,target=str(raw),**keep);privacy.scrub(raw,dst,plan.get('private_words',[]))
    bad=privacy.scan(dst,plan.get('private_words',[]));r=run('compare',src,target=str(dst),**keep);meant=plan.get('overlaps',{})
    if r['lost']:bad.append(f"lost on the way to 2025: {r['lost']}")
    if '18000' not in r['public']['versions'][-1]:bad.append(f"not a 2025 file: {r['public']['versions']}")
    for s in r['sizes']:
        if 'error' in s:bad.append(f"{s['size']}: {s['error']}");continue
        if s['difference']>1e-3:bad.append(f"{s['size']}: differs from the source by {s['difference']:.3g}")
        s['unmeant']={k:v for k,v in s['overlaps'].items() if not {k,'|'.join(reversed(k.split('|')))}&set(meant)}
        if s['unmeant']:bad.append(f"{s['size']}: parts overlap (mm3) {s['unmeant']}")
    if any('IIF' in e.upper() for e in r['public']['equations']) and len(plan.get('iif_checked',''))<20:bad.append('the part uses IIF, which can take the wrong branch in both files alike: compare its sizes with your own arithmetic, then say how in iif_checked')
    bodies=r['sizes'][0].get('bodies',{});r['stl']={};fresh=Path(tempfile.mkdtemp(prefix='sw'));known=[n for n in plan.get('stl',{}) if n in bodies]
    if known:run('stl',dst,stl={n:str(fresh/f'{i}.stl') for i,n in enumerate(known)})   # the bodies as the public file gives them
    for name,f in plan.get('stl',{}).items():
        if name not in bodies:bad.append(f'no body {name}');continue
        ok,facts=same(bodies[name],base/f);facts['off mm']=round(float(off(fresh/f'{known.index(name)}.stl',base/f)),3);ok=ok and facts['off mm']<SAME;r['stl'][name]={'file':Path(f).name,**facts}
        if not ok:bad.append(f'{f} is not the body {name}: {facts}')
    for n in bodies:
        if n not in plan.get('stl',{}) and 'do not print' not in n:bad.append(f'body {n} was compared with no STL: name its STL in the plan, or call it "do not print"')
    shutil.rmtree(fresh,ignore_errors=True);r.update(problems=bad,sha256=sha(dst),stl_sha256={Path(f).name:sha(base/f) for f in plan.get('stl',{}).values() if (base/f).exists()})
    Path(str(dst)+'.report.json').write_text(json.dumps(r,indent=1),encoding='utf-8');print(*bad,sep='\n');print(dst.name,'FAILED' if bad else 'ok');return bool(bad)

if __name__=='__main__':
    do,*a=sys.argv[1:]
    if do=='inspect':
        r=run('inspect',a[0]);print('versions',r['versions'][-1]);print(*r['equations'],sep='\n');print(*(f'body {k}: box {[round(x,2) for x in v[:6]]} volume {v[6]:.1f} mm3' for k,v in r['bodies'].items()),sep='\n');print(*r['features'],sep='\n')
    elif do=='stl':
        out=Path(a[1]).resolve();out.mkdir(exist_ok=True);jobs={k:str(out/f) for k,f in(x.rsplit('=',1) for x in a[2:])};r=run('stl',a[0],stl=jobs);bad=0
        for k,f in jobs.items():
            privacy.scrub(f,f);ok,facts=same(r['bodies'][k],f);bad|=not ok;print('ok  ' if ok else 'FAIL',Path(f).name,facts)
        sys.exit(bad)
    elif do=='place':
        import trimesh
        jobs=dict(x.rsplit('=',1) for x in a[1:])
        with tempfile.TemporaryDirectory(prefix='sw',ignore_cleanup_errors=True) as t:
            run('stl',a[0],stl={k:f'{t}/{i}.stl' for i,k in enumerate(jobs)})
            for i,(k,f) in enumerate(jobs.items()):
                d,R=fit(f,f'{t}/{i}.stl');w,x,y,z=trimesh.transformations.quaternion_from_matrix(R).round(4).tolist()
                print(Path(f).name,'does not fit',k) if d>SAME else print(f'{Path(f).name}: position: {(trimesh.load(f"{t}/{i}.stl").bounds.mean(0)-R[:3,:3]@trimesh.load(f).bounds.mean(0)).round(3).tolist()}, rotation: {[x,y,z,w]}   // {k}, {d:.3f} mm off')
    else:sys.exit(release(a[0]))
