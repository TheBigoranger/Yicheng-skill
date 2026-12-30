"""Check OrcaSlicer projects and actual toolpaths offline. Run ACTION --help for arguments."""
import argparse
import csv
import json
import math
from pathlib import Path
import shutil
import sys
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import orca
import print_plan
from paths import digest, snapshot, preview, tuning_only, positive
from semantic_gate import require as need, load_json as document


def handoff(data, out):
    project = Path(data['project'])
    need(project.suffix.lower()=='.3mf', 'expected editable 3MF')
    need(data['snapshot'].get('gcode_sha256') == data['gcode_sha256'],
         'missing or mismatched extrusion check, rerun paths with the sliced data')
    envelope = data['snapshot']['extrusion']
    plate = next((p for p in data['plates'] if p['plate']==data['plate']),None)
    need(plate and plate.get('sliced') is not False,'select the sliced plate in the project')
    def labels(items):
        return '、'.join(' '.join(item.split()) for item in items) or '无'
    limits = '，'.join(f"{axis} [{lo:.3f}, {hi:.3f}]" for axis,lo,hi in
                       zip('XYZ', envelope['min_mm'], envelope['max_mm']))
    link='只读原件 3MF' if data.get('mode')=='inspect' else '可编辑 3MF'
    lines = [f"## {data['revision']} · 盘 {data['plate']}", "",
             f"检查范围为 {data.get('scope','single')}，挤出与预览仅核本盘。", "",
             f"[{link}]({project.as_uri()})", "",
             f"共 {plate['layers']} 层，预计 {plate['seconds']} 秒，耗材 {plate['grams']} g。", "",
             f"    对象  {labels(plate['objects'])}", f"    警告  {labels(plate['warnings'])}", "",
             f"逐层挤出中心线范围（mm）为 {limits}。"
             f"离预设床边最近 {envelope['xy_margin_mm']:.3f} mm，高度余量 {envelope['z_margin_mm']:.3f} mm。",
             "未计线宽、清嘴线和空移，未验证真机。", ""]
    for layer in data['segments']:
        svg = out / f"plate{data['plate']}-L{layer}.svg"
        need(str(svg) in data['files'], 'missing preview')
        lines.append(f"[第 {layer} 层走线]({svg.as_uri()})")
    return '\n'.join(lines)+'\n'


def check_native(path, plates):
    result=json.loads(Path(path).read_bytes())
    rows=result['plates']
    expected={int(p['plate'])-1:p for p in plates if p.get('sliced') is not False}
    need(result.get('status')=='done' and len(rows)==len(expected) and
         all(type(r['index']) is int for r in rows) and
         {r['index'] for r in rows}==set(expected), 'plate_slice must finish on exactly the authorized plate indices')
    for row in rows:
        plate=expected[row['index']]
        need(row.get('outcome')=='ok' and type(row['layers']) is int and row['layers']==plate['layers'] and
             type(row['time_s']) is int and type(row['filament_g']) in (int,float) and
             row['time_s']==plate['seconds'] and math.isclose(row['filament_g'],plate['grams'],abs_tol=0.01),
             'plate_slice disagrees with the sliced archive; re-slice and export from the same session')


def verify(receipt, revision, action, plate=None):
    need(action in ('paths','copy'), 'expected print evidence')
    data = document(receipt.read_bytes())
    need(receipt.name == 'evidence.json' and data['action'] == action, 'wrong evidence type')
    need(data.get('format')==3, 'old receipt, rerun checks with raw evidence')
    if action == 'paths':
        plan,token,bindings=print_plan.read(data.get('plan'))
        need(token==data.get('candidate_sha256') and plan['mode']==data.get('mode') and
             bindings.items()<=data['files'].items(), 'missing or changed reviewed print plan')
        need(data['gcode_sha256'] and data['segments'] and all(data['segments'].values()), 'missing toolpaths')
    need(revision == data['revision'], 'wrong revision')
    need(plate == data.get('plate'), 'wrong or missing plate')
    need(data['files'], 'empty evidence')
    for name, sha in data['files'].items():
        need(digest(name)==sha, f'changed file: {name}')
    if action=='paths':
        out=receipt.resolve().parent
        package=out/'delivery.md'
        need(str(package) in data['files'] and data['project'] in data['files'] and
             package.read_text(encoding='utf8')==handoff(data,out), 'missing editable 3MF, preview link or inconsistent extrusion report')
        sliced=data.get('sliced')
        if sliced:
            need(sliced in data['files'] and data['plate_slice'] in data['files'], 'missing native slice evidence')
        scope=data.get('scope')
        need(scope in ('selective','single','whole'), 'missing verification scope')
        need((scope=='selective')==bool(data.get('baseline')) and
             (scope=='selective' or not data.get('approved')), 'invalid baseline for scope')
        need(scope!='single' or len(data['plates'])==1,'single scope needs one plate')
        target=plate if scope=='selective' else None
        job=orca.inspect(Path(data['project']),sliced=sliced,target=target)
        need(job['plates']==data['plates'] and job['settings']==data['settings'], 'slice metadata changed')
        if sliced:
            check_native(data['plate_slice'],job['plates'])
        need(data['snapshot']==snapshot(Path(data['project']),plate,sliced,screen=True), 'stale slice evidence')
        original=None
        if target:
            baseline=Path(data['baseline'])
            approved=Path(data['approved']) if data.get('approved') else None
            checked={str(f):digest(f) for f in (baseline,approved) if f}
            original=compare(argparse.Namespace(baseline=baseline,approved=approved,project=Path(data['project']),mcp=sliced,
                                       revision=revision,plate=plate),data['snapshot'],checked)
            need(checked.items()<=data['files'].items(), 'incomplete baseline evidence')
        print_plan.match(plan,job,plate,revision,scope,original,sliced)
        row=next(p for p in job['plates'] if p['plate']==plate)
        fresh=preview(Path(data['project']),row,map(int,data['segments']),out,sliced,verify=True)
        need(fresh['gcode_sha256']==data['gcode_sha256'] and fresh['gcode']==data['gcode'] and
             {str(k):v for k,v in fresh['segments'].items()}==data['segments'], 'preview segments differ')
    elif action=='copy':
        need(data['source'] in data['files'] and data['snapshot']==snapshot(Path(data['source']),plate),'invalid plate baseline')
    return data


def compare(a, current, files):
    base = verify(a.baseline,a.revision,'copy',a.plate)
    original = Path(base['source'])
    need(not a.project.samefile(original) and not a.project.samefile(base['work']), 'save to a new 3MF')
    prior = base['snapshot']
    need(prior['protected']==current['protected'], 'non-target plate or shared settings changed')
    files.update(base['files'])
    if prior['layout'] != current['layout']:
        need(getattr(a,'mcp',None) or prior['local_settings']==current['local_settings'],
             'changed local object settings require a separate sliced export with matching settings')
        if prior['tuning']['travel_speed']!=current['tuning']['travel_speed']:
            need(current['nominal_moves']>0,'changed travel speed missing from XY travel moves')
            old=prior['tuning']['travel_speed']
            if old is not None:
                feed=60*positive(old,'old travel speed')
                need(not any(math.isclose(f,feed,abs_tol=.001) for f in current['other_feeds']),
                     'old travel speed still present in XY travel moves')
        changed=all(prior.get(k)!=current[k] for k in ('movement','all_extrusions'))
        # Only a screened original can establish that the model toolpath changed.
        if prior.get('movement'):
            try:
                orca.inspect(original,target=a.plate,preserve_others=bool(getattr(a,"mcp",None)))
                if changed:
                    snapshot(original,a.plate,screen=True,positions=True)
            except (ValueError,KeyError,ParseError,BadZipFile) as err:
                raise ValueError(f'invalid slice baseline: {err}') from err
        same_path=prior.get('movement')==current['movement']
        need(changed or (same_path and tuning_only(prior,current)), 'changed layout with stale G-code; re-slice target')
        need(a.approved, 'changed target needs an approved pre-slice copy receipt')
    if a.approved:
        plan=verify(a.approved,a.revision,'copy',a.plate)
        need(not a.project.samefile(plan['source']) and not a.project.samefile(plan['work']), 'save independently of approved input')
        if prior['layout']!=current['layout']:
            need(not plan['snapshot'].get('movement') or plan['snapshot']['movement']==prior.get('movement'),
                 'use a pre-slice layout, not another already-sliced output')
        need(plan['snapshot']['layout']==current['layout'] and plan['snapshot']['protected']==current['protected'],
             'final placement or settings differ from approved input')
        files.update(plan['files'])
    return original


def run(a):
    if a.action == 'verify':
        return verify(a.receipt,a.revision,a.kind,a.plate)
    if a.action in ('print-plan','paths'):
        plan,token,bindings=print_plan.read(getattr(a,'plan',None))
        if a.action=='print-plan':
            return dict(candidate_sha256=token,**plan)
        if plan['scope']=='selective':
            need(a.baseline,'selective edits require --baseline with the original copy receipt')
    out = a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    inputs = [getattr(a,k).resolve() for k in ('project','baseline','approved') if getattr(a,k,None)]
    files = {str(f):digest(f) for f in inputs}
    data = dict(format=3, action=a.action, revision=a.revision, files=files)
    if a.action == 'copy':
        need(a.plate.isdecimal() and int(a.plate)>0, 'copy expects a 1-based project plate number')
        data['snapshot']=snapshot(a.project,a.plate)
        copy = out/'work.3mf'
        shutil.copyfile(a.project,copy)
        need(digest(copy)==files[str(a.project.resolve())], 'copy mismatch')
        data.update(plate=a.plate,mcp_plate=int(a.plate)-1,source=str(a.project.resolve()),work=str(copy))
    elif a.action == 'paths':
        data.update(plan=str(Path(a.plan).resolve()),candidate_sha256=token,mode=plan['mode'])
        files.update(bindings)
        whole=getattr(a,'all_plates',False)
        need(a.project.suffix.lower()=='.3mf','expected editable 3MF')
        need(not a.approved or a.baseline, 'approved input needs original baseline')
        sliced=None
        if a.mcp:
            sliced,reply=a.mcp
            data.update(sliced=str(sliced.resolve()),plate_slice=str(reply.resolve()))
            files.update({str(f.resolve()):digest(f) for f in a.mcp})
        result = orca.inspect(a.project,target=a.plate if a.baseline else None,sliced=sliced)
        if a.mcp:
            check_native(reply,result['plates'])
        plate = next((p for p in result['plates'] if p['plate']==a.plate),None)
        need(plate, 'unknown plate')
        current=snapshot(a.project,a.plate,sliced,screen=True)
        data.update(snapshot=current,project=str(a.project.resolve()))
        original=None
        if a.baseline:
            need(not whole,'selective and whole-job scopes conflict')
            data.update(scope='selective',baseline=str(a.baseline.resolve()))
            if a.approved:
                data['approved']=str(a.approved.resolve())
            original=compare(a,current,files)
        else:
            need(len(result['plates'])==1 or whole, 'need copy receipt for an external multi-plate edit')
            data['scope']='whole' if whole else 'single'
        print_plan.match(plan,result,a.plate,a.revision,data['scope'],original,sliced)
        data.update(plate=a.plate,plates=result['plates'],settings=result['settings'])
        data.update(preview(a.project,plate,a.layers,out,sliced))
    for f in out.iterdir():
        if f.suffix in ('.svg','.png'):
            files[str(f)] = digest(f)
    if a.action=='paths':
        package=out/'delivery.md'
        package.write_text(handoff(data,out), encoding='utf8', newline='\n')
        files[str(package)]=digest(package)
        data['delivery']=str(package)
    for name, sha in files.items():
        need(sha==digest(name), f'input changed during check: {name}')
    with (out/'evidence.json').open('x',encoding='utf8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action',required=True)
    actions.add_parser('print-plan',help='validate reviewed print parameters before work').add_argument('plan',type=Path)
    for name in ('copy','paths','verify'):
        p = actions.add_parser(name)
        p.add_argument('revision')
        if name == 'verify':
            p.add_argument('receipt',type=Path)
            p.add_argument('kind',choices=['paths'])
            p.add_argument('--plate',required=True)
        else:
            p.add_argument('project',type=Path)
            p.add_argument('plate')
            p.add_argument('out',type=Path,help='new evidence directory')
        if name == 'paths':
            p.add_argument('--plan',type=Path,required=True,help='reviewed print plan directory')
            p.add_argument('--mcp',type=Path,nargs=2,metavar=('SLICED_3MF','PLATE_SLICE_JSON'),
                           help='Match project_save with project_export sliced_3mf and the plate_slice JSON result. Omit for embedded G-code (orca.py --help).')
            p.add_argument('--approved',type=Path,help='pre-slice copy receipt of authorized target layout')
            group = p.add_mutually_exclusive_group()
            group.add_argument('--baseline',type=Path,help='copy evidence.json for an external project')
            group.add_argument('--all-plates',action='store_true',help='new job or review of all plates, no selective edits')
            p.add_argument('--layers',type=int,nargs='+',default=[],help='additional 1-based layers')
    a = parser.parse_args()
    try:
        result = run(a)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ValueError,KeyError,IndexError,TypeError,OverflowError,AttributeError,csv.Error,OSError,ParseError,BadZipFile) as exc:
        sys.exit(f'Unverified: {exc}')


if __name__ == '__main__':
    main()
