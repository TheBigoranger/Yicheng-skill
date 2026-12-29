"""Functional checks on a frozen design, native trial and synchronized worst-case data."""
import math
from decimal import Decimal, localcontext

import play
from loads import need, rows, scalar


def number(x):
    need(type(x) in (int,float,Decimal),'expected a finite number')
    return scalar(x)


def vector(v):
    need(isinstance(v,list) and len(v)==3,'expected three coordinates')
    return [number(x) for x in v]


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def world(pose,v,point=True):
    # Rotation rows in SolidWorks. Offsets and contact coordinates are in mm.
    return [sum(v[j]*pose[3*j+i] for j in range(3))+(1000*pose[9+i] if point else 0) for i in range(3)]


def clearance(rule,frame):
    base=number(rule['offset_mm'])
    if frame is None:
        need('a' not in rule and 'b' not in rule,'use the assembled trace for a pair of components')
        return base
    a,b=rule['a'],rule['b']
    need(a!=b and {a,b}<=frame.keys(),'identify both contact instances')
    axis=vector(rule['axis_b'])
    need(abs(math.hypot(*axis)-1)<1e-8,'unit direction in local frame B required')
    frame={k:[number(x) for x in frame[k][:12]] for k in (a,b)}
    pa=world(frame[a],vector(rule['point_a_mm']))
    pb=world(frame[b],vector(rule['point_b_mm']))
    direction=world(frame[b],axis,False)
    return base+dot([x-y for x,y in zip(pa,pb)],direction)


def intent(spec,p,revision,cad_sha):
    need(isinstance(spec['stages'],list) and all(isinstance(e,str) and e.strip() for e in spec['stages']),'name the planned phases')
    need(isinstance(spec['cases'],list) and all(isinstance(e,str) and e.strip() for e in spec['cases']),'name the worst-case combinations')
    need(spec['revision']==revision and spec['cad_sha256']==cad_sha,'wrong functional specification revision or CAD digest')
    need(isinstance(spec.get('sample_ticks'),dict),'declare required sample_ticks per step, {} for endpoints only')
    if p is None:
        need(spec['mode']=='part','single part specification required')
        return
    targets=play.prepare(p,revision)
    need(all(spec[k]==p[k] for k in ('configuration','ground','mode')),'working configuration, datum or mode changed')
    for k in ('inputs','moving'):
        need(sorted(p[k])==sorted(spec[k]) and len(set(p[k]))==len(p[k]),k+': changed design roles')
    need(set(spec['instances'])==set(targets[0][1]),'instance map must cover the working assembly')
    need(set(spec.get('configurations',{}))==set(spec['instances']) and
         all(v.strip() for v in spec['configurations'].values()),'specify each component configuration')
    need(len(spec['stages'])==len(targets),'label every step')
    for k in ('mm','deg'):
        need(number(p[k])<=number(spec[k]),k+': do not widen the design tolerance')
    start=dict.fromkeys(p['moving'],[0]*6)
    positions={k:[] for k in p['inputs']}
    probes={}
    rotations=set()
    for i,step in enumerate(p['steps'],1):
        if 'probe' in step:
            k=step['probe']
            probes[i]=(k,[a-b for a,b in zip(step['target'],start.get(k,[0]*6))])
            continue
        for k,v in step['at'].items():
            prev=start[k]
            mm,deg=play.error(play.transform(prev),play.transform(v))
            need(mm<=float(number(spec['pitch_mm']))+1e-9 and deg<=float(number(spec['pitch_deg']))+1e-7 and deg<180-1e-5,
                 f'step {i} {k}: subdivide travel at contacts and reversals')
            if math.dist(prev[3:],v[3:])>=180:
                rotations.add(k)
        k=step['drive']
        v=play.transform(step['at'][k])
        if all(any(e>2*t for e,t in zip(play.error(v,old),(p['mm'],p['deg']))) for old in [play.ZERO,*positions[k]]):
            positions[k].append(v)
        start=step['at']
    for k,pts in positions.items():
        need(len(pts)>=2,k+': include a distinct interior drive position beyond resolution')
    need(rotations<=spec['turns'].keys(),'wrapped angles require signed continuous rotation evidence')
    if p['mode']=='index':
        need(isinstance(spec.get('index'),dict) and spec['index'],'provide signed index targets and tolerances')
        ends=spec.get('cycle_ends')
        drives=[i for i,s in enumerate(p['steps'],1) if 'drive' in s]
        need(isinstance(ends,list) and ends and all(type(i) is int and i in drives for i in ends)
             and sorted(set(ends))==ends and ends[-1]==drives[-1],'declare each cycle end through the last drive')
        need(set(spec.get('index_basis',{}))==set(spec['index']),'declare index reference and reversal policy')
        for k,(axis,goal,tolerance) in spec['index'].items():
            basis=spec['index_basis'][k]
            need(basis['relative_to'] in spec['instances'] and basis['relative_to']!=k and type(basis['monotone']) is bool,
                 'invalid index reference or reversal policy')
            need(k in p['moving'] and type(axis) is int and 1<=axis<=6,'identify indexed output and axis')
            goal,tolerance=number(goal),number(tolerance)
            unit='mm' if axis<=3 else 'deg'
            need(0<tolerance<=number(spec[unit]) and abs(goal)-tolerance>2*number(p[unit]),
                 k+': index target must resolve direction and travel')
            if axis>3:
                for i in ends:
                    v=p['steps'][i-1]['at'][k]
                    need(all(x==0 for j,x in enumerate(v[3:],4) if j!=axis),'off-axis index rotation')
                need(abs(goal)+tolerance<180 and k not in spec['turns'],'use a distinct station below 180 degrees')
    locks=spec['locks']
    need(locks or spec['no_lock'].strip(),'declare locked tests or justify a free mechanism')
    joints=set()
    for lock in locks:
        at=lock['at']
        need(type(at) is int and 1<=at<=len(targets) and ('drive' in p['steps'][at-1] or not p['moving']),
             'identify the loaded lock position')
        directions=[]
        units=[]
        for label in ('reverse','side'):
            i,k,axis,force=lock[label]
            need(type(axis) is int and 1<=abs(axis)<=6,'wrong probe axis')
            unit='N' if abs(axis)<=3 else 'Nmm'
            need(any(r['id']==force and r['kind']=='min' and r['unit']==unit and number(r['limit'])>0
                     and i in r.get('steps',range(1,len(targets)+1)) for r in spec['rules']),
                 label+': require holding '+unit+' in this phase')
            need(type(i) is int and i in probes and i>=at and all('probe' in s for s in p['steps'][at-1+(1 if p['moving'] else 0):i]),
                 label+': test while locked, before release')
            actor,d=probes[i]
            need(k==actor,'wrong probe actor')
            j=abs(axis)-1
            need(d[j]*axis>0 and abs(d[j])>2*(p['mm'] if j<3 else p['deg']) and
                 all(abs(x)<1e-8 for m,x in enumerate(d) if j!=m),label+': probe the specified signed axis')
            directions.append((k,j))
            units.append(unit)
        need(len(set(directions))==2,'use distinct reverse and lateral challenges')
        need(bool(lock.get('exclusive','').strip())!=('joint' in lock),'declare either a lock interlock or a joint load')
        if 'joint' in lock:
            joint=lock['joint']
            need(joint not in joints,'use a separate resultant for each lock phase')
            joints.add(joint)
            rule=next((r for r in spec['rules'] if r['id']==joint),None)
            need(rule and rule['kind']=='resultant' and rule['mode']=='simultaneous' and
                 units[0]==units[1]==rule['unit'] and len(rule['components'])==2,
                 'declare lock interlock or a simultaneous resultant; mixed loads need separate qualification')
            for i in rule.get('steps',[]):
                need(i>=at and all('probe' in s for s in p['steps'][at:i]),'joint load outside locked phase')
            need(rule.get('steps'),'identify combined load steps')



def rotation(spec,plan,raw,groups):
    result={}
    for k,turn in spec['turns'].items():
        axis,angle=turn
        need(k in plan['moving'] and type(axis) is int and 1<=axis<=3 and abs(number(angle))>2*plan['deg'],'invalid continuous turn')
        for case,steps in groups.items():
            last=0
            for i,block in steps.items():
                for row in block:
                    val=scalar(row[k+'_deg'])
                    need(0<=(val-last)*(1 if angle>0 else -1)<180,'reverse or ambiguous rotation; use a denser directed trace')
                    last=val
                delta=[0]*6
                delta[axis+2]=float(((val%360+540)%360)-180)
                a,b=list(map(float,raw['initial'][k])),play.transform(delta)
                goal=[sum(a[3*u+j]*b[3*j+v] for j in range(3)) for u in range(3) for v in range(3)]+[0]*3
                need(play.angle_within(play.error(list(map(float,raw['samples'][i-1]['rebuilt'][k])),goal)[1],plan['deg']),'angle trace and pose disagree')
            need(abs(last-number(angle))<=number(plan['deg']),'wrong cumulative angle')
            result[case+'/'+k]=float(last)
    return result


def relative(a,b,axis):
    # Origin or rotation matrix in the instantaneous coordinate system of B.
    if axis<=3:
        return 1000*dot([a[j]-b[j] for j in (9,10,11)],b[3*(axis-1):3*axis])
    return [dot(a[i:i+3],b[j:j+3]) for i in (0,3,6) for j in (0,3,6)]


def advance(a,b,axis):
    if axis<=3:
        return b-a
    j=axis-4
    x,y=(j+1)%3,(j+2)%3
    def entry(u,v):
        return dot(a[u::3],b[v::3])
    angle=math.degrees(math.atan2(entry(x,y)-entry(y,x),entry(x,x)+entry(y,y)))
    need(abs(angle)<180-1e-5,'subdivide ambiguous relative turn')
    return number(angle)


def station(spec,plan,raw):
    if plan['mode']!='index' and not spec.get('strokes'):
        return {}
    def pose(values):
        return [number(v) for v in values[:12]]
    targets=play.prepare(plan,spec['revision'])
    positions=[]
    at={}
    for step in plan['steps']:
        at=step.get('at',at)
        positions.append(at)
    def commanded(k,i):
        a=pose(raw['initial'][k])
        b=pose(targets[i][1][k])
        delta=positions[i].get(k,(0,0,0))
        return [dot(a[u:u+3],b[v:9:3]) for u in (0,3,6) for v in (0,1,2)]+[a[j]+number(delta[j-9])/1000 for j in (9,10,11)]
    result={}
    for step,k,ref,axis,goal,tol in spec.get('strokes',[]):
        need(type(step) is int and 1<=step<=len(positions) and k in plan['moving'] and
             ref in raw['initial'] and ref!=k and type(axis) is int and 1<=axis<=3,'invalid stroke reference or step')
        goal,tol=number(goal),number(tol)
        need(tol>=0 and abs(goal)>tol,'specify a signed stroke and resolving tolerance in mm')
        zero=relative(pose(raw['initial'][k]),pose(raw['initial'][ref]),axis)
        key=f'{step}/{k}/{ref}/{axis}'
        need(key not in result,'duplicate stroke target')
        result[key]={}
        for phase in ('plan','solved','rebuilt'):
            a,b=[commanded(n,step-1) if phase=='plan' else pose(raw['samples'][step-1][phase][n]) for n in (k,ref)]
            delta=relative(a,b,axis)-zero
            need(abs(delta-goal)<=tol,f'{key}: {phase} stroke {delta.normalize()} mm outside {goal} +/- {tol}')
            result[key][phase]=float(delta)
    if plan['mode']!='index':return result
    for k,(axis,goal,tol) in spec['index'].items():
        goal,tol=number(goal),number(tol)
        basis=spec['index_basis'][k]
        ref=basis['relative_to']
        readings={}
        for phase in ('plan','solved','rebuilt'):
            last=relative(pose(raw['initial'][k]),pose(raw['initial'][ref]),axis)
            net=0
            readings[phase]=[]
            closed=False
            for i,sample in enumerate(raw['samples']):
                if closed and 'drive' in plan['steps'][i]:
                    net=0
                    closed=False
                a,b=[commanded(n,i) if phase=='plan' else pose(sample[phase][n]) for n in (k,ref)]
                now=relative(a,b,axis)
                step=advance(last,now,axis)
                if basis['monotone']:
                    need(step*goal>=0 or (axis>3 and abs(step)<Decimal('1e-13')),f'{k}: reverse index at {phase} step {i+1}')
                net+=step
                last=now
                closed=closed or i+1 in spec['cycle_ends']
                if closed:
                    diff=abs(net-goal)
                    message='plan misses signed index target' if phase=='plan' else 'measured signed index outside target'
                    need(diff<=tol if axis<=3 else play.angle_within(float(diff),float(tol)),
                         f'{k}: {message} at {phase} step {i+1}, got {net.normalize()}')
                    readings[phase].append(float(net))
        result[k]=readings
    return result


def combinations_required(rules,count):
    # A set of pairwise checks cannot replace the full vector at the same step.
    axes={}
    full=set()
    for rule in rules:
        kind=rule['kind']
        if kind=='resultant':
            need(rule['unit'] in ('N','Nmm'),'specify resultant in N or Nmm')
            need(rule.get('angle_deg')==90,'confirm orthogonal load axes with angle_deg=90; qualify oblique loads separately')
        if kind not in ('max','resultant') or rule['unit'] not in ('N','Nmm'):
            continue
        for i in rule.get('steps',range(1,count+1)):
            group=(rule['unit'],i)
            if kind=='max':
                axes.setdefault(group,set()).add(rule['id'])
            else:
                keys=rule['components']
                need(isinstance(keys,list) and 2<=len(keys)<=3 and len(set(keys))==len(keys) and
                     rule['mode'] in ('simultaneous','exclusive') and number(rule['limit'])>0,
                     'specify simultaneous or exclusive orthogonal load components')
                full.add((group,frozenset(keys)))
    need(all(keys<=axes.get(group,set()) for group,keys in full),'component units or phases differ')
    need(all(len(keys)<2 or (group,frozenset(keys)) in full for group,keys in axes.items()),
         'declare resultant limits for the full load vector at each step')


def validate_criteria(spec):
    for key in ('cases','stages'):
        need(isinstance(spec[key],list) and spec[key] and all(isinstance(s,str) and s.strip() for s in spec[key]),
             f'{key}: provide a nonempty list of names')
    need(len(set(spec['cases']))==len(spec['cases']),'use distinct load case names')
    count=len(spec['stages'])
    grids=spec['sample_ticks']
    need(isinstance(grids,dict) and set(grids)<={str(i) for i in range(1,count+1)},'use 1-based sample_ticks keys within stages')
    for key,grid in grids.items():
        ticks=list(map(number,grid)) if isinstance(grid,list) else []
        need(ticks and ticks==sorted(set(ticks)),
             f'step {key}: supply strictly increasing sample_ticks')
    rules=spec['rules']
    need(isinstance(rules,list) and rules,'provide at least one functional limit in rules')
    ids=set()
    for r in rules:
        key=r['id']
        need(key.isidentifier() and key not in ids,'unique measurement ID required')
        ids.add(key)
        number(r['limit'])
        selected=r.get('steps',list(range(1,count+1)))
        need(isinstance(selected,list) and selected and all(type(i) is int and 1<=i<=count for i in selected),
             f'{key}: use 1-based steps within stages')
        phases={spec['stages'][i-1] for i in selected}
        need(all(i in selected for i,v in enumerate(spec['stages'],1) if v in phases),'include all samples in the contact phase')
    combinations_required(rules,count)


def sampling(spec,groups):
    grids=spec['sample_ticks']
    for case,steps in groups.items():
        for i,block in steps.items():
            if str(i) not in grids:
                need(len(block)==1,'declare required sample_ticks for dense measurements')
                continue
            required=grids[str(i)]
            need(all('tick' in row for row in block),'missing required sample clock')
            actual={scalar(row['tick']) for row in block}
            need(set(map(number,required))<=actual,f'{case}/{i}: missing required sample tick')


def evaluate(spec,source,plan=None,raw=None):
    with localcontext(prec=512):
        return evaluate_cycle(spec,source,plan,raw)


def evaluate_cycle(spec,source,plan,raw):
    validate_criteria(spec)
    if plan is not None:
        need(raw['files']==spec['instances'],'component file changed for an instance')
        need(raw.get('configurations')==spec['configurations'],'component configuration changed')
        count=len(plan['steps'])
    else:
        count=len(spec['stages'])
    need(count==len(spec['stages']),'label every step')
    groups={k:{} for k in spec['cases']}
    for row in rows(source):
        case,i=row['case'],int(row['step'])
        need(row['revision']==spec['revision'] and row['cad_sha256']==spec['cad_sha256'],'stale physical measurements')
        need(case in groups and 1<=i<=count and row['stage']==spec['stages'][i-1],'unexpected load case or phase')
        if plan:
            need(row.get('setup_sha256')==spec['_stamp'],'stale measurement setup: check references, design and plan')
        bucket=groups[case]
        need(i==len(bucket)+1 or i==len(bucket),'out of order or missing stage')
        block=bucket.setdefault(i,[])
        clocks=[v for k,v in row.items() if k.endswith(('_tick','_ms'))]
        if block or 'tick' in row or clocks:
            need('tick' in row,'provide a common tick for dense measurements')
            tick=scalar(row['tick'])
            need(not block or tick>scalar(block[-1]['tick']),'repeated or reversed sample tick')
            need(all(scalar(v)==tick for v in clocks),'unsynchronized sample tick')
        block.append(row)
    need(all(len(g)==count for g in groups.values()),'missing worst case or incomplete cycle')
    sampling(spec,groups)
    turns=rotation(spec,plan,raw,groups) if plan else {}
    result={}
    kinds=set()
    friction=False
    preload=False
    rules=spec['rules']
    indexed=station(spec,plan,raw) if plan else {}
    required_joint={}
    for lock in spec.get('locks',[]):
        if 'joint' in lock:
            required_joint[lock['joint']]=[number(next(r['limit'] for r in rules if r['id']==lock[k][3]))
                                           for k in ('reverse','side')]
    for rule in rules:
        key,kind=rule['id'],rule['kind']
        fields={'gap':'a b point_a_mm point_b_mm axis_b offset_mm included','hold':'faces preload_mm included',
                'return':'faces','start':'faces','min':'unit','max':'unit','resultant':'unit angle_deg mode components'}
        extra=set(rule)-set(('id kind limit steps strict '+fields.get(kind,'')).split())
        need(not extra,f'{key}: unsupported {kind} fields {sorted(extra)}')
        kinds.add(kind)
        lower=kind in ('gap','hold','return','min')
        need(lower or kind in ('start','max','resultant'),'unknown criterion '+kind)
        limit=number(rule['limit'])
        if kind in ('start','hold','return','gap'):
            need(limit>=0 and (limit>0 or kind in ('return','gap')),'invalid functional threshold')
        selected=rule.get('steps',list(range(1,count+1)))
        worst=None
        preload_min=0
        need(type(rule.get('strict',False)) is bool,'strict must be Boolean')
        strict=(kind in ('return','gap') and limit==0) or rule.get('strict',False)
        for case,steps in groups.items():
            observed_joint=set()
            for i in selected:
                geometry=0
                if kind=='gap':
                    frames=[raw['samples'][i-1][s] for s in ('solved','rebuilt')] if raw else [None]
                    solved=[clearance(rule,f) for f in frames]
                    geometry=min(solved)
                    scale=max([1,abs(number(rule['offset_mm'])),*map(abs,solved)])
                    if raw:
                        for frame in frames:
                            for pair in ('a','b'):
                                scale=max(scale,*map(abs,vector(rule['point_'+pair+'_mm'])),
                                          *(1000*abs(number(x)) for x in frame[rule[pair]][9:12]))
                    resolution=scalar(64*math.ulp(float(scale))) if raw else 0
                for j,row in enumerate(steps[i],1):
                    def read(name):
                        v=scalar(row[key+'_'+name])
                        need(v>=0,'use nonnegative loss and force magnitudes')
                        return v
                    def losses():
                        fit,flex=read('fit_mm'),read('flex_mm')
                        for item,x in [('fit',fit),('flex',flex)]:
                            need(item not in rule.get('included',[]) or x==0,key+': do not subtract losses already in the measured pose')
                        return fit+flex
                    required=None
                    if kind=='gap':
                        gap=geometry
                        column=key+'_measured_mm'
                        if len(steps[i])>1 or column in row:
                            need(column in row,key+': provide geometry synchronized to every dense sample')
                            gap=scalar(row[column])
                            if j==len(steps[i]):
                                need(abs(gap-solved[-1])<=resolution,key+': geometry differs from rebuilt endpoint')
                                gap=min(gap,geometry)
                        value=gap-losses()
                        if strict and 0<value-limit<=resolution:
                            raise ValueError(key+': clearance unresolved at transform precision')
                    elif kind in ('hold','return','start'):
                        faces=rule['faces']
                        need(type(faces) is int and faces>=int(kind!='return'),'specify loaded friction interfaces')
                        if 'preload_mm' in rule:
                            need(kind=='hold' and faces==1,'linear preload model applies to one holding face')
                            need(key+'_normal1_N' not in row,'choose measured normal force or preload, not both')
                            preload=True
                            loss=losses()
                            rate=read('mu1')*read('rate_N_per_mm')
                            need(rate>0,key+': cannot retain by friction with zero stiffness or friction')
                            contact=rate*max(0,number(rule['preload_mm'])-loss)
                            required=loss+limit/rate
                        else:
                            contact=sum(read(f'mu{n}')*read(f'normal{n}_N') for n in range(1,faces+1))
                        friction |= faces>0
                        value=contact
                        if kind!='hold':
                            value+=read('resist_N')
                        if kind=='return':
                            value=read('drive_N')-value
                    else:
                        unit=rule['unit']
                        need(unit.strip(),'specify measurement unit')
                        if kind=='resultant':
                            need('tick' in row,'provide a common tick for simultaneous load measurements')
                            axes=rule['components']
                            clocks=[s for s in ('_tick','_ms') if any(c+s in row for c in axes)]
                            need(not clocks or len(clocks)==1 and all(c+clocks[0] in row for c in axes),
                                 'incomplete or mixed component clocks; export one time base per vector')
                            components=[scalar(row[c+'_'+unit]) for c in axes]
                            active=sum(v!=0 for v in components)
                            need(all(v>=0 for v in components),'use component magnitudes')
                            if rule['mode']=='exclusive':
                                need(active<=1,'interlocked loads overlap')
                                observed_joint.update((i,c) for c,v in zip(rule['components'],components) if v)
                            elif active==len(components) and all(x>=y for x,y in zip(components,required_joint.get(key,[]))):
                                observed_joint.add(i)
                            square=sum(v*v for v in components)
                            need(square<=limit*limit and (not strict or square<limit*limit),
                                 f'{key}: failed resultant {square.sqrt():.30g} {unit} at {case}/{i}/{j}; '
                                 f'squared excess {(square-limit*limit).normalize()} {unit}^2')
                            value=square.sqrt()
                        else:
                            value=scalar(row[key+'_'+unit])
                    if required is not None:
                        preload_min=max(preload_min,required)
                    margin=value-limit if lower else limit-value
                    if worst is None or margin<worst['margin']:
                        worst=dict(actual=value,limit=limit,margin=margin,case=case,step=i,row=j)
                        if 'tick' in row:
                            worst['tick']=row['tick']
            if kind=='resultant':
                if rule['mode']=='simultaneous':
                    need(observed_joint==set(selected),case+': missing simultaneous load observations at the required levels')
                else:
                    need(observed_joint=={(i,c) for i in selected for c in rule['components']},
                         case+': test each interlocked direction separately')
        if preload_min:
            worst['preload_min_mm']=preload_min
        if kind=='gap':
            worst['shortfall_mm']=max(0,-worst['margin'])
        passed=worst['margin']>0 if strict else worst['margin']>=0
        if float(worst['actual'])==float(limit) and worst['margin']!=0:
            worst.update(exact_actual=str(worst['actual']),exact_limit=str(limit))
        worst={k:float(v) if isinstance(v,Decimal) else v for k,v in worst.items()}
        need(passed, f'{key}: failed {kind} {worst}')
        result[key]=worst
    for hazard,covered in [('fit',preload or 'gap' in kinds),('flex',preload or 'gap' in kinds),('friction',friction)]:
        need(covered or spec['na'][hazard].strip(),hazard+': measure or justify non-applicability')
    return dict(criteria=result,turns=turns,stations=indexed)
