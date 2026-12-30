"""Moves an assembly the way the website will, and fails when parts pass through each other anywhere on the way in.
  uv run --with numpy --with scipy --with trimesh --with manifold3d python scripts/motion.py <site clone> <Assembly name> [--allow "<mesh a>|<mesh b>=<mm3>: <reason>"]... [--out report.json]
The places come from the site's own motion.ts and 3Dmodels.ts. Give --allow only for parts that bend in reality."""
import argparse,hashlib,itertools,json,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np,trimesh as tm
LIMIT=.05   # mm3; meshes of touching faces overlap by about this much
JS='''const u=p=>import(new URL(p,process.argv[1]).href);
const{countSteps,offsetAt,screwTurn}=await u("src/components/three/motion.ts"),{modelsMetaByBaseName:M}=await u("src/data/3Dmodels.ts");
const parts=M[process.argv[2]]?.parts;if(!parts)throw new Error("no parts for "+process.argv[2]);
const steps=countSteps(parts),far=Math.max(...parts.map(({explode,via=[]})=>[explode,...via,[0,0,0]]).flatMap(s=>s.slice(1).map((b,i)=>Math.hypot(...b.map((v,k)=>v-s[i][k])))));
const per=Math.max(40,Math.ceil(far/.5)),n=steps*per;   // no more than .5 mm between two places, so that no wall is jumped over
console.log(JSON.stringify({steps,per,parts,at:Array.from({length:n+1},(_,i)=>1-i/n).map(t=>parts.map(p=>{const o=offsetAt(p,steps,t);return[o,p.pitch?screwTurn(p,o):[0,0,0,1]]}))}))'''

def check(site,name,allow=()):
    site=Path(site).resolve();folder=site/'public/3Dmodels'
    r=subprocess.run(['node','--input-type=module','-e',JS,site.as_uri()+'/',name],capture_output=True,text=True,encoding='utf-8')
    if r.returncode:raise SystemExit(r.stderr)
    d=json.loads(r.stdout);parts=d['parts'];names=[Path(p.get('mesh',p['file'])).stem for p in parts]
    xyzw=lambda q:tm.transformations.quaternion_matrix([q[3],*q[:3]])
    mesh,middle=[],[]
    for p in parts:
        m=tm.load(folder/p.get('mesh',p['file']))
        if not m.is_watertight:raise SystemExit(f"{p['file']} is not watertight")
        m.apply_transform(xyzw(p['rotation']));c=m.bounds.mean(0);m.apply_translation(-c);mesh.append(m);middle.append(c)  # the viewer turns a screw about its middle
    def pose(i,k):
        o,q=d['at'][k][i];T=xyzw(q);T[:3,3]=middle[i]+parts[i]['position']+o;return T
    jobs={}
    for k in range(len(d['at'])):
        P=[pose(i,k) for i in range(len(parts))]
        box=[tm.bounds.corners(m.bounds)@T[:3,:3].T+T[:3,3] for m,T in zip(mesh,P)]
        for i,j in itertools.combinations(range(len(parts)),2):
            if (box[i].min(0)<box[j].max(0)).all() and (box[j].min(0)<box[i].max(0)).all():
                rel=np.linalg.inv(P[i])@P[j];jobs.setdefault((i,j,rel.round(5).tobytes()),(rel,k))
    def volume(item):
        (i,j,_),(rel,k)=item;b=mesh[j].copy();b.apply_transform(rel);v=tm.boolean.intersection([mesh[i],b]);return i,j,k,0 if v.is_empty else abs(v.volume)
    worst={}
    with ThreadPoolExecutor() as pool:
        for i,j,k,v in pool.map(volume,jobs.items()):
            if v>worst.get((i,j),(0,0))[0]:worst[i,j]=(v,k)
    allowed={}
    for a in allow:
        pair,rest=a.split('=',1);size,why=rest.split(':',1)
        if not why.strip():raise SystemExit(f'--allow needs a reason: {a}')
        allowed[frozenset(pair.split('|'))]=(float(size),why.strip())
    rows=[]
    for (i,j),(v,k) in sorted(worst.items(),key=lambda q:-q[1][0]):
        top,why=allowed.get(frozenset((names[i],names[j])),(LIMIT,''))
        rows.append({'parts':[names[i],names[j]],'mm3':round(v,3),'step':round(k/d['per'],2),'ok':v<=top,'allowed':why})
    moved=[names[i] for i in range(len(parts)) if np.any(parts[i]['explode'])]
    files={p.get('mesh',p['file']):hashlib.sha256((folder/p.get('mesh',p['file'])).read_bytes()).hexdigest() for p in parts}
    return {'assembly':name,'ok':bool(moved) and all(r['ok'] for r in rows),'steps':d['steps'],'positions':len(jobs),'moving':moved,'overlaps':rows,'parts':parts,'files':files}

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('site');a.add_argument('name');a.add_argument('--allow',action='append',default=[]);a.add_argument('--out');o=a.parse_args()
    r=check(o.site,o.name,o.allow)
    if o.out:Path(o.out).write_text(json.dumps(r,indent=1),encoding='utf-8')
    for q in r['overlaps']:print('ok  ' if q['ok'] else 'FAIL',*q['parts'],q['mm3'],'mm3 at step',q['step'],q['allowed'])
    print(r['assembly'],'ok' if r['ok'] else 'FAILED',r['steps'],'steps,',r['positions'],'positions compared');sys.exit(not r['ok'])
