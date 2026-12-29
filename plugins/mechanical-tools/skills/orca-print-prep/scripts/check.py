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
from paths import digest, snapshot, preview, heat_only


def need(ok, message):
    if not ok:
        raise ValueError(message)


def document(blob):
    def unique(pairs):
        result={}
        for key,value in pairs:
            need(key not in result,'duplicate JSON key: '+key)
            result[key]=value
        return result
    return json.loads(blob,object_pairs_hook=unique)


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
    lines = [f"## {data['revision']} · 盘 {data['plate']}", "",
             f"[可编辑 3MF]({project.as_uri()})", "",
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
        target=plate if any(p.get('sliced') is False for p in data['plates']) else None
        job=orca.inspect(Path(data['project']),sliced=sliced,target=target)
        need(job['plates']==data['plates'] and job['settings']==data['settings'], 'slice metadata changed')
        if sliced:
            check_native(data['plate_slice'],job['plates'])
        need(data['snapshot']==snapshot(Path(data['project']),plate,sliced,screen=True), 'stale slice evidence')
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
        source = a.mcp[0] if a.mcp else a.project
        need(prior.get('movement') != current['movement'] or heat_only(source,a.plate,prior,current), 'changed layout with stale G-code; re-slice target')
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


def run(a):
    if a.action == 'verify':
        return verify(a.receipt,a.revision,a.kind,a.plate)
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
        if a.baseline:
            compare(a,current,files)
        else:
            need(len(result['plates'])==1 or a.all_plates, 'need copy receipt for an external multi-plate edit')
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
