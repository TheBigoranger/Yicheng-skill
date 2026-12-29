"""Compare verbatim customer requirements with the candidate criteria before CAD."""
import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path

from loads import document, need, scalar, RULES
from service import validate_criteria

FILES=('request.txt','proposal.json','criteria.json','review.md','approval.json')
NUM=r'[+-]?(?:\d+(?:\.\d+)?|\.\d+)'
COUNT=r'\d+|[一二两三四五六七八九十]'
BAND=rf'({NUM})(?:mm|毫米)?(?:±|\+/-)({NUM})(?:mm|毫米)'


def count(s):
    return int(s) if s.isdigit() else '〇一二三四五六七八九十'.index(s.replace('两','二'))


def compact(s):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',s).replace('−','-'))


def reconcile(text,proposal,c,plan=None):
    """Use original quantities and units. Names map physical labels to native instances only."""
    aliases=proposal['names']
    need(isinstance(aliases,dict) and all(k.strip() and isinstance(v,str) and v.strip() for k,v in aliases.items()),
         'name the physical references in proposal.json')
    names={compact(k):v for k,v in aliases.items()}
    need(len(names)==len(aliases),'ambiguous instance names')
    def resolve(label):
        return names.get(label,label)
    def expect(ok,field,actual):
        need(ok,f'原始需求「{line}」与 {field} 不符，当前值为 {actual}')
        matches.append((line,field))
    matches=[]
    for line in filter(None,map(compact,re.split(r'[。；;\n!?！？]',text))):
        start=len(matches)
        if re.match(r'(?:末态求解|实测|试跑|测得|交接时|交接人员)',line) and not re.search(r'要求|规定|必须|不得|上限|下限|须',line):
            continue
        if m:=re.fullmatch(r'(?:本版|全件|本版全件)?材料(?:确定为|已定|为|选用|用|:)(PETG|PLA)',line,re.I):
            expect(compact(proposal['material']).upper()==m[1].upper(),'proposal.material',proposal['material'])
        # Capture the normative phrase, never the nearest number in a later report.
        for m in re.finditer(rf'(?:捏合(?:总)?力|双臂总力|夹紧操作力)(?:要求|须|应|需|必须|均|的)*(?:上限|最大值|最多|不超过|不得超过|不高于|≤)(?:为|是|=|:)?({NUM})(?:N|牛顿|牛)(?![a-zA-Z])',line,re.I):
            targets=c['clip_targets']
            scope={v for k,v in names.items() if k in line[:m.start()] and ('扣' in k or v in targets or v in c.get('clip_instances',[]))}
            values={(part,case):limits.get('pinch') for part,rows in targets.items() if not scope or part in scope
                    for case,limits in rows.items()}
            expect(values and scope<=targets.keys() and all(v==scalar(m[1]) for v in values.values()),'clip_targets.pinch',values)
        if '进位' in line or '圈末' in line or ('index' in c and re.search(rf'次(?:完整)?往返|个循环|倒退|每圈终点|(?:要求|完成|连续)(?:{COUNT})圈',line)):
            ends=c.get('cycle_ends',[])
            for m in re.finditer(rf'({COUNT})(?:整)?(?:圈|次(?:完整)?往返|个循环)',line):
                if m[1]=='一' and re.search(r'(?:算完整|算|每)$',line[:m.start()]):continue
                expect(len(ends)==count(m[1]),'cycle_ends',ends)
            m=re.search(r'(?:圈末|每圈末驱动步|每圈终点)(?:在|为|是)?第?(\d+(?:步?[,、和及]第?\d+)+)步?',line)
            if m:expect(ends==list(map(int,re.findall(r'\d+',m[1]))),'cycle_ends',ends)
            for m in re.finditer(r'(?:相对于|相对|以)([^,，。]{1,36}?)(?:为基准|为参考件|每圈|正向|正|净|须|应|需|沿局部[一二三123]轴)*进位',line):
                ref=resolve(m[1])
                basis=c.get('index_basis',{})
                actors={v for k,v in names.items() if k in line[:m.start()] and (v in basis or v in c.get('moving',[]))}
                actual={k:v['relative_to'] for k,v in basis.items() if not actors or k in actors}
                expect(actual and all(v==ref for v in actual.values()),'index_basis.relative_to',actual)
            for m in re.finditer(rf'进位(?:量|为|目标|须|应|每圈)*{BAND}',line):
                values=c.get('index',{})
                expect(values and all(1<=axis<=3 and (v,t)==(scalar(m[1]),scalar(m[2])) for axis,v,t in values.values()),'index',values)
            if re.search(r'(?:禁止|不得|不许|不允许)倒退',line):
                basis=c.get('index_basis',{})
                expect(basis and all(b['monotone'] is True for b in basis.values()),'index_basis.monotone',basis)
        if re.search(r'采样(?!序号)|必采|测咬合|都测|测量|采点|时刻',line):
            for m in re.finditer(rf'({NUM}(?:(?:ms|毫秒)?[,、和及]{NUM})+)(?:ms|毫秒)',line,re.I):
                if '只写' in line[:m.start()] or '误填' in line[:m.start()]:continue
                step=re.search(rf'第({COUNT})步',line[:m.start()])
                ticks=c['sample_ticks']
                key=str(count(step[1])) if step else '1' if len(c['stages'])==1 else None
                if key is None and '闭锁步' in line and len(c.get('locks',[]))==1:
                    key=str(c['locks'][0]['at'])
                need(key is not None,f'原文「{line}」无法唯一定位 sample_ticks 的步号，请澄清')
                expect(ticks.get(key)==list(map(scalar,re.findall(NUM,m[1]))),'sample_ticks (ms)',ticks)
        for m in re.finditer(rf'第({COUNT})步([^,，]{{1,32}}?)相对(?:于)?([^,，]{{1,32}}?)(?:沿局部([一二三123])轴)?(?:工作|有效)?(?:行程|推出|位移|移动)(?:为|应为|须为|目标)?{BAND}',line):
            step,actor,ref=count(m[1]),resolve(m[2]),resolve(m[3])
            target=(step,actor,ref,scalar(m[5]),scalar(m[6]))
            strokes=c.get('strokes',[])
            expect(any((i,a,b,v,t)==target and (not m[4] or axis==count(m[4])) for i,a,b,axis,v,t in strokes),'strokes',strokes)
        # A familiar quantity in an unrecognised normative form needs clarification.
        found={k.split('.')[0] for _,k in matches[start:]}
        if not re.search(r'实测|误填|报表|旧值|交接表|试跑|漏写|只写',line):
            for key,pattern in (
                ('clip_targets',r'捏合(?:总)?力[^。]*\d+(?:\.\d+)?(?:N|牛)'),
                ('sample_ticks (ms)',r'(?:采样(?!序号)|必采|采点|测咬合).*\d+(?:ms|毫秒)|\d+(?:ms|毫秒).*(?:采样(?!序号)|必采|采点|测咬合)'),
                ('strokes',r'第\d+步.*(?:行程|推出|位移).*\d+(?:mm|毫米)'),
                ('index_basis',r'相对.+进位|进位.*(?:参考件|为基准)'),
                ('cycle_ends',rf'(?:{COUNT})(?:圈|次(?:完整)?往返).*进位')):
                need(key in found or not re.search(pattern,line),f'原文「{line}」未明确匹配 {key}，保留原文并澄清')
    if plan and c.get('mode')=='index' and re.search(r'回到零(?:位)?算(?:完整)?一圈',compact(text)):
        ends=[i for i,s in enumerate(plan['steps'],1) if 'drive' in s and all(not any(s['at'][k]) for k in c['inputs'])]
        need(ends==c['cycle_ends'],f'cycle_ends must match the input returns to zero {ends}')
    return matches


def display(value):
    if isinstance(value,dict):return '，'.join(f'{k}={display(v)}' for k,v in value.items()) or '无'
    if isinstance(value,list):return '['+', '.join(map(display,value))+']'
    return str(value)


def schema(terms):
    keys=set('revision mode cases stages rules sample_ticks clip_targets na'.split())
    if terms.get('mode')!='part':
        keys.update('ground inputs moving mm deg pitch_mm pitch_deg locks turns strokes clip_instances configuration'.split())
        if not terms.get('locks'):keys.add('no_lock')
        if terms.get('mode')=='index':keys.update(('index','index_basis','cycle_ends'))
    need(set(terms)==keys,'check criteria.json fields: '+str(sorted(set(terms)^keys)))
    need(terms['mode'] in ('part','return','index','rigid'),'choose part, return, index or rigid')
    validate_criteria(terms)
    targets=terms['clip_targets']
    if terms['mode']=='part':
        need(set(targets)<={'part'},'use part as the single clip target key')
    else:
        need(set(targets)==set(terms['clip_instances']),'match clip_targets to clip_instances by Name2')
    if terms['mode']!='part':
        need(isinstance(terms['strokes'],list),'strokes must be a list of signed step targets')
        for name,limits in terms['clip_targets'].items():
            for case in terms['cases']:
                need(case in limits or terms['na'].get('clip',{}).get(name,{}).get(case,'').strip(),
                     f'{name}: no clip targets for {case}; supply limits or justify exclusion under na.clip')


def review(folder,plan=None):
    source,proposal,criteria=[(folder/f).read_bytes() for f in FILES[:3]]
    text=source.decode('utf-8-sig').strip()
    p,c=map(document,(proposal,criteria))
    schema(c)
    need(text and set(p)=={'option','material','names'} and re.fullmatch(r'[\w-]{1,32}',p['option']) and
         isinstance(p['material'],str) and p['material'].strip(),'supply request.txt and proposal option, material, names')
    matches=reconcile(text,p,c,plan)
    def safe(x):
        return display(x).replace('|','｜').replace('\n',' ').replace('<','＜').replace('>','＞')
    title=f"方案 {p['option']} · {p['material']} · {c['revision']}"
    lines=['# '+safe(title),'','| 项目 | 本版拟采用的判据 |','|---|---|']
    def row(k,v):lines.append(f'| {safe(k)} | {safe(v)} |')
    row('原始需求',text)
    row('零件与基准对应',p['names'])
    row('工作模式',{'part':'单件','index':'逐圈进位','return':'回位','rigid':'保持固定'}.get(c['mode'],c['mode']))
    row('工况','、'.join(c['cases']))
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
    if c.get('index'):
        row('逐圈末步',str(len(c['cycle_ends']))+' 圈，末步 '+display(c['cycle_ends']))
        for k,(axis,v,t) in c['index'].items():
            b=c['index_basis'][k]
            row(k+' 相对 '+b['relative_to'],f"轴 {axis}，每圈 {v}±{t} {'mm' if axis<=3 else '°'}，{'禁止倒退' if b['monotone'] else '未限制倒退'}")
    for i,a,b,axis,v,t in c.get('strokes',[]):
        row(f'第 {i} 步 · {a} 相对 {b}',f'轴 {axis}，{v}±{t} mm')
    clock='ms' if re.search(r'\d\s*(?:ms|毫秒)',text,re.I) else 'tick'
    row('必采时刻','，'.join(f'第 {k} 步 {display(v)} {clock}' for k,v in c['sample_ticks'].items()) or '各步末点')
    labels=dict(gap='净隙或咬合',hold='保持力',start='起动力',**{'return':'净回复力'},resultant='合力',min='下限',max='上限')
    for q in c['rules']:
        k,v=q['kind'],q['limit']
        lower=k in ('gap','hold','return','min')
        strict=q.get('strict') or (v==0 and k in ('gap','return'))
        sign=(('>' if strict else '≥') if lower else ('<' if strict else '≤'))
        unit='mm' if k=='gap' else q.get('unit','N')
        when='第 '+display(q['steps'])+' 步' if 'steps' in q else '全程'
        detail=''
        if k=='resultant':
            detail='，'+('同时加载' if q['mode']=='simultaneous' else '互锁')+'，分量 '+display(q['components'])+'，夹角 '+str(q.get('angle_deg','待定'))+'°'
        if k=='gap' and 'b' in q:detail=f"，{q['a']} 相对 {q['b']}"
        row(f"{labels[k]} · {q['id']}",f'{when} {sign} {v} {unit}{detail}')
    if c['mode']!='part':
        row('输入与基准','、'.join(c['inputs'])+'，基准 '+c['ground'])
        row('步距上限',f"{c['pitch_mm']} mm，{c['pitch_deg']}°")
        row('位置与角度容差',f"{c['mm']} mm，{c['deg']}°")
        if c['locks']:row('锁止与试推',c['locks'])
        if c.get('no_lock'):row('无锁依据',c['no_lock'])
        if c['turns']:row('累计转角',c['turns'])
    if c['na']:row('不适用依据',c['na'])
    lines+=['','## 原文自动核对','']
    grouped={}
    for quote,field in matches:
        grouped.setdefault(quote,[]).append(field)
    lines.extend(f"- {safe(quote)} → {', '.join(dict.fromkeys(fields))}" for quote,fields in grouped.items())
    if not matches:lines.append('未识别可直接比对的量值，须全文核对。')
    lines+=['','未列入自动核对的原文、别名和假设，请逐项核对。','',
            f"若同意，请回复「确认方案 {p['option']} 和判据」。仅授权建模。"]
    card=('\n'.join(lines)+'\n').encode()
    token=hashlib.sha256(b'\0'.join([source,proposal,criteria,card])).hexdigest()
    return card,token,p['option'],c


def receipt(option,token,reply):
    answer=compact(reply)
    need(re.fullmatch(rf'(?:确认|同意|选定|选择|选)(?:方案)?{re.escape(option)}(?:和|及|并确认|,确认|,同意)(?:工程|全部|上述)?判据[。.!！]?',answer,re.I),
         'need explicit joint confirmation of the selected option and criteria')
    return dict(option=option,review_sha256=token,reply=reply)


def approved(folder,plan=None):
    card,token,option,c=review(folder,plan)
    need((folder/'review.md').is_file() and (folder/'review.md').read_bytes()==card,'review missing or changed; present the current card')
    path=folder/'approval.json'
    need(path.is_file(),'await option and criteria confirmation')
    data=document(path.read_bytes())
    need(data==receipt(option,token,data['reply']),'approval does not cover this request, option or criteria')
    return c


def run(folder,seen=None,reply=None):
    card,token,option,_=review(folder)
    path=folder/'review.md'
    if seen is None:
        need(not (folder/'approval.json').exists(),'use a new revision after confirmation')
        path.write_bytes(card)
        return dict(review=str(path),sha256=token)
    need(seen==token and path.read_bytes()==card,'present the current review before confirmation')
    data=receipt(option,token,reply)
    with (folder/'approval.json').open('x',encoding='utf8') as out:
        json.dump(data,out,ensure_ascii=False,indent=2)
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--seen',help='review sha256 shown before the customer response')
    parser.add_argument('--reply',help='verbatim joint customer confirmation')
    args=parser.parse_args()
    try:
        need(bool(args.seen)==bool(args.reply),'supply both --seen and --reply after confirmation')
        print(json.dumps(run(args.folder,args.seen,args.reply),ensure_ascii=False))
    except (OSError,ValueError,TypeError,KeyError,AttributeError,IndexError) as exc:
        parser.error(str(exc))
