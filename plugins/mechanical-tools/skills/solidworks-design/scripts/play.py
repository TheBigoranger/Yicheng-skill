"""Exercise a saved assembly through its inputs. Never infer linkage from animation."""
from collections import Counter
import json
from decimal import Decimal, localcontext
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

from loads import need, scalar, document, digest


def transform(v):
    """World displacement (mm) of the instance origin and world rotation vector (deg)."""
    need(isinstance(v,list) and len(v)==6 and all(type(x) in (float,int,Decimal) and math.isfinite(x) for x in v),'expected six finite pose values')
    v=list(map(float,v))
    angle=math.hypot(*v[3:])
    need(angle<=180,'use equivalent signed rotation vectors within 180 degrees')
    x,y,z=(k/(angle or 1) for k in v[3:])
    c,s=math.cos(math.radians(angle)),math.sin(math.radians(angle))
    t=1-c
    # SolidWorks uses row vectors.
    return [c+x*x*t,x*y*t+z*s,x*z*t-y*s, x*y*t-z*s,c+y*y*t,y*z*t+x*s,
            x*z*t+y*s,y*z*t-x*s,c+z*z*t,*(k/1000 for k in v[:3]),1,0,0,0]


ZERO=transform([0]*6)


def error(a,b):
    mm=math.dist(a[9:12],b[9:12])*1000
    # atan2 retains small angles where acos(trace) loses the rotation in roundoff.
    def entry(i,j):
        return math.fsum(a[3*k+i]*b[3*k+j] for k in range(3))
    sine=math.hypot(*(entry(i,j)-entry(j,i) for i,j in ((1,2),(2,0),(0,1))))
    cosine=math.fsum(x*y for x,y in zip(a[:9],b[:9]))-1
    return mm,math.degrees(math.atan2(sine,cosine))


def angle_within(error,limit):
    # Bound roundoff of two unit rotation matrices and atan2, in degrees.
    limit=float(limit)
    return error<=limit or (limit>=1e-9 and error-limit<=math.degrees(4*math.ulp(1.0)))


def prepare(plan,revision):
    need(plan['revision']==revision and plan['configuration'].strip(),'wrong trial revision or empty configuration')
    tol=(plan['mm'],plan['deg'])
    need(all(type(x) in (int,float,Decimal) and math.isfinite(x) and x>0 for x in tol) and tol[1]<90,'specify positive functional limits in mm and degrees')
    names=[plan['ground']]+plan['stationary']+plan['moving']
    need(len(names)>1 and len(names)==len(set(names)) and all(x.strip() for x in names),'duplicate or empty instance role')
    inputs,moving=set(plan['inputs']),set(plan['moving'])
    mode=plan['mode']
    need(mode in ('rigid','return','index') and (mode=='rigid')==(not moving) and inputs<=moving,'check trial mode and drivers')
    def different(a,b):
        return any(e>2*t for e,t in zip(error(a,b),tol))
    current=dict.fromkeys(names,ZERO)
    tested,actuated,excursion=set(),set(),set()
    targets=[]
    for i,s in enumerate(plan['steps'],1):
        if 'probe' in s:
            k=s['probe']
            need(set(s)=={'probe','target'} and k in current and k!=plan['ground'],'invalid restraint probe')
            command=transform(s['target'])
            need(k not in moving or k in actuated,'probe a proven input after driving it, not a passive follower')
            tested.add(k)
        else:
            k=s['drive']
            need(set(s)=={'drive','at'} and k in inputs and set(s['at'])==moving,'drive one real input and specify each expected moving instance')
            desired={n:transform(v) for n,v in s['at'].items()}
            command=desired[k]
            actuated.add(k)
        need(different(command,current[k]),f'step {i}: command must exceed measurement tolerance')
        if 'drive' in s:
            current.update(desired)
            excursion.update(n for n,v in desired.items() if different(v,ZERO))
        targets.append((dict(input=k,delta=command,probe="probe" in s),current.copy()))
    need(set(plan['stationary'])<=tested and tested,'probe every retained instance')
    if moving:
        need(inputs==actuated and moving==excursion and tested & moving,'missing input, output excursion or restraint test')
        need(sum('drive' in s for s in plan['steps'])>=3,'sample intermediate travel, endpoint and return or next indexed state')
        if mode=='return':
            need(all(v==ZERO for v in current.values()),'check return end state')
        elif not any(different(current[k],ZERO) for k in moving):
            # An angular index can close a full revolution. service.station checks every signed cycle.
            need(any(error(row[k],ZERO)[1]>2*tol[1] for _,row in targets for k in moving),
                 'indexed motion has no resolved final offset or angular excursion')
    return targets


def pose(v):
    need(isinstance(v,list) and len(v)==16 and all(type(x) in (int,float,Decimal) and math.isfinite(x) for x in v)
         and abs(v[12]-1)<1e-8,'invalid native transform')
    v=list(map(float,v))
    rows=[v[i:i+3] for i in (0,3,6)]
    need(all(abs(sum(x*y for x,y in zip(a,b))-(i==j))<1e-6 for i,a in enumerate(rows) for j,b in enumerate(rows)),'invalid native rotation')
    a,b,c=rows
    need(sum(c[j]*(a[(j+1)%3]*b[(j+2)%3]-a[(j+2)%3]*b[(j+1)%3]) for j in range(3))>0,'reflected pose')
    return v


def assess(plan,raw,revision):
    targets=prepare(plan,revision)
    initial=raw['initial']
    names=set(targets[0][1])
    need(raw['configuration']==plan['configuration'] and names==set(initial)==set(raw['files']),'working configuration or instance list differs')
    need(set(raw['fixed'])<={plan['ground']},'Fix on a working instance is not a retention or mobility test')
    status=raw['status']
    need(set(status)==names and all(s in (2,3) for s in status.values()),'unresolved constraints')
    # SetTransformAndSolve3 can ignore a command on a follower. A silent response
    # is meaningful only on a constrained body or an input proven mobile in this cycle.
    driven=set(plan['inputs'])
    for k in names:
        if k not in plan['moving']:
            need(status[k]==3,f'{k} has residual freedom; inspect retention and mates')
    for step in plan['steps']:
        if 'probe' in step:
            k=step['probe']
            need(status[k]==3 or k in driven, f'{k}: passive probe inconclusive; test a proven input and independently check output load')
    need(len(raw['samples'])==len(targets),'incomplete trial')
    peaks={k:[0.,0.] for k in names}
    at={}
    for i,((cmd,expected),sample) in enumerate(zip(targets,raw['samples']),1):
        at=plan['steps'][i-1].get('at',at)
        recorded=sample['command']
        need(recorded['input']==cmd['input'] and recorded['probe']==cmd['probe'] and math.dist(recorded['delta'],cmd['delta'])<1e-10,f'step {i}: command differs from plan')
        need(sample['ok'] is True,f'step {i}: solver failure is inconclusive')
        for phase in ('solved','rebuilt'):
            observed=sample[phase]
            need(set(observed)==names,f'step {i}: incomplete observations')
            for k,delta in expected.items():
                start=pose(initial[k])
                # Rotation is relative to the saved pose, in assembly axes.
                r=[sum(start[3*a+j]*delta[3*j+b] for j in range(3)) for a in range(3) for b in range(3)]
                target=r+[start[j]+delta[j] for j in (9,10,11)]
                _,deg=error(pose(observed[k]),target)
                # Keep the original JSON coordinates through the squared-distance test.
                with localcontext(prec=384):
                    # Use the commanded millimetres, before division into native double metres.
                    goal=at.get(k,(0,0,0))
                    sq=sum(((scalar(observed[k][j])-scalar(initial[k][j]))*1000-scalar(goal[j-9]))**2 for j in (9,10,11))
                    mm=sq.sqrt()
                    need(sq<=scalar(plan['mm'])**2 and angle_within(deg,plan['deg']),
                         f'step {i} {cmd["input"]} / {phase}: {k} off by {mm.normalize():.30g} mm, {deg:.17g} deg')
                    mm=float(mm)
                peaks[k]=[max(mm,peaks[k][0]),max(deg,peaks[k][1])]
    return dict(steps=len(targets),max_error_mm_deg=peaks)


def references(refs,instances,*,manual=False):
    paths=[Path(f).resolve(strict=True) for f in refs]
    files=set(paths)
    need(len({p.name.casefold() for p in files})==len(files),'use uniquely named Pack and Go files')
    # A manual stamp may list each file once. A native study lists each instance.
    names=Counter(p.name for p in paths)
    expected=Counter(instances.values())
    need(names==expected or (manual and names==Counter(expected.keys())),'wrong design references')
    return {p.name:p for p in files}


def exercise(assembly,refs,planfile,revision,out):
    plan=document(planfile.read_bytes())
    cmds=[cmd for cmd,_ in prepare(plan,revision)]
    files={p.resolve() for p in [assembly,*map(Path,refs)]}
    need(len({p.name.casefold() for p in files})==len(files),'use uniquely named Pack and Go files')
    with tempfile.TemporaryDirectory(prefix='sw-trial-') as folder:
        for path in files:
            need(path.suffix.lower() in ('.sldasm','.sldprt'),'resolve native references for trial')
            dst=Path(folder)/path.name
            shutil.copyfile(path,dst)
            need(digest(dst)==digest(path),'trial copy differs')
        path=Path(folder)/assembly.name
        script=Path(__file__).with_name('play.ps1')
        result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-File',script,str(path)],
                              input=json.dumps(cmds).encode(),timeout=420,capture_output=True)
        need(result.returncode==0,'isolated operation failed: '+result.stderr.decode('utf8','replace')[:400])
        raw=document(result.stdout)
    trace=out/'trial.json'
    trace.write_bytes(result.stdout)
    references(refs,raw['files'])
    return assess(plan,raw,revision),trace
