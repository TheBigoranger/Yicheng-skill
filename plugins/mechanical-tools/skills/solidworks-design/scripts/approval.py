"""Validate structured engineering targets and bind a separately reviewed proposal."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import unicodedata

import semantic_gate
from loads import digest, document, need, RULES
from service import LOAD_UNITS, meets_limit, number, travel, validate_criteria

FILES=('request.txt','proposal.json','criteria.json','semantic.json','review.md','approval.json')


def aliases(proposal,c,plan,instances):
    def label(value):
        need(isinstance(value,str) and value.strip(),'empty alias or name')
        return ''.join(unicodedata.normalize('NFKC',value).split())
    parts=set(instances)|set(c.get('clip_instances',[]))|set(c['clip_targets'])
    for src in (c,plan or {}):
        if 'ground' in src:parts.add(src['ground'])
        parts.update(src.get('moving',[]))
        parts.update(src.get('stationary',[]))
    parts.update(row[2] for row in c.get('strokes',[]))
    parts.update(v['relative_to'] for v in c.get('index_basis',{}).values())
    for field,actual in [('names',parts),('case_names',set(c['cases']))]:
        lookup={label(s):s for s in actual}
        names=proposal.get(field,{})
        need(isinstance(names,dict) and len(lookup)==len(actual) and
             len({label(s) for s in names})==len(names),f'ambiguous {field}')
        for name,key in names.items():
            label(key)
            need(lookup.setdefault(label(name),key)==key,f'{name} shadows another identifier')
            if field=='case_names':need(key in actual,'unknown case alias target')
            elif instances:need(key in instances,'unknown instance alias target')


def check_limits(spec,checks):
    ends=spec.get('cycle_ends',[])
    for actor,limits in checks.get('travel_limits',{}).items():
        need(isinstance(limits,list) and limits,'expected travel limits')
        for row in limits:
            need(isinstance(row,list) and len(row)==7,'expected seven travel limit fields')
            ref,axis,each,signed,sign,op,bound=row
            bound=number(bound)
            need(isinstance(ref,str) and ref and type(axis) is int and 1<=axis<=6 and
                 type(each) is bool and (not each or ends) and type(signed) is bool and
                 sign in ('','+','-') and (not signed or not sign) and
                 ((op in ('maximum','less') and bound>=0) or
                  (signed and bound<=0 and op in ('minimum','greater'))),'invalid travel limit')
            bands=[]
            index=spec.get('index',{}).get(actor)
            indexed=index and index[0]==axis and spec['index_basis'][actor]['relative_to']==ref
            if indexed:
                count=1 if each else len(ends)
                tol=number(index[2])*count
                if not each and actor in checks.get('index_totals',{}):
                    tol=min(tol,number(checks['index_totals'][actor][1]))
                bands.append((number(index[1])*count,tol))
            for i,k,b,d,value,tol in spec['strokes']:
                if (k,b,d)!=(actor,ref,axis):continue
                value,tol=number(value),number(tol)
                if each and indexed:
                    previous=sum(j<i for j in ends)
                    value-=previous*number(index[1])
                    tol+=previous*number(index[2])
                    if axis>3:value=(value%360+540)%360-180
                bands.append((value,tol))
            need(bands,'travel limit needs a matching frame and axis')
            for value,tol in bands:
                if sign and (value<0)!=(sign=='-'):continue
                need(meets_limit(value if signed else abs(value),op,bound,tolerance=tol),
                     f'{actor}: stroke violates travel limit')


def apply_checks(c,plan=None):
    """Validate public checks before mapping them to the existing trace evaluators."""
    x=c.get('checks',{})
    lists={'step_moves','step_turns','cycle_moves','zero_angles','zero_moves','return_windows',
           'cycle_returns','final_returns','ms_steps'}
    maps={'index_totals','index_at','turns_per_cycle','turns_at','travel_limits','returns_at','away_at'}
    allowed={'ms_steps'} if c['mode'] in ('part','rigid') else lists|maps|{'home_defines_cycle'}
    need(isinstance(x,dict) and x.keys()<=allowed,'unknown or inapplicable checks')
    count=len(c['stages'])
    def step(i):return type(i) is int and 1<=i<=count
    def steps(seq):
        return isinstance(seq,list) and seq and all(step(i) for i in seq) and seq==sorted(set(seq))
    ends=c.get('cycle_ends',[])
    moving=set(c.get('moving',[]))
    index=c.get('index',{})
    for key in lists & x.keys():
        need(isinstance(x[key],list) and x[key],f'{key}: nonempty array required')
    for key in maps & x.keys():
        need(isinstance(x[key],dict) and x[key] and x[key].keys()<=moving,f'{key}: unknown actor or empty map')
    if 'ms_steps' in x:
        need(steps(x['ms_steps']) and all(str(i) in c['sample_ticks'] for i in x['ms_steps']),
             'ms_steps must refer to declared sample ticks')
    if 'home_defines_cycle' in x:
        need(x['home_defines_cycle'] is True and c['mode']=='index','expected index home cycle rule')
        if plan is not None:
            actual=[i for i,s in enumerate(plan['steps'],1) if 'drive' in s and
                    all(not any(s['at'][k]) for k in c['inputs'])]
            need(actual==ends,'input home steps must equal cycle_ends')
    for field in ('cycle_returns','final_returns'):
        actors=x.get(field,[])
        need(all(k in moving-index.keys() for k in actors) and len(set(actors))==len(actors),
             'unknown or indexed return actor')
    need(not x.get('cycle_returns') or ends,'declare cycle ends')
    def homes(k):
        if c['mode']=='return' or k in x.get('cycle_returns',[]):return ends
        return x.get('returns_at',{}).get(k,[])
    for k,seq in x.get('returns_at',{}).items():
        need(k not in index and steps(seq) and set(seq)<=set(ends),'return outside approved cycle ends')
    for k,seq in x.get('away_at',{}).items():
        need(steps(seq) and set(seq).isdisjoint(homes(k)),'invalid or conflicting forbidden home')
        if k in x.get('final_returns',[]):
            last=count if plan is None else max(i for i,s in enumerate(plan['steps'],1) if 'drive' in s)
            need(seq[-1]<last,'conflicting final and forbidden home')
    for k,lo,hi in x.get('return_windows',[]):
        need(k in moving-index.keys() and step(lo) and step(hi) and lo<hi,'invalid return window')
    for k,value in x.get('turns_per_cycle',{}).items():
        need(ends and k in c['turns'] and number(value)*len(ends)==number(c['turns'][k][1]),
             'per-cycle turns must sum to approved turns')
    for key in ('turns_at','index_at','index_totals'):
        for k,values in x.get(key,{}).items():
            if key=='index_totals':
                need(k in index and ends,'unknown index actor')
                values={str(ends[-1]):values}
            need(isinstance(values,dict) and values,'expected step targets')
            for raw,pair in values.items():
                need(raw in {str(i) for i in range(1,count+1)} and isinstance(pair,list) and len(pair)==2,
                     'invalid cumulative step or band')
                i=int(raw)
                goal,tol=map(number,pair)
                if key=='turns_at':
                    need(k in c['turns'],'unknown turn actor')
                    total=number(c['turns'][k][1])
                    need(goal*total>=0 and abs(goal)<=abs(total) and 0<tol<180,'invalid cumulative angle')
                    if i in ends and k in x.get('turns_per_cycle',{}):
                        need(goal==number(x['turns_per_cycle'][k])*(ends.index(i)+1),'conflicting cumulative turns')
                else:
                    need(k in index and i in ends and (key=='index_totals' or i!=ends[-1]) and
                         goal==number(index[k][1])*(ends.index(i)+1) and 0<=tol<abs(goal),
                         'invalid cumulative index or station')

    strokes=c.get('strokes',[])
    poses={(i,k,b,a):number(v) for i,k,b,a,v,_ in strokes}
    cycle_peaks={}
    for field in ('step_turns','step_moves','zero_angles','zero_moves','cycle_moves'):
        seen=set()
        for row in x.get(field,[]):
            need(isinstance(row,list) and len(row)==6,'expected six motion fields')
            i,k,b,a,v,t=row
            v,t=number(v),number(t)
            key=(i,k,b,a)
            need(step(i) and k in moving and isinstance(b,str) and b.strip() and k!=b and
                 type(a) is int and 1<=a<=6 and key not in seen and t>=0,'invalid motion check')
            seen.add(key)
            angular=a>3
            need(field=='cycle_moves' or angular==(field in ('step_turns','zero_angles')),'wrong axis type')
            need(not angular or (t>0 and abs(v)+t<180),'subdivide ambiguous rotation')
            home=homes(k) if b not in moving else []
            if field in ('zero_angles','zero_moves'):
                need(v==0 and i in home and key not in poses and
                     any((k,b,a)==tuple(s[1:4]) for s in strokes),'unapproved zero endpoint or frame')
                continue
            if b in moving:
                home=set(homes(k)).intersection(homes(b))
            need(abs(v)>t,'unresolved motion direction')
            if field=='cycle_moves':
                need(ends and i<=ends[-1] and row in strokes and not (angular and k in c['turns']),
                     'cycle move needs a matching stroke')
                lo,hi=next((l,h) for l,h in zip([0]+ends,ends) if l<i<=h)
                group=cycle_peaks.setdefault((k,b,a),set())
                need(hi not in group,'repeated peak in cycle')
                group.add(hi)
                path=sorted((j,w*(1 if v>0 else -1)) for (j,m,r,d),w in poses.items()
                            if (m,r,d)==(k,b,a) and lo<j<=hi)
                outbound=[0]+[w for j,w in path if j<=i]
                need(outbound==sorted(outbound) and max(w for _,w in path)<=abs(v)+t,'invalid cycle path')
            else:
                start=0 if i==1 or i-1 in home else poses.get((i-1,k,b,a))
                end=0 if i in home else poses.get(key)
                need(start is not None and end is not None,'missing adjacent endpoints')
                delta=end-start
                need(((delta+540)%360-180 if angular else delta)==v,'step change disagrees with endpoints')
    need(all(group==set(ends) for group in cycle_peaks.values()),'missing working endpoint in a cycle')
    check_limits(c,x)
    c.update({'_'+k:v for k,v in x.items() if k!='home_defines_cycle'})
    return c


def display(value):
    if isinstance(value,dict):return '，'.join(f'{k}={display(v)}' for k,v in value.items()) or '无'
    if isinstance(value,list):return '['+', '.join(map(display,value))+']'
    return str(value)


def schema(terms,*,for_approval=False):
    keys=set('revision mode cases stages rules sample_ticks clip_targets na'.split())
    if 'checks' in terms:keys.add('checks')
    if for_approval or terms.get('mode')!='part' or 'configuration' in terms:
        keys.add('configuration')
        need(isinstance(terms.get('configuration'),str) and terms['configuration'].strip(),
             'identify the SolidWorks configuration in criteria.json')
    if terms.get('mode')!='part':
        keys.update('ground inputs moving mm deg pitch_mm pitch_deg locks turns strokes clip_instances'.split())
        if not terms.get('locks'):keys.add('no_lock')
        if terms.get('mode')=='index':keys.update(('index','index_basis','cycle_ends'))
        if terms.get('mode')=='return' and 'cycle_ends' in terms:keys.add('cycle_ends')
    need(set(terms)==keys,'check criteria.json fields: '+str(sorted(set(terms)^keys)))
    need(terms['mode'] in ('part','return','index','rigid'),'choose part, return, index or rigid')
    validate_criteria(terms)
    targets=terms['clip_targets']
    need(isinstance(targets,dict),'declare clip_targets per clip')
    if terms['mode']=='part':
        need(set(targets)<={'part'},'use part as the single clip target key')
    else:
        travel(terms)
        clips=terms['clip_instances']
        need(isinstance(clips,list) and len(clips)==len(targets) and set(targets)==set(clips),
             'match clip_targets to clip_instances by Name2')
    excluded=terms['na'].get('clip',{})
    need(isinstance(excluded,dict) and excluded.keys()<=targets.keys(),'justify exclusions by clip under na.clip')
    for name,cases in targets.items():
        skipped=excluded.get(name,{})
        need(name.strip() and isinstance(cases,dict) and cases and cases.keys()<=set(terms['cases']),
             f'{name}: supply clip limits for at least one declared case')
        need(isinstance(skipped,dict) and skipped.keys()<=set(terms['cases'])-cases.keys(),
             f'{name}: exclude only untested cases')
        for case in terms['cases']:
            if case not in cases:
                need(isinstance(skipped.get(case),str) and skipped[case].strip(),
                     f'{name}: no clip targets for {case}; supply limits or justify exclusion under na.clip')
                continue
            limits=cases[case]
            need(isinstance(limits,dict) and limits.keys()==RULES.keys(),f'{name}/{case}: declare all six clip targets')
            for key,value in limits.items():
                if isinstance(value,dict):
                    need(key=='pullout' and set(value)=={'limit','min_cycles'} and type(value['min_cycles']) is int
                         and value['min_cycles']>0,f'{name}/{case}: invalid pullout cycles')
                    value=value['limit']
                need(number(value)>0,f'{name}/{case}: positive {key} limit required')


def drawings(folder,proposal):
    names=proposal.get('drawings')
    need(isinstance(names,list) and names and all(isinstance(n,str) for n in names) and
         len({n.casefold() for n in names})==len(names),'list distinct drawing filenames in proposal.json')
    for name in names:
        need(re.fullmatch(r'[\w .()-]+\.(?:png|jpe?g|webp|svg|pdf)',name,re.I),
             'use local drawing filenames without directories')
        path=folder/name
        need(not path.is_symlink() and path.is_file() and path.stat().st_size>0,'missing or empty drawing: '+name)
    return names


def files(folder):
    return (*FILES,*drawings(folder,document((folder/'proposal.json').read_bytes())))


def review(folder,plan=None,*,for_approval=False,instance_names=()):
    source,proposal,criteria=[(folder/f).read_bytes() for f in FILES[:3]]
    text=source.decode('utf-8-sig').strip()
    p,c=map(document,(proposal,criteria))
    images=drawings(folder,p) if for_approval or 'drawings' in p else []
    schema(c,for_approval=for_approval)
    need(text and set(p)-{'drawings','case_names'}=={'option','material','names'} and re.fullmatch(r'[\w-]{1,32}',p['option']) and
         isinstance(p['material'],str) and p['material'].strip(),'supply request.txt and proposal option, material, names')
    aliases(p,c,plan,instance_names)
    apply_checks(c,plan)
    record=semantic_gate.validate(folder,'design')
    evidence=(folder/'semantic.json').read_bytes()
    need(record==semantic_gate.load_json(evidence) and
         [source,proposal,criteria]==[(folder/f).read_bytes() for f in FILES[:3]],'candidate changed during review')
    def safe(x):
        return display(x).replace('|','｜').replace('\n',' ').replace('<','＜').replace('>','＞')
    title=f"方案 {p['option']} · {p['material']} · {c['revision']}"
    lines=['# '+safe(title),'','| 项目 | 本版拟采用的判据 |','|---|---|']
    def row(k,v):lines.append(f'| {safe(k)} | {safe(v)} |')
    row('原始需求',text)
    for name in images:
        row('方案图 · '+name,'SHA-256 '+digest(folder/name))
    row('零件与基准对应',p['names'])
    if 'configuration' in c:row('工作配置',c['configuration'])
    row('工作模式',{'part':'单件','index':'逐圈进位','return':'回位','rigid':'保持固定'}.get(c['mode'],c['mode']))
    row('工况','、'.join(c['cases']))
    if p.get('case_names'):row('工况别名',p['case_names'])
    row('步骤',' → '.join(c['stages']))
    labels=dict(stress='应力',deflection='挠度',travel='行程',engagement='咬合',pullout='抗拔',pinch='捏合总力')
    for part,cases in c['clip_targets'].items():
        for case,limits in cases.items():
            items=[]
            for key,value in limits.items():
                unit,bound=RULES[key]
                sign='≤' if bound=='max' else '≥'
                times=''
                if isinstance(value,dict):
                    times=f"（至少 {value['min_cycles']} 次）"
                    value=value['limit']
                items.append(f'{labels[key]} {sign} {value} {unit}{times}')
            row(f'{part} · {case}','，'.join(items))
    if c.get('cycle_ends'):
        row('逐圈末步',str(len(c['cycle_ends']))+' 圈，末步 '+display(c['cycle_ends']))
        for k,(axis,v,t) in c.get('index',{}).items():
            b=c['index_basis'][k]
            row(k+' 相对 '+b['relative_to'],f"轴 {axis}，每圈 {v}±{t} {'mm' if axis<=3 else '°'}，{'禁止倒退' if b['monotone'] else '未限制倒退'}")
            for step,(value,limit) in c.get('_index_at',{}).get(k,{}).items():
                row(f'{k} 第{step}步累计进位',f"{value}±{limit} {'mm' if axis<=3 else '°'}")
            if k in c.get('_index_totals',{}):
                value,limit=c['_index_totals'][k]
                row(f"{k} 第{c['cycle_ends'][-1]}步累计进位",f"{value}±{limit} {'mm' if axis<=3 else '°'}")
    for i,a,b,axis,v,t in c.get('strokes',[])+c.get('_zero_angles',[])+c.get('_zero_moves',[]):
        row(f'第 {i} 步 · {a} 相对 {b}',f'局部轴 {axis}，{v}±{t}'+(' mm' if axis<=3 else '°'))
    for i,a,b,axis,v,t in c.get('_step_turns',[])+c.get('_step_moves',[]):
        start='初态' if i==1 else f'第 {i-1} 步'
        change=f'有向转动量 {v}±{t}°' if axis>3 else f'有向移动量 {v}±{t} mm'
        row(f'{start} → 第 {i} 步 · {a} 相对 {b}',f'局部轴 {axis}，{change}')
    for i,a,b,axis,v,t in c.get('_cycle_moves',[]):
        row(f'圈初 → 第 {i} 步 · {a} 相对 {b}',f'局部轴 {axis}，有向工作行程 {v}±{t}'+(' mm' if axis<=3 else '°'))
    clocks=c.get('_ms_steps',[])
    row('必采时刻','，'.join(f'第 {k} 步 {display(v)} '+('ms' if int(k) in clocks else 'tick')
                         for k,v in c['sample_ticks'].items()) or '各步末点')
    labels=dict(gap='净隙或咬合',hold='保持力',start='起动力',**{'return':'净回复力'},resultant='合力',min='下限',max='上限')
    for q in c['rules']:
        k,v=q['kind'],q['limit']
        lower=k in ('gap','hold','return','min')
        strict=q.get('strict') or (v==0 and k in ('gap','return'))
        sign=(('>' if strict else '≥') if lower else ('<' if strict else '≤'))
        unit='mm' if k=='gap' else q.get('unit','N')
        when='第 '+display(q['steps'])+' 步采样点' if 'steps' in q else '各步采样点'
        detail='，非负幅值' if k in ('min','max') and unit in LOAD_UNITS else ''
        if k=='resultant':
            detail='，'+('同时加载' if q['mode']=='simultaneous' else '互锁')+'，分量非负幅值 '+display(q['components'])+'，夹角 '+str(q.get('angle_deg','待定'))+'°'
        if k=='gap':
            detail=f"，名义偏置 offset_mm={q['offset_mm']} mm"
            if 'b' in q:
                detail+=f"，{q['a']} 相对 {q['b']}，A/B 点 {display(q['point_a_mm'])}/{display(q['point_b_mm'])} mm，B 轴 {display(q['axis_b'])}"
        if 'faces' in q:detail+=f"，摩擦面数 faces={q['faces']}"
        if 'preload_mm' in q:detail+=f"，名义预压量 preload_mm={q['preload_mm']} mm"
        if 'included' in q:detail+='，已计入损失 '+display(q['included'])
        row(f"{labels[k]} · {q['id']}",f'{when} {sign} {v} {unit}{detail}')
    if c['mode']!='part':
        row('所有动件',c['moving'])
        row('输入与基准','、'.join(c['inputs'])+'，基准 '+c['ground'])
        row('步距上限',f"{c['pitch_mm']} mm，{c['pitch_deg']}°")
        row('位置与角度容差',f"{c['mm']} mm，{c['deg']}°")
        if c['locks']:row('锁止与试推',c['locks'])
        if c.get('no_lock'):row('无锁依据',c['no_lock'])
        if c['turns']:row('累计转角',c['turns'])
        for actor,targets in c.get('_turns_at',{}).items():
            for step,(goal,limit) in targets.items():
                row(f'{actor} 第{step}步累计转角',f"总装轴 {c['turns'][actor][0]}，{goal}±{limit}°")
        if c.get('_turns_per_cycle'):row('每圈整转目标 (°)',c['_turns_per_cycle'])
        if c.get('_cycle_returns'):row('每圈末回位',c['_cycle_returns'])
        if c.get('checks',{}).get('home_defines_cycle'):row('圈末定义','全部输入回零的驱动步')
        for actor,limits in c.get('_travel_limits',{}).items():
            for ref,axis,each,signed,sign,op,bound in limits:
                sense='有符号' if signed else (sign+'向幅值' if sign else '幅值')
                symbol={'maximum':'≤','minimum':'≥','less':'<','greater':'>'}[op]
                row(actor+' 相对 '+ref, f"轴 {axis} {'逐圈' if each else '累计'}{sense} {symbol} {bound} {'mm' if axis<=3 else '°'}")
        if c.get('_away_at'):row('指定步末不得回位（按批准容差）',c['_away_at'])
        if c.get('_returns_at'):row('指定步回位',c['_returns_at'])
        if c.get('_final_returns'):row('末次驱动后回位并保持',c['_final_returns'])
        for k,a,b in c.get('_return_windows',[]):row(k+' 中间回位',f'第 {a} 步至第 {b-1} 步内至少一个共同驱动步末回位')
    if c['na']:row('不适用依据',c['na'])
    row('独立需求审查',record['reviewer']+' · '+record['candidate_sha256'])
    for i,line in enumerate(source.decode('utf-8-sig').splitlines(),1):
        if line.strip():
            entry=record['coverage'][str(i)]
            row(f'原文 L{i}',line)
            row('审查者核对',(', '.join(entry['fields']) or '背景或范围外')+' · '+entry['note'])
    lines+=['','需求含义由独立审查者核对。脚本核对记录绑定、结构和数值。本表本身不构成用户授权或成品验收。']
    card=('\n'.join(lines)+'\n').encode()
    token=hashlib.sha256(b'\0'.join([source,proposal,criteria,evidence,card])).hexdigest()
    return card,token,p['option'],c


def receipt(option,token,reply,approved_option):
    need(approved_option==option and isinstance(reply,str) and reply.strip(),
         'need host confirmation of option and criteria with verbatim reply')
    return dict(option=option,decision='approve_option_and_criteria',review_sha256=token,reply=reply,
                reply_sha256=hashlib.sha256(reply.encode('utf8')).hexdigest())


def approved(folder,plan=None,*,instance_names=()):
    card,token,option,c=review(folder,plan,for_approval=True,instance_names=instance_names)
    need((folder/'review.md').is_file() and (folder/'review.md').read_bytes()==card,'review missing or changed; present the current card')
    path=folder/'approval.json'
    need(path.is_file(),'await option and criteria confirmation')
    data=document(path.read_bytes())
    need(data==receipt(option,token,data['reply'],data['option']),'approval does not cover this request, option or criteria')
    return c


def run(folder,seen=None,reply=None,approved_option=None):
    card,token,option,_=review(folder,for_approval=True)
    path=folder/'review.md'
    if seen is None:
        need(reply is None and approved_option is None,'require displayed digest for approval')
        need(not (folder/'approval.json').exists(),'use a new revision after confirmation')
        path.write_bytes(card)
        return dict(review=str(path),sha256=token,scope='review_only')
    need(seen==token and path.read_bytes()==card,'present the current review before confirmation')
    data=receipt(option,token,reply,approved_option)
    with (folder/'approval.json').open('x',encoding='utf8') as out:
        json.dump(data,out,ensure_ascii=False,indent=2)
    return data | {'approval_sha256':digest(folder/'approval.json'),'scope':'model_only'}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path,help='option directory including local drawings listed in proposal.json')
    parser.add_argument('--seen',help='original SHA-256 from the displayed review and drawings, forwarded with the response')
    parser.add_argument('--reply',help='verbatim joint customer confirmation')
    parser.add_argument('--approve-option',help='host attests explicit joint user confirmation of this option and its criteria')
    args=parser.parse_args()
    try:
        print(json.dumps(run(args.folder,args.seen,args.reply,args.approve_option),ensure_ascii=False))
    except (OSError,ValueError,TypeError,KeyError,AttributeError,IndexError) as exc:
        parser.error(str(exc))
