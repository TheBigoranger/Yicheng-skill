"""SolidWorks design evidence. Run ACTION --help for arguments. No device access."""
import argparse
import csv
from decimal import InvalidOperation
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys

import approval
import play
import service
from loads import clip, need, match_targets, document, digest, scalar


def relative_pixels(raw, points):
    # Track one physical point in a frame defined by three coplanar base landmarks.
    # Affine camera motion cancels. Use a fixed orthographic shot to avoid parallax.
    need(len(points)==4, 'need three base landmarks and one moving point')
    for x,y in points:
        need(type(x)==type(y)==int and 4<=x<476 and 4<=y<266,'invalid pixel on 480x270 frame')
        patch=[raw[3*(j*480+x-4):3*(j*480+x+5)] for j in range(y-4,y+5)]
        need(any(max(c)-min(c)>=32 for c in [b''.join(patch)[k::3] for k in range(3)]),'mark a visible edge, not blank space')
    a,b,c,m = [complex(*p) for p in points]
    need(min(abs(m-p) for p in (a,b,c))>4, 'moving landmark overlaps a fixed landmark; choose a different view')
    u,v,w = b-a,c-a,m-a
    cross = lambda x,y: (x.conjugate()*y).imag
    det=cross(u,v)
    need(abs(det)>400 and min(abs(u),abs(v))>20,'spread base landmarks across the part')
    return [cross(w,v)/det,cross(u,w)/det],min(abs(u),abs(v))


def video(path, start, contact, end, out, marks=None, *, extract=False):
    with path.open('rb') as f:
        need(path.suffix.lower() == '.mp4' and f.read(8)[4:] == b'ftyp', 'not an MP4')
    opts = ['-v','error','-protocol_whitelist','file,pipe','-f','mov','-i',str(path.resolve())]
    probe = subprocess.run(['ffprobe',*opts,'-select_streams','v:0','-show_entries',
                            'frame=best_effort_timestamp_time','-of','json'], check=True, capture_output=True)
    need(not probe.stderr, 'MP4 decoding error')
    times = [float(f['best_effort_timestamp_time']) for f in json.loads(probe.stdout)['frames']]
    need(len(times) >= 3 and times[0] <= start < contact < end <= times[-1], 'check the three event times (seconds)')
    frames = [min(range(len(times)),key=lambda i:abs(times[i]-t)) for t in (start,contact,end)]
    need(len(set(frames))==3, 'events must be in separate frames')
    filt = 'select=' + '+'.join(f'eq(n\\,{i})' for i in frames)
    filt += ',scale=480:270:force_original_aspect_ratio=decrease,pad=480:270:(ow-iw)/2:(oh-ih)/2'
    raw = subprocess.check_output(['ffmpeg','-nostdin','-xerror',*opts,'-map','0:v:0','-vf',filt,
                                   '-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'])
    size = 480*270*3
    need(len(raw)==3*size and len({raw[i:i+size] for i in range(0,len(raw),size)}) == 3,
         'missing or repeated key frames, inspect the animation')
    if out is not None:
        subprocess.run(['ffmpeg','-v','error','-n','-f','rawvideo','-pix_fmt','rgb24','-s','480x270','-i','-',
                        '-vf','tile=3x1','-frames:v','1',str(out/'frames.png')],input=raw,check=True)
    info=dict(frames=len(times),times_s=[times[i] for i in frames])
    if extract:
        return info
    need(marks and marks['video_sha256']==digest(path) and marks['times_s']==info['times_s'], 'need landmark observations from this video and timestamps')
    need(len(marks['points'])==3,'need three observations')
    samples=[relative_pixels(raw[i*size:(i+1)*size],pts) for i,pts in enumerate(marks['points'])]
    motion=math.dist(samples[0][0],samples[2][0])*min(s[1] for s in samples)
    # Require motion beyond twice the 2-pixel landmark picking uncertainty.
    need(motion>4,'no resolved part motion after camera compensation')
    return dict(info, relative_points=[s[0] for s in samples], displacement_px=motion)


def observations(path,revision,assembly_sha):
    marks=document(path.read_bytes(),exact=False)
    need(marks.get('revision')==revision and marks.get('assembly_sha256')==assembly_sha,
         'video observations from a different assembly or revision; re-export and retrack')
    need(len(marks['times_s'])==3,'select three video observations')
    return marks


def study_request(assembly,name,marks):
    need(assembly.suffix.lower()=='.sldasm' and name.strip(), 'expected SLDASM and study name')
    times=marks['native_s']
    need(len(times)==3 and all(type(t) in (int,float) and math.isfinite(t) for t in times)
         and 0<=times[0]<times[1]<times[2], 'check native times')
    need(marks['base'] and marks['moving'] and marks['base']!=marks['moving'],'select two different component instances')
    return dict(assembly=str(assembly.resolve()),study=name,base=marks['base'],moving=marks['moving'],native_s=times)


def study(assembly, name, marks, *, snapshot=None):
    # Bind only to the user's already reopened, saved active assembly.
    script = Path(__file__).with_name("study.ps1")
    request=study_request(assembly,name,marks)
    result = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-File',script],
                         env=dict(os.environ,CHECK_ASM=request['assembly'],CHECK_STUDY=name, CHECK_BASE=marks['base'],
                                  CHECK_MOVING=marks['moving'],CHECK_TIMES=','.join(map(str,marks['native_s']))), timeout=180, capture_output=True)
    need(result.returncode == 0, 'cannot sample native study; check read-only assembly, instance names and times: '+result.stderr.decode('utf8','replace')[:300])
    evidence=native_evidence(result.stdout,request)
    if snapshot is not None:
        with snapshot.open('xb') as f:
            f.write(result.stdout)
    return evidence


def native_evidence(blob,request):
    info=document(blob,exact=False)
    need(all(info.get(k)==v for k,v in request.items()),'native study request or event times changed')
    instances=info.get('instances')
    need(isinstance(instances,dict) and request['base'] in instances and request['moving'] in instances and
         all(Path(p).is_absolute() for p in instances.values()) and info['references']==list(instances.values()) and
         set(info['configurations'])==set(instances),'incomplete native instance references')
    seconds = info['seconds']
    need(type(seconds) in (int,float) and math.isfinite(seconds) and seconds>=request['native_s'][-1],
         'native events outside Motion Study duration')
    need(len(info['poses'])==3,'invalid native poses')
    poses=[play.pose(p) for p in info['poses']]
    # Reject roundoff in the relative rotation matrix and translation in metres.
    need(math.dist(poses[0][:9],poses[2][:9])>1e-6 or math.dist(poses[0][9:12],poses[2][9:12])>1e-6,
         'native study has no relative component motion')
    return dict(request,study_seconds=seconds,references=info['references'],native_poses=poses,
                configuration=info['configuration'],native_instances=instances,native_configurations=info['configurations'])


def specification(path):
    return document(path.read_bytes())


def design(path,plan=None):
    # Read acceptance limits directly. The CAD mapping may repeat but never override them.
    spec=specification(path)
    contract=path.with_name('criteria.json')
    need(contract.is_file() and not contract.samefile(path),'keep the approved criteria.json alongside the CAD mapping')
    terms=approval.approved(path.parent,plan,instance_names=spec.get('instances',{}))
    if terms['mode']=='part':
        need(service.part_configuration(spec)==terms['configuration'],
             'match the approved part configuration explicitly in design.json')
    for k,v in terms.items():
        need(k not in spec or spec[k]==v,'CAD mapping conflicts with approved '+k)
    need(not (set(spec)-terms.keys()-set('cad_sha256 source instances configurations clip'.split())),
         'move functional fields to criteria.json; check unsupported keys in CAD mapping')
    return {**spec,**terms}


def stamp(specfile,planfile,refs):
    # Record at acquisition. Recompute from the reopened assembly, never from CSV claims.
    spec=design(specfile,specification(Path(planfile)))
    return setup_digest(specfile,planfile,play.references(refs,spec['instances'],manual=True))


def setup_digest(specfile,planfile,refs):
    parts={name:digest(path) for name,path in refs.items()}
    payload=[{f:digest(specfile.with_name(f)) for f in approval.files(specfile.parent)},digest(specfile),digest(planfile),parts]
    return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()


def functional_inputs(data, plan, replay=False):
    specfile=Path(data['spec'])
    cad=data['assembly'] if plan is not None else data['cad']
    need(Path(cad).suffix.lower()==('.sldasm' if plan else '.sldprt'),'use the native part or assembly, not an export')
    files=data['files']
    def bind(path):
        name=str(path)
        if replay:
            need(name in files and files[name]==digest(path),'missing or changed functional source')
        else:
            files[name]=digest(path)
    need(cad in files and data['spec'] in files,'missing CAD or independent duty specification')
    contract=specfile.with_name('criteria.json')
    need(contract.is_file(),'missing approved criteria.json')
    spec=design(specfile,plan)
    for f in approval.files(specfile.parent):
        bind(specfile.with_name(f))
    service.intent(spec,plan,data['revision'],files[cad])
    source=(specfile.parent/spec['source']).resolve(strict=True)
    need(source.suffix.lower()=='.csv','expected synchronized measurement CSV')
    bind(source)
    if plan is not None:
        refs=play.references(data['references'],spec['instances'])
        need(data['configuration']==spec['configuration'] and data['native_configurations']==spec['configurations'] and
             {k:Path(v).name for k,v in data['native_instances'].items()}==spec['instances'],
             'native study instance, file or configuration differs from approved assembly')
        spec['_stamp']=setup_digest(specfile,data['plan'],refs)
        required=spec.get('clip_instances')
        links=spec['clip']
        need(isinstance(required,list) and len(required)==len(set(required)) and
             isinstance(links,dict) and set(required)==set(links)<=spec['instances'].keys(),
             'supply one clip receipt per required instance')
    else:
        if replay:
            need(data.get('configuration')==spec['configuration'],'wrong part configuration in receipt')
        else:
            data['configuration']=spec['configuration']
        links={} if spec['clip'] is None else {'':spec['clip']}
    targets=spec.get('clip_targets',{})
    need(isinstance(targets,dict) and set(targets)==(set(links) if plan is not None else ({'part'} if links else set())),
         'supply independent clip_targets for each linked component')
    for name,link in links.items():
        receipt=(specfile.parent/link).resolve(strict=True)
        bind(receipt)
        proof=verify(receipt,data['revision'],'clip')
        expected=refs[spec['instances'][name]] if plan is not None else cad
        need(Path(proof['cad']).samefile(expected),'clip proof from a different component')
        if plan is not None:
            need(proof['instance']==name and proof['configuration']==spec['configurations'][name],
                 'clip instance or configuration mismatch')
        else:
            need(proof['configuration']==spec['configuration'],'clip part configuration mismatch')
        match_targets(proof,targets[name if plan is not None else 'part'])
    return spec,source


def reading(path,key,**known):
    """The numbers at a dotted key of a JSON result, such as min or runs.-1.mises_at_points, and the place they were read from."""
    value=document(path.read_bytes())
    need(value.get('result') in (None,'pass','ok','clear','contact'),f"{path.name} says {value.get('result')}")
    place=[digest(path)]
    for step in [None,*key.split('.')]:
        if step is not None:
            if isinstance(value,list):
                step=range(len(value))[int(step)]      # -1 and the last index are the same place
            place.append(step)
            value=value[step]
        for k,v in known.items() if isinstance(value,dict) else ():
            need(value.get(k,v)==v,f'{path.name} was measured for another {k}: {value.get(k)}')
    return [scalar(v) for v in (value if isinstance(value,list) else [value])],tuple(place)


def trial(planfile,revision,signed,seen,files,issue=False):
    """A test piece that copies the interfaces of a signed revision. Its limits are read from that revision."""
    plan=specification(planfile)
    need(set(plan)=={'parent','cad','stl','material','scope','results','na','reply'},'check trial.json fields')
    scopefile=(planfile.parent/plan['scope']).resolve(strict=True)
    need(digest(scopefile)==seen,'the user confirmed another scope file')
    scope=document(scopefile.read_bytes())
    need(set(scope)=={'revision','parent_sha256','same','different'} and scope['different'],'scope file needs revision, parent_sha256, same and different')
    need(scope['revision']==revision and scope['parent_sha256']==signed,'the user confirmed another test piece or parent')
    parent=(planfile.parent/plan['parent']).resolve(strict=True)
    terms=approval.approved(parent)
    need(digest(parent/'approval.json')==signed,'not the parent approval kept by the host')
    need(revision.strip() and revision==revision.strip() and revision!=terms['revision'],'give the test piece its own revision: the finished part takes the full process')
    need(plan['material']==document((parent/'proposal.json').read_bytes())['material'],'other material than the parent: use the full process')
    need(isinstance(plan['reply'],str) and plan['reply'].strip(),'need the verbatim user confirmation of the test piece')
    need(scope['same'] and len({row[0] for row in scope['same']})==len(scope['same']),'list the copied interface dimensions, each once')
    need(all(isinstance(s,str) and s.strip() for s in scope['different']),'say what differs')
    for name,old,new,source in scope['same']:
        need(all(isinstance(s,str) and s.strip() for s in (name,source)),f'{name}: name each size and say where the parent gives it')
        need(scalar(old)==scalar(new),f'{name} differs from the parent: use the full process')
    rules={q['id']:q for q in terms['rules']}
    due={*rules,*(['no clip'] if terms['clip_targets'] else []),*(['no motion'] if terms['mode']!='part' else [])}      # with a space: never the id of a rule
    results,na=plan['results'],plan['na']
    need(set(results)<=rules.keys() and not set(results)&set(na) and set(results)|set(na)==due,
         'give a result or a reason in na for each of: '+', '.join(sorted(due)))
    need(results and all(isinstance(v,str) and v.strip() for v in na.values()),'need results, and a reason for each na')
    cad=(planfile.parent/plan['cad']).resolve(strict=True)
    need(cad.suffix.lower()=='.sldprt','use the native part, not an export')
    stl=(planfile.parent/plan['stl']).resolve(strict=True)
    need(stl.suffix.lower()=='.stl','give the exported STL')
    margins={}
    for key,given in results.items():
        q=rules[key]
        need(q['kind']!='resultant',f'{key}: a combined load needs the full process')
        if len(terms['cases'])==1 and isinstance(given,list):
            given={terms['cases'][0]:given}
        need(isinstance(given,dict) and set(given)==set(terms['cases']),f"{key}: give a reading for each load case, as "+json.dumps({c:['result.json','key'] for c in terms['cases']},ensure_ascii=False))
        lower=q['kind'] in ('gap','hold','return','min')
        limit=scalar(q['limit'])
        found,places=[],set()
        for case,(source,field) in given.items():
            path=(planfile.parent/source).resolve(strict=True)
            need(path not in (planfile,scopefile),f'{key}: give a measurement, not the plan')
            need(not issue or path.stat().st_mtime>=cad.stat().st_mtime,f'{path.name} is older than {cad.name}: measure again')
            some,place=reading(path,field,revision=revision,cad_sha256=digest(cad),configuration=terms['configuration'],case=case)
            need(some,f'{key}: no reading at {field}')
            need(place not in places or (q['kind']=='min' and q.get('unit')=='mm'),f'{key}: the same reading is given for two load cases')      # a wall is the same in all
            places.add(place)
            found+=some
            files[str(path)]=digest(path)
        need(q['kind'] not in ('min','max') or q.get('unit') not in service.LOAD_UNITS or min(found)>=0,f'{key}: a load is given as a magnitude')
        actual=min(found) if lower else max(found)
        margins[key]=(actual-limit)*(1 if lower else -1)
        strict=q.get('strict') or (limit==0 and q['kind'] in ('gap','return'))
        need(margins[key]>0 or (margins[key]==0 and not strict),f'{key}: {actual} fails the limit {limit}')
    for path in (planfile,scopefile,cad,stl,*(parent/f for f in approval.files(parent))):
        files[str(path)]=digest(path)
    return dict(plan=str(planfile),spec=str(parent/'criteria.json'),cad=str(cad),stl=str(stl),signed=signed,seen=seen,margins={k:str(v) for k,v in margins.items()})


def verify(receipt, revision, action, plate=None):
    need(action in ('clip','part','motion','trial'), 'expected design evidence')
    data = document(receipt.read_bytes(),exact=False)
    need(receipt.name == 'evidence.json' and data['action'] == action, 'wrong evidence type')
    need(data.get('format')==3, 'old receipt, rerun checks with raw evidence')
    if action == 'clip':
        need(data['valid'] and not data['missing'] and all(r['ok'] for r in data['rows']), 'failed check')
    if action == 'motion':
        need('trial' in data and 'plan' in data and 'operation' in data, 'animation alone is insufficient; run the working assembly trial')
        need(data.get('study_snapshot')==str(receipt.resolve().with_name('study.json')),
             'missing native study snapshot; rerun motion')
    need(revision == data['revision'], 'wrong revision')
    need(plate is None and 'plate' not in data, 'unexpected plate for design evidence')
    need(data['files'], 'empty evidence')
    for name, sha in data['files'].items():
        need(digest(name)==sha, f'changed file: {name}')
    if action=='trial':
        traced={}
        result=trial(Path(data['plan']),revision,data['signed'],data['seen'],traced)
        need(all(data.get(k)==v for k,v in result.items()) and data['files']==traced,'test piece evidence changed')
        return data
    plan=raw=None
    if action=='motion':
        need(all(data.get(key) in data['files'] for key in ('trial','plan','assembly','video','marks','study_snapshot')) and
             str(receipt.resolve().with_name('frames.png')) in data['files'] and
             all(ref in data['files'] for ref in data['references']),'incomplete operation evidence')
        marks=observations(Path(data['marks']),revision,data['files'][data['assembly']])
        request=study_request(Path(data['assembly']),data['study'],marks)
        native=native_evidence(Path(data['study_snapshot']).read_bytes(),request)
        need(all(data.get(k)==v for k,v in native.items()),'native study evidence changed')
        plan=specification(Path(data['plan']))
        raw=specification(Path(data['trial']))
        need(play.assess(plan,raw,revision)==data['operation'],'trial results changed')
    if action in ('motion','part'):
        need('spec' in data and 'function' in data,'rerun with an independent --spec and loaded measurements')
        spec,source=functional_inputs(data,plan,True)
        need(service.evaluate(spec,source,plan,raw)==data['function'],'functional evidence changed')
        if action=='motion':
            observed=video(Path(data['video']),*marks['times_s'],None,marks)
            need(all(data.get(k)==v for k,v in observed.items()),'video evidence changed')
    if action=='clip':
        traced = {}
        for k in ('table','requirements','cad'):
            need(data[k] in data['files'], 'missing load-case input')
        result = clip(Path(data['table']),Path(data['requirements']),revision,data['files'][data['cad']],traced)
        need(result['valid'] and all(data.get(k)==v for k,v in result.items()) and all(data['files'].get(k)==v for k,v in traced.items()), 'incomplete load evidence')
    return data


ERRORS=(ValueError,KeyError,IndexError,TypeError,OverflowError,AttributeError,csv.Error,InvalidOperation,OSError,subprocess.SubprocessError)


def receipts(folder,revision):
    found=sorted(folder.resolve().rglob('evidence.json'))
    need(found,'no evidence.json in '+str(folder))
    result={}
    for receipt in found:
        try:
            verify(receipt,revision,document(receipt.read_bytes(),exact=False)['action'])
            result[str(receipt)]='keep'
        except ERRORS as exc:
            result[str(receipt)]=f'rerun: {exc}'
    return result


def run(a):
    if a.action=='status':
        return receipts(a.folder,a.revision)
    if a.action=='stamp':
        return dict(setup_sha256=stamp(a.spec,a.plan,a.references))
    if a.action == 'archive':
        fields={'验收':('通过','未验','拒绝'), '仿真':('通过','失败','未做'), '实测':('通过','失败','未测')}
        rows=[line.strip().partition('=') for line in a.note.read_text(encoding='utf-8-sig').splitlines()]
        status={}
        for key,values in fields.items():
            found=[v.strip() for k,sep,v in rows if sep and k.strip()==key]
            options=(*values,'待核','不适用')
            need(len(found)==1 and found[0] in options, f"note.md needs exactly one {key}="+'|'.join(options))
            status[key]=found[0]
        return status
    if a.action == 'verify':
        return verify(a.receipt,a.revision,a.kind,getattr(a,'plate',None))
    if a.action=='clip' and not a.requirements:
        a.requirements=a.table.with_suffix('.required.csv')
        need(a.requirements.is_file(), 'missing independent requirements including worst cases')
    out = a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    if a.action=='frames':
        keys=video(a.video,a.start,a.contact,a.end,out,extract=True)
        template=dict(revision=a.revision,assembly_sha256=digest(a.assembly),video_sha256=digest(a.video),times_s=keys['times_s'],base='',moving='',native_s=[],points=[[],[],[]])
        (out/'marks.json').write_text(json.dumps(template,indent=2),encoding='utf8')
        return dict(keys,status='frames only, motion not verified')
    inputs = [getattr(a,k).resolve() for k in ('assembly','video','cad','table','requirements','marks','plan','spec') if getattr(a,k,None)]
    files = {str(f):digest(f) for f in inputs}
    data = dict(format=3, action=a.action, revision=a.revision, files=files)
    if a.action in ('part','motion'):
        need(getattr(a,'spec',None),'supply --spec from the selected design independently of the motion plan')
        data['spec']=str(a.spec.resolve())
    if a.action=='trial':
        data.update(trial(inputs[0],a.revision,a.signed,a.seen,files,issue=True))
    elif a.action=='part':
        data['cad']=str(a.cad.resolve())
        spec,source=functional_inputs(data,None)
        data['function']=service.evaluate(spec,source)
    elif a.action == 'clip':
        data.update(cad=str(a.cad.resolve()),table=str(a.table.resolve()),requirements=str(a.requirements.resolve()))
        data.update(clip(a.table,a.requirements,a.revision,files[data['cad']],files))
        if not data['valid']:
            (out/'failed.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
            raise ValueError(f'failed or missing checks, see {out}/failed.json')
    elif a.action == 'motion':
        marks=observations(a.marks,a.revision,files[str(a.assembly.resolve())])
        need(getattr(a,'plan',None),'declare the operating cycle with --plan before sampling')
        plan=specification(a.plan)
        data.update(assembly=str(a.assembly.resolve()),plan=str(a.plan.resolve()))
        service.intent(design(a.spec,plan),plan,a.revision,files[data['assembly']])
        data.update(video(a.video,a.start,a.contact,a.end,out,marks))
        snapshot=out/'study.json'
        data.update(study(a.assembly,a.study,marks,snapshot=snapshot))
        data.update(marks=str(a.marks.resolve()),study_snapshot=str(snapshot))
        files[str(snapshot)]=digest(snapshot)
        files.update({path:digest(path) for path in data['references']})
        spec,source=functional_inputs(data,plan)
        operation,trace=play.exercise(a.assembly,data['references'],a.plan,a.revision,out)
        files[str(trace)]=digest(trace)
        data['function']=service.evaluate(spec,source,plan,specification(trace))
        data.update(video=str(a.video.resolve()),
                    operation=operation,trial=str(trace))
    for f in out.iterdir():
        if f.suffix in ('.svg','.png'):
            files[str(f)] = digest(f)
    for name, sha in files.items():
        need(sha==digest(name), f'input changed during check: {name}')
    with (out/'evidence.json').open('x',encoding='utf8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action',required=True)
    p=actions.add_parser('stamp',help='before sampling, bind design, trial plan and all native reference files')
    p.add_argument('spec',type=Path)
    p.add_argument('plan',type=Path)
    p.add_argument('references',type=Path,nargs='+',help='one path per distinct file or per instance. Use unique filenames for different paths')
    actions.add_parser('archive', help='validate status fields in a new library note').add_argument('note',type=Path)
    p=actions.add_parser('status',help='after a change, list which receipts to keep and which checks to rerun')
    p.add_argument('revision')
    p.add_argument('folder',type=Path)
    for name, fields in dict(part='cad',trial='plan',clip='cad table',
                             frames='assembly video start contact end', motion='assembly study video start contact end', verify='receipt').items():
        p = actions.add_parser(name)
        p.add_argument('revision')
        for field in fields.split():
            p.add_argument(field, type={'study':str,'start':float,'contact':float,'end':float}.get(field,Path))
        if name == 'verify':
            p.add_argument('kind',choices=['clip','motion','part','trial'],help='motion checks study.json and replays the MP4 via ffprobe and ffmpeg without launching SolidWorks')
        else:
            p.add_argument('out',type=Path,help='new evidence directory')
        if name in ('motion','part'):
            p.add_argument('--spec',type=Path,required=True,help='CAD mapping beside approved criteria.json. For parts, match configuration in criteria, mapping and each sample. For joint loads, bind lock.components reverse and side to the two resultant channel IDs. For a single linear spring holding face set preload_mm and supply x_rate_N_per_mm, x_mu1, x_fit_mm, x_flex_mm instead of normal force. For gap, included=["fit","flex"] identifies losses already measured in poses; these CSV losses must be zero.')
        if name == 'trial':
            p.add_argument('--signed',required=True,help='approval_sha256 of the parent revision, as kept by the host')
            p.add_argument('--seen',required=True,help='SHA-256 of the scope file the user confirmed, as kept by the host')
        if name == 'motion':
            p.add_argument('--plan',type=Path,required=True,help='predeclared working assembly trial JSON')
            p.add_argument('--marks',type=Path,required=True,help='completed observations from frames')
        if name == 'clip':
            p.add_argument('--requirements',type=Path,help='required cases and limits set before calculation. For each pullout ramp add min_cycles in the requirements CSV and use {"limit":30,"min_cycles":2} as the pullout value in clip_targets.' )
    a = parser.parse_args()
    try:
        result = run(a)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except ERRORS as exc:
        sys.exit(f'Unverified: {exc}')


if __name__ == '__main__':
    main()
