"""Functional checks on a frozen design, native trial and synchronized worst-case data."""
import math
from decimal import Decimal, localcontext

import play
from loads import need, rows, scalar

LOAD_UNITS=('N','Nmm')


def number(x):
    need(type(x) in (int,float,Decimal),'expected a finite number')
    return scalar(x)


def meets_limit(value,relation,limit,*,tolerance=0):
    """Apply a structured comparison to an entire tolerance band."""
    if relation=='minimum':return value-tolerance>=limit
    if relation=='greater':return value-tolerance>limit
    if relation=='maximum':return value+tolerance<=limit
    if relation=='less':return value+tolerance<limit
    return False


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


def part_configuration(spec):
    name=spec.get('configuration')
    need(isinstance(name,str) and name.strip() and
         ('configurations' not in spec or spec['configurations']=={'part':name}),
         'declare one consistent part configuration')
    return name


def travel(spec):
    moving,inputs=spec['moving'],spec['inputs']
    for names in (moving,inputs):
        need(isinstance(names,list) and all(isinstance(k,str) and k.strip() for k in names)
             and len(names)==len(set(names)),'list each moving instance and input once')
    need(isinstance(spec['ground'],str) and spec['ground'].strip() and spec['ground'] not in moving and
         set(inputs)<=set(moving) and bool(inputs)==bool(moving)==(spec['mode']!='rigid'),'invalid mechanism roles')
    need(all(number(spec[k])>0 for k in ('mm','deg','pitch_mm','pitch_deg')) and spec['deg']<90,
         'provide positive tolerances and step limits')
    need(isinstance(spec['turns'],dict) and isinstance(spec['strokes'],list),'declare turns and strokes')
    approved=set()
    for k,(axis,angle) in spec['turns'].items():
        need(k in moving and type(axis) is int and 1<=axis<=3 and abs(number(angle))>2*number(spec['deg']),
             'invalid continuous turn')
        if spec['mode']=='return':
            need(abs((number(angle)%360+540)%360-180)<=number(spec['deg']),'use strokes for a returning lever')
        approved.add(k)
    count=len(spec['stages'])
    if spec['mode']=='index' or 'cycle_ends' in spec:
        ends=spec.get('cycle_ends')
        need(isinstance(ends,list) and ends and all(type(i) is int and 1<=i<=count for i in ends)
             and ends==sorted(set(ends)),'identify increasing cycle ends')
    if spec['mode']=='index':
        need(isinstance(spec['index'],dict) and spec['index'] and set(spec['index_basis'])==set(spec['index']),
             'declare index targets, reference and reversal policy')
        for k,(axis,goal,tolerance) in spec['index'].items():
            basis=spec['index_basis'][k]
            ref=basis['relative_to']
            need(k in moving and type(axis) is int and 1<=axis<=6 and isinstance(ref,str) and ref.strip()
                 and ref!=k and type(basis['monotone']) is bool,'invalid index actor, axis or reference')
            unit='mm' if axis<=3 else 'deg'
            need(0<number(tolerance)<=number(spec[unit]) and abs(number(goal))>number(tolerance),
                 k+': index target must resolve direction and travel')
            if axis>3:
                need(abs(goal)+tolerance<180 and k not in spec['turns'],'use a distinct station below 180 degrees')
            if ref not in moving:
                approved.add(k)
    seen=set()
    for step,k,ref,axis,goal,tol in spec['strokes']:
        need(type(step) is int and 1<=step<=count and k in moving and isinstance(ref,str) and ref.strip()
             and ref!=k and type(axis) is int and 1<=axis<=6,'invalid stroke actor, reference, axis or step')
        key=(step,k,ref,axis)
        need(key not in seen,'duplicate stroke target')
        seen.add(key)
        unit='mm' if axis<=3 else 'deg'
        need(0<=number(tol)<=number(spec[unit]) and abs(number(goal))>number(tol),'invalid signed stroke or tolerance')
        if axis>3:
            need(tol>0 and abs(goal)+tol<180,'use a positive angular tolerance and stroke below 180 degrees')
        if ref not in moving:
            approved.add(k)
    need(set(inputs)<=approved,'approve travel of each input relative to a fixed datum with strokes, index or turns')


def intent(spec,p,revision,cad_sha):
    need(isinstance(spec['stages'],list) and all(isinstance(e,str) and e.strip() for e in spec['stages']),'name the planned phases')
    need(isinstance(spec['cases'],list) and all(isinstance(e,str) and e.strip() for e in spec['cases']),'name the worst-case combinations')
    need(spec['revision']==revision and spec['cad_sha256']==cad_sha,'wrong functional specification revision or CAD digest')
    need(isinstance(spec.get('sample_ticks'),dict),'declare required sample_ticks per step, {} for endpoints only')
    if p is None:
        need(spec['mode']=='part','single part specification required')
        part_configuration(spec)
        return
    travel(spec)
    targets=play.prepare(p,revision)
    need(all(spec[k]==p[k] for k in ('configuration','ground','mode')),'working configuration, datum or mode changed')
    for k in ('inputs','moving'):
        need(sorted(p[k])==sorted(spec[k]) and len(set(p[k]))==len(p[k]),k+': changed design roles')
    need(set(spec['instances'])==set(targets[0][1]),'instance map must cover the working assembly')
    need(set(spec.get('configurations',{}))==set(spec['instances']) and
         all(v.strip() for v in spec['configurations'].values()),'specify each component configuration')
    need(len(spec['stages'])==len(targets),'label every step')
    for step,k,ref,axis,goal,tol in spec['strokes']:
        need(ref in spec['instances'],'unknown stroke reference')
        if ref not in p['moving']:
            unit='mm' if axis<=3 else 'deg'
            need(abs(number(goal))-number(tol)>2*number(p[unit]),f'{k}: unresolved stroke at step {step}')
            # Local projection needs the saved datum pose. Reject insufficient excursion even before opening CAD.
            distance,angle=play.error(play.ZERO,targets[step-1][1][k])
            need(distance+1e-9>=float(abs(goal)-tol) if axis<=3 else
                 play.angle_within(abs(angle-float(abs(goal))),tol),f'{k}: plan misses approved stroke at step {step}')
    for k in ('mm','deg'):
        need(number(p[k])<=number(spec[k]),k+': do not widen the design tolerance')
    for k,steps in spec.get('_away_at',{}).items():
        for step in steps:
            need(not at_home(play.ZERO,targets[step-1][1][k],spec),f'{k}: plan forbidden return at step {step}')
    for k,steps in spec.get('_returns_at',{}).items():
        for step in steps:
            need(at_home(play.ZERO,targets[step-1][1][k],p),
                 f'{k}: plan missing requested return at step {step}')
    for k,lo,hi in spec.get('_return_windows',[]):
        need(any('drive' in p['steps'][i-1] and at_home(play.ZERO,targets[i-1][1][k],p) for i in range(lo,hi)),
             f'{k}: plan missing intermediate return before step {hi}')
    for step,k,ref,*_ in spec.get('_step_turns',[]):
        previous=targets[step-2][1] if step>1 else dict.fromkeys((k,ref),play.ZERO)
        current=targets[step-1][1]
        check_relative_step(k,'plan',step,previous[k],previous[ref],current[k],current[ref])
    start=dict.fromkeys(p['moving'],[0]*6)
    positions={k:[] for k in p['inputs']}
    probes={}
    rotations=set()
    for i,step in enumerate(p['steps'],1):
        if 'probe' in step:
            k=step['probe']
            probes[i]=(k,start.get(k,[0]*6),step['target'])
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
    indexed={k for k,(axis,_,_) in spec.get('index',{}).items() if axis>3}
    need(rotations<=spec['turns'].keys()|indexed,'wrapped angles require signed continuous rotation evidence')
    for k,(axis,angle) in spec['turns'].items():
        turn_path(k,axis,angle,p,'plan',spec=spec)
    if 'cycle_ends' in spec:
        ends=spec['cycle_ends']
        drives=[i for i,s in enumerate(p['steps'],1) if 'drive' in s]
        need(set(ends)<=set(drives) and ends[-1]==drives[-1],'declare each cycle end through the last drive')
        if p['mode']=='return':
            need(all(targets[i-1][1][k]==play.ZERO for i in ends for k in p['moving']),
                 'return every moving instance at each declared cycle end')
    if p['mode']=='index':
        for k,(axis,goal,tolerance) in spec['index'].items():
            basis=spec['index_basis'][k]
            need(basis['relative_to'] in spec['instances'],'unknown index reference')
            goal,tolerance=number(goal),number(tolerance)
            unit='mm' if axis<=3 else 'deg'
            need(abs(goal)-tolerance>2*number(p[unit]),
                 k+': index target must resolve direction and travel')
    joint_limits(spec)
    for lock in spec['locks']:
        at=lock['at']
        need('drive' in p['steps'][at-1] or not p['moving'],'identify the loaded lock position')
        for label in ('reverse','side'):
            i,k,axis,_=lock[label]
            need(i in probes and all('probe' in s for s in p['steps'][at-1+(1 if p['moving'] else 0):i]),
                 label+': test while locked, before release')
            actor,before,after=probes[i]
            need(k==actor,'wrong probe actor')
            j=abs(axis)-1
            delta=[a-b for a,b in zip(after[:3],before[:3])]
            a,b=play.transform(before),play.transform(after)
            if j<3:
                distance,error=delta[j],play.error(a,b)[1]
            else:
                distance=advance(a,b,abs(axis))
                error=angular_error(a,b,abs(axis),distance)
            need(distance*axis>0 and abs(distance)>2*(p['mm'] if j<3 else p['deg']) and error<1e-8 and
                 all(abs(x)<1e-8 for m,x in enumerate(delta) if j!=m),label+': probe the specified signed axis')
        if 'joint' in lock:
            rule=next(r for r in spec['rules'] if r['id']==lock['joint'])
            for i in rule.get('steps',[]):
                need(i>=at and all('probe' in s for s in p['steps'][at:i]),'joint load outside locked phase')



def check_cycles(spec,k,trace,phase,tolerance):
    for step,(expected,limit) in spec.get('_turns_at',{}).get(k,{}).items():
        i=int(step)
        need(i in trace and play.angle_within(float(abs(trace[i]-number(expected))),limit),
             f'{k}: {phase} step {i} missed cumulative turn')
    per_cycle=spec.get('_turns_per_cycle',{}).get(k)
    if per_cycle is None:
        return
    previous=0
    for n,i in enumerate(spec['cycle_ends'],1):
        current=trace[i]
        goal=number(per_cycle)
        for error in (current-previous-goal,current-n*goal):
            need(play.angle_within(float(abs(error)),tolerance),f'{k}: {phase} cycle {n} missed signed turn')
        previous=current


def turn_path(k,axis,angle,plan,phase,raw=None,*,spec=None):
    """Unwrap one motion trace independently, without using measured CSV revolution counts."""
    start=previous=play.ZERO if phase=='plan' else raw['initial'][k]
    goal=number(angle)
    last_drive=max(i for i,s in enumerate(plan['steps']) if 'drive' in s)
    net=0
    path=[]
    for i,step in enumerate(plan['steps']):
        if phase=='plan':
            now=play.transform(step['at'][k]) if 'drive' in step else previous
        else:
            now=raw['samples'][i][phase][k]
        delta=advance(previous,now,axis+3)
        label=f'{k}: {phase} step {i+1}'
        need(delta*goal>=0 or abs(delta)<Decimal('1e-13'),label+': reverse turn')
        need(play.angle_within(angular_error(previous,now,axis+3,delta),plan['deg']),label+': off-axis turn')
        net+=delta
        if i>=last_drive:
            need(play.angle_within(float(abs(net-goal)),plan['deg']) and
                 play.angle_within(angular_error(start,now,axis+3,goal),plan['deg']),label+': missed cumulative angle')
        path.append((net,now))
        previous=now
    if spec and (k in spec.get('_turns_per_cycle',{}) or k in spec.get('_turns_at',{})):
        check_cycles(spec,k,{i:v for i,(v,_) in enumerate(path,1)},phase,plan['deg'])
    return path


def rotation(spec,plan,raw,groups):
    result={}
    for k,turn in spec['turns'].items():
        axis,angle=turn
        need(k in plan['moving'] and type(axis) is int and 1<=axis<=3 and abs(number(angle))>2*plan['deg'],'invalid continuous turn')
        last_drive=max(i for i,s in enumerate(plan['steps'],1) if 'drive' in s)
        paths={phase:turn_path(k,axis,angle,plan,phase,raw,spec=spec) for phase in ('plan','solved','rebuilt')}
        for case,steps in groups.items():
            last=0
            trace={}
            for i,block in steps.items():
                previous=last
                for row in block:
                    val=scalar(row[k+'_deg'])
                    need(0<=(val-last)*(1 if angle>0 else -1)<180,'reverse or ambiguous rotation; use a denser directed trace')
                    last=val
                trace[i]=last
                need(abs(last-previous)<180,'subdivide the modeled turn, not just the measurement table')
                for phase,path in paths.items():
                    net,now=path[i-1]
                    start=play.ZERO if phase=='plan' else raw['initial'][k]
                    need(play.angle_within(float(abs(net-last)),plan['deg']) and
                         play.angle_within(angular_error(start,now,axis+3,last),plan['deg']),
                         f'{k}: {phase} step {i} disagrees with the cumulative angle trace')
                if i>=last_drive:
                    need(abs(last-number(angle))<=number(plan['deg']),'wrong cumulative angle')
            check_cycles(spec,k,trace,'csv '+case,plan['deg'])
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
        return dot(a[u:9:3],b[v:9:3])
    angle=math.degrees(math.atan2(entry(x,y)-entry(y,x),entry(x,x)+entry(y,y)))
    need(abs(angle)<180-1e-5,'subdivide ambiguous relative turn')
    return number(angle)


def angular_error(start,now,axis,goal):
    """Full orientation error after turning about the stated axis in the reference frame."""
    angle=(number(goal)%360+540)%360-180
    rotation=play.transform([angle if j==axis else 0 for j in range(1,7)])
    initial=list(map(float,start[:9]))
    expected=[dot(initial[u:u+3],rotation[v:9:3]) for u in (0,3,6) for v in (0,1,2)]
    return play.error(list(map(float,now[:9])),expected)[1]


def check_relative_step(k,phase,step,prior_a,prior_b,a,b):
    # Two individually resolved rotations can wrap the relative angle by a full turn.
    sweep=play.error(prior_a,a)[1]+play.error(prior_b,b)[1]
    need(sweep<180-1e-5,f'{k}: subdivide ambiguous relative turn at {phase} step {step}')


def at_home(initial,pose,plan):
    mm,deg=play.error(initial,pose)
    # Account for metre/mm conversion and subtracting two absolute coordinates.
    limit=float(plan['mm'])
    rounding=math.ulp(limit)*2+1000*sum(math.ulp(abs(v)) for v in (*initial[9:12],*pose[9:12]))
    return mm<=limit+rounding and play.angle_within(deg,plan['deg'])


def cycle_travel(frame,phase,lo,hi,peak,k,ref,axis,goal,tol):
    """Check the excursion from the actual cycle start in this record."""
    goal,tol=number(goal),number(tol)
    sign=1 if goal>0 else -1
    a,b=frame(k,lo-1,phase),frame(ref,lo-1,phase)
    start=previous=relative(a,b,axis)
    net=0
    for i in range(lo,hi):
        x,y=frame(k,i,phase),frame(ref,i,phase)
        if axis>3:check_relative_step(k,phase,i+1,a,b,x,y)
        now=relative(x,y,axis)
        delta=advance(previous,now,axis)
        net+=delta
        label=f'{k}: {phase} cycle action at step {i+1}'
        epsilon=Decimal('1e-13') if axis>3 else 0
        need(sign*net<=abs(goal)+tol+epsilon,label+' exceeds approved excursion')
        if i<peak:
            need(sign*delta>=-epsilon,label+' reverses before the working point')
            if axis>3:
                need(play.angle_within(angular_error(start,now,axis,goal if i+1==peak else net),tol),
                     label+' misses the signed orientation')
        if i+1==peak:
            need(abs(net-goal)<=tol+epsilon,label+' misses travel from cycle start')
            measured=float(net)
        a,b,previous=x,y,now
    return measured


def station(spec,plan,raw):
    travel(spec)
    if not any(spec.get(key) for key in ('cycle_ends','strokes','_final_returns','_away_at','_return_windows','_travel_limits')):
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
    def frame(k,i,phase):
        if i==-1:return pose(raw['initial'][k])
        return commanded(k,i) if phase=='plan' else pose(raw['samples'][i][phase][k])

    result={}
    ranges={}
    for step,k,ref,axis,goal,tol in spec.get('strokes',[])+spec.get('_zero_angles',[])+spec.get('_zero_moves',[]):
        goal,tol=number(goal),number(tol)
        zero=relative(pose(raw['initial'][k]),pose(raw['initial'][ref]),axis)
        key=f'{step}/{k}/{ref}/{axis}'
        # A tolerance at home never expands the approved range of the working stroke.
        if goal and k in spec['inputs'] and ref not in spec['moving'] and not (
                axis>3 and (k in spec['turns'] or spec.get('index',{}).get(k,[0])[0]>3)):
            home=number(plan['mm' if axis<=3 else 'deg'])
            lo,hi=ranges.get((k,ref,axis),(-home,home))
            ranges[k,ref,axis]=min(lo,goal-tol),max(hi,goal+tol)
        result[key]={}
        for phase in ('plan','solved','rebuilt'):
            a,b=[frame(n,step-1,phase) for n in (k,ref)]
            now=relative(a,b,axis)
            delta=advance(zero,now,axis)
            if axis<=3:
                need(abs(delta-goal)<=tol,f'{key}: {phase} stroke {delta.normalize()} mm outside {goal} +/- {tol}')
            else:
                error=angular_error(zero,now,axis,goal)
                need(play.angle_within(error,tol),f'{key}: {phase} angular stroke error {error} deg exceeds {tol}')
            result[key][phase]=float(delta)
    # Two in-tolerance endpoints can still miss the required step change.
    for step,k,ref,axis,goal,tol in spec.get('_step_turns',[])+spec.get('_step_moves',[]):
        key=f'delta/{step}/{k}/{ref}/{axis}'
        result[key]={}
        for phase in ('plan','solved','rebuilt'):
            prior_a,prior_b=[frame(n,step-2,phase) for n in (k,ref)]
            a,b=[frame(n,step-1,phase) for n in (k,ref)]
            if axis>3:check_relative_step(k,phase,step,prior_a,prior_b,a,b)
            before,now=relative(prior_a,prior_b,axis),relative(a,b,axis)
            delta=advance(before,now,axis)
            if axis<=3:
                need(abs(delta-goal)<=tol,f'{key}: {phase} move {delta.normalize()} mm outside {goal} +/- {tol}')
            else:
                need(play.angle_within(angular_error(before,now,axis,goal),tol),
                     f'{key}: {phase} directional turn misses {goal} +/- {tol} deg')
            result[key][phase]=float(delta)
    for peak,k,ref,axis,goal,tol in spec.get('_cycle_moves',[]):
        ends=spec['cycle_ends']
        lo,hi=next((a,b) for a,b in zip([0,*ends],ends) if a<peak<=b)
        result[f'cycle/{peak}/{k}/{ref}/{axis}']={
            phase:cycle_travel(frame,phase,lo,hi,peak,k,ref,axis,goal,tol)
            for phase in ('plan','solved','rebuilt')}
    # A signed input stroke bounds its declared projection, not the norm of an off-centre lever.
    for (k,ref,axis),(lo,hi) in ranges.items():
        zero=relative(pose(raw['initial'][k]),pose(raw['initial'][ref]),axis)
        for phase in ('plan','solved','rebuilt'):
            for i in range(len(targets)):
                now=relative(frame(k,i,phase),frame(ref,i,phase),axis)
                value=advance(zero,now,axis)
                error=max(lo-value,value-hi,0)
                need(error==0 if axis<=3 else float(error)<=math.degrees(4*math.ulp(1.0)),
                     f'{k}: {phase} step {i+1} exceeds approved stroke on axis {axis}')
    # Check every sampled pose, including followers and moving reference frames.
    for k,limits in spec.get('_travel_limits',{}).items():
        for ref,axis,each,numeric,sign,op,bound in limits:
            for phase in ('plan','solved','rebuilt'):
                a,b=frame(k,-1,phase),frame(ref,-1,phase)
                previous=relative(a,b,axis)
                net=0
                closed=False
                for i,step in enumerate(plan['steps']):
                    if closed and 'drive' in step:
                        net-=end_net
                        closed=False
                    x,y=frame(k,i,phase),frame(ref,i,phase)
                    if axis>3:check_relative_step(k,phase,i+1,a,b,x,y)
                    now=relative(x,y,axis)
                    net+=advance(previous,now,axis)
                    a,b,previous=x,y,now
                    if each and i+1 in spec['cycle_ends']:
                        closed=True
                        end_net=net
                    if not numeric and sign and (net<0)!=(sign=='-'):continue
                    measured=net if numeric else abs(net)
                    # Snap round-off at an angular boundary before applying < versus <=.
                    if axis>3 and abs(measured-bound)<=math.degrees(4*math.ulp(1.0))*(i+1):
                        measured=bound
                    need(meets_limit(measured,op,bound),
                         f'{k}: {phase} step {i+1} exceeds the approved travel limit')
    def home_at(k,i,phase):
        return at_home(play.pose(raw['initial'][k]),list(map(float,frame(k,i-1,phase))),plan)
    def returned(k,steps,scope):
        for phase in ('plan','solved','rebuilt'):
            for i in steps:
                need(home_at(k,i,phase),f'{k}: {phase} missing {scope} return at step {i}')
    for k,lo,hi in spec.get('_return_windows',[]):
        possible=[i for i in range(lo,hi) if 'drive' in plan['steps'][i-1]]
        for phase in ('plan','solved','rebuilt'):
            possible=[i for i in possible if home_at(k,i,phase)]
            need(possible,f'{k}: {phase} missing common intermediate return before step {hi}')
    returns=spec['moving'] if plan['mode']=='return' and spec.get('cycle_ends') else spec.get('_cycle_returns',[])
    for k in returns:returned(k,spec['cycle_ends'],'cycle')
    for k,steps in spec.get('_returns_at',{}).items():returned(k,steps,'requested')
    for k,steps in spec.get('_away_at',{}).items():
        for i in steps:
            for phase in ('plan','solved','rebuilt'):
                need(not at_home(play.pose(raw['initial'][k]),list(map(float,frame(k,i-1,phase))),spec),
                     f'{k}: {phase} forbidden return at step {i}')
    if spec.get('_final_returns'):
        last=max(i for i,s in enumerate(plan['steps'],1) if 'drive' in s)
        for k in spec['_final_returns']:returned(k,range(last,len(targets)+1),'final')
    if plan['mode']!='index':return result
    for k,(axis,goal,tol) in spec['index'].items():
        goal,tol=number(goal),number(tol)
        basis=spec['index_basis'][k]
        ref=basis['relative_to']
        final_total=spec.get('_index_totals',{}).get(k)
        intermediate=spec.get('_index_at',{}).get(k,{})
        readings={}
        for phase in ('plan','solved','rebuilt'):
            home=start=last=relative(pose(raw['initial'][k]),pose(raw['initial'][ref]),axis)
            net=total=0
            readings[phase]=[]
            closed=False
            prior_a,prior_b=pose(raw['initial'][k]),pose(raw['initial'][ref])
            for i in range(len(targets)):
                if closed and 'drive' in plan['steps'][i]:
                    # Probe displacement belongs to the change since the frozen cycle end.
                    start=endpoint
                    net-=end_net
                    closed=False
                a,b=[frame(n,i,phase) for n in (k,ref)]
                if axis>3:
                    check_relative_step(k,phase,i+1,prior_a,prior_b,a,b)
                    prior_a,prior_b=a,b
                now=relative(a,b,axis)
                step=advance(last,now,axis)
                if basis['monotone']:
                    need(step*goal>=0 or (axis>3 and abs(step)<Decimal('1e-13')),f'{k}: reverse index at {phase} step {i+1}')
                net+=step
                total+=step
                required_total=final_total if i+1>=spec['cycle_ends'][-1] else intermediate.get(str(i+1))
                if required_total:
                    expected,limit=map(number,required_total)
                    error=abs(total-expected)
                    if axis>3:
                        error=max(float(error),angular_error(home,now,axis,expected))
                    need(error<=limit if axis<=3 else play.angle_within(error,limit),
                         f'{k}: {phase} cumulative index outside target at step {i+1}')
                last=now
                closed=closed or i+1 in spec['cycle_ends']
                if axis>3:
                    error=angular_error(start,now,axis,goal if closed else net)
                    need(play.angle_within(error,tol),f'{k}: {phase} local index rotation error {error} deg at step {i+1}')
                if closed:
                    diff=abs(net-goal)
                    message='plan misses signed index target' if phase=='plan' else 'measured signed index outside target'
                    need(diff<=tol if axis<=3 else play.angle_within(float(diff),float(tol)),
                         f'{k}: {message} at {phase} step {i+1}, got {net.normalize()}')
                    if i+1 in spec['cycle_ends']:
                        endpoint,end_net=now,net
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
            need(rule['unit'] in LOAD_UNITS,'specify resultant in N or Nmm')
            need(rule.get('angle_deg')==90,'confirm orthogonal load axes with angle_deg=90; qualify oblique loads separately')
        if kind not in ('max','resultant') or rule['unit'] not in LOAD_UNITS:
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


def joint_limits(spec):
    rules={r['id']:r for r in spec['rules']}
    required={}
    count=len(spec['stages'])
    if 'locks' in spec:
        need(isinstance(spec['locks'],list) and (spec['locks'] or
             isinstance(spec.get('no_lock'),str) and spec['no_lock'].strip()),'declare locked tests or justify no_lock')
    for lock in spec.get('locks',[]):
        at=lock['at']
        need(type(at) is int and 1<=at<=count,'identify the loaded lock position')
        directions=set()
        for label in ('reverse','side'):
            i,k,axis,force=lock[label]
            need(type(axis) is int and 1<=abs(axis)<=6,'wrong probe axis')
            unit='N' if abs(axis)<=3 else 'Nmm'
            lower=rules.get(force)
            need(type(i) is int and at<=i<=count and lower and lower['kind']=='min' and lower['unit']==unit
                 and number(lower['limit'])>0 and i in lower.get('steps',range(1,count+1)),
                 label+': require holding '+unit+' in this phase')
            directions.add((k,abs(axis)))
        need(len(directions)==2,'use distinct reverse and lateral challenges')
        need(bool(lock.get('exclusive','').strip())!=('joint' in lock),'declare either a lock interlock or a joint load')
        if 'joint' not in lock:
            need('components' not in lock,'component mapping requires a joint load')
            continue
        joint=lock['joint']
        rule=rules.get(joint)
        need(joint not in required and rule and rule['kind']=='resultant' and rule['mode']=='simultaneous',
             'use a separate simultaneous resultant for each lock phase')
        need(rule.get('steps') and min(rule['steps'])>=at,'identify combined load steps')
        binding=lock.get('components')
        need(isinstance(binding,dict) and set(binding)=={'reverse','side'} and
             len(rule['components'])==2 and len(set(binding.values()))==2 and
             set(binding.values())==set(rule['components']),
             'map reverse and side to distinct joint component IDs in lock.components')
        required[joint]={}
        for direction,component in binding.items():
            lower=rules[lock[direction][3]]
            need(lower['unit']==rule['unit'],direction+': wrong joint component unit')
            required[joint][component]=(number(lower['limit']),lower.get('strict',False))
        need(abs(lock['reverse'][2])!=abs(lock['side'][2]),'joint loads require orthogonal probe axes')
    return required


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
    fields={'gap':'a b point_a_mm point_b_mm axis_b offset_mm included','hold':'faces preload_mm included',
            'return':'faces','start':'faces','min':'unit','max':'unit','resultant':'unit angle_deg mode components'}
    ids=set()
    losses=friction=False
    for r in rules:
        key,kind=r.get('id'),r.get('kind')
        need(isinstance(key,str) and key.isidentifier() and key not in ids,'unique measurement ID required')
        ids.add(key)
        need(kind in fields,f'{key}: unknown criterion {kind}')
        extra=set(r)-set(('id kind limit steps strict '+fields[kind]).split())
        need(not extra,f'{key}: unsupported {kind} fields {sorted(extra)}')
        need(type(r.get('strict',False)) is bool,'strict must be Boolean')
        limit=number(r.get('limit'))
        if kind in ('start','hold','return','gap'):
            need(limit>=0 and (limit>0 or kind in ('return','gap')),'invalid functional threshold')
        else:
            need(r.get('unit') in (*LOAD_UNITS,'mm','deg','s','ms','MPa','%'),
                 f'{key}: unsupported unit, use N or Nmm for loads')
            if r['unit'] in LOAD_UNITS:
                need(limit>=0 and not (kind=='max' and r.get('strict') and limit==0),
                     f'{key}: use a feasible nonnegative force or moment limit')
        if kind=='gap':
            number(r.get('offset_mm'))
            pair={'a','b','point_a_mm','point_b_mm','axis_b'}
            if spec['mode']=='part':
                need(pair.isdisjoint(r),f'{key}: a single part gap uses only offset_mm')
            else:
                need(pair<=r.keys() and all(isinstance(r[s],str) and r[s].strip() for s in ('a','b'))
                     and r['a']!=r['b'],f'{key}: gap needs two instances, local points and a direction')
                vector(r['point_a_mm'])
                vector(r['point_b_mm'])
                need(abs(math.hypot(*vector(r['axis_b']))-1)<1e-8,'unit direction in local frame B required')
        if kind in ('hold','return','start'):
            faces=r.get('faces')
            need(type(faces) is int and faces>=int(kind!='return'),'specify loaded friction interfaces')
            friction |= faces>0
            if 'preload_mm' in r:
                need(faces==1 and number(r['preload_mm'])>0,'positive preload requires one holding face')
        if kind=='gap' or 'preload_mm' in r:
            losses=True
            included=r.get('included',[])
            need(isinstance(included,list) and set(included)<={'fit','flex'},f'{key}: unsupported included losses')
        else:
            need('included' not in r,f'{key}: included losses require gap or preload')
        selected=r.get('steps',list(range(1,count+1)))
        need(isinstance(selected,list) and selected and all(type(i) is int and 1<=i<=count for i in selected),
             f'{key}: use 1-based steps within stages')
        phases={spec['stages'][i-1] for i in selected}
        need(all(i in selected for i,v in enumerate(spec['stages'],1) if v in phases),'include all samples in the contact phase')
    combinations_required(rules,count)
    na=spec['na']
    need(isinstance(na,dict),'declare non-applicable effects in na')
    for hazard,covered in [('fit',losses),('flex',losses),('friction',friction)]:
        need(covered or isinstance(na.get(hazard),str) and na[hazard].strip(),
             hazard+': measure or justify non-applicability')
    return joint_limits(spec)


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


def evaluate(spec,source,plan=None,raw=None,skip=()):
    with localcontext(prec=512):
        return evaluate_cycle(spec,source,plan,raw,skip)


def evaluate_cycle(spec,source,plan,raw,skip):
    required_joint=validate_criteria(spec)
    if plan is not None:
        need(raw['files']==spec['instances'],'component file changed for an instance')
        need(raw.get('configurations')==spec['configurations'],'component configuration changed')
        count=len(plan['steps'])
    else:
        count=len(spec['stages'])
        # Bare historical criteria can be analyzed without creating a CAD receipt.
        configuration=part_configuration(spec) if {'configuration','configurations','source'} & spec.keys() else None
    need(count==len(spec['stages']),'label every step')
    durations={r['id']+'_ms' for r in spec['rules'] if r.get('unit')=='ms'}
    groups={k:{} for k in spec['cases']}
    for row in rows(source):
        case,i=row['case'],int(row['step'])
        need(row['revision']==spec['revision'] and row['cad_sha256']==spec['cad_sha256'],'stale physical measurements')
        need(case in groups and 1<=i<=count and row['stage']==spec['stages'][i-1],'unexpected load case or phase')
        if plan:
            need(row.get('setup_sha256')==spec['_stamp'],'stale measurement setup: check references, design and plan')
        else:
            need(row.get('configuration')==configuration,'missing or different part configuration in sample')
        bucket=groups[case]
        need(i==len(bucket)+1 or i==len(bucket),'out of order or missing stage')
        block=bucket.setdefault(i,[])
        clocks=[v for k,v in row.items() if k.endswith(('_tick','_ms')) and k not in durations]
        if i in spec.get('_ms_steps',[]):
            need(any(k.endswith('_ms') and k not in durations for k in row),
                 f'step {i}: provide a synchronized millisecond clock, not a sample index')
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
    rules=spec['rules']
    indexed=station(spec,plan,raw) if plan else {}
    for rule in rules:
        key,kind=rule['id'],rule['kind']
        if key in skip:
            continue
        lower=kind in ('gap','hold','return','min')
        limit=number(rule['limit'])
        selected=rule.get('steps',list(range(1,count+1)))
        worst=None
        preload_min=0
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
                        need(v>=0,f'{key}: use nonnegative loss, force and moment magnitudes at {case}/{i}/{j}')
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
                        if 'preload_mm' in rule:
                            need(key+'_normal1_N' not in row,'choose measured normal force or preload, not both')
                            loss=losses()
                            rate=read('mu1')*read('rate_N_per_mm')
                            need(rate>0,key+': cannot retain by friction with zero stiffness or friction')
                            contact=rate*max(0,number(rule['preload_mm'])-loss)
                            required=loss+limit/rate
                        else:
                            contact=sum(read(f'mu{n}')*read(f'normal{n}_N') for n in range(1,faces+1))
                        value=contact
                        if kind!='hold':
                            value+=read('resist_N')
                        if kind=='return':
                            value=read('drive_N')-value
                    else:
                        unit=rule['unit']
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
                            elif active==len(components):
                                readings=dict(zip(axes,components))
                                if all(readings[c]>v if strict_min else readings[c]>=v
                                       for c,(v,strict_min) in required_joint.get(key,{}).items()):
                                    observed_joint.add(i)
                            square=sum(v*v for v in components)
                            need(square<=limit*limit and (not strict or square<limit*limit),
                                 f'{key}: failed resultant {square.sqrt():.30g} {unit} at {case}/{i}/{j}; '
                                 f'squared excess {(square-limit*limit).normalize()} {unit}^2')
                            value=square.sqrt()
                        else:
                            value=read(unit) if unit in LOAD_UNITS else scalar(row[key+'_'+unit])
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
    return dict(criteria=result,turns=turns,stations=indexed)
