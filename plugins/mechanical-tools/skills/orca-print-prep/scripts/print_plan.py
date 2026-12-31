"""Validate reviewed print inputs and compare them with the saved Orca project."""
from collections import Counter
import hashlib
import math
from pathlib import Path
from zipfile import ZipFile

import semantic_gate
from semantic_gate import require


OPTIONAL_SCALARS = ("outer_wall_speed", "inner_wall_speed", "sparse_infill_speed", "internal_solid_infill_speed",
                    "top_surface_speed", "initial_layer_speed", "initial_layer_infill_speed", "bridge_speed",
                    "support_speed", "support_interface_speed", "support_top_z_distance",
                    "support_bottom_z_distance", "support_object_xy_distance")
PROCESS_KEYS = ("layer_height", "wall_loops", "sparse_infill_density", "sparse_infill_pattern",
                "top_shell_layers", "bottom_shell_layers", "enable_support", "brim_type")
TUNING = ("nozzle_temperature_initial_layer", "nozzle_temperature", "travel_speed")
PROFILES = ("printer_settings_id", "nozzle_diameter", "print_settings_id", "filament_settings_id",
            "filament_type", "curr_bed_type")


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def text(value):
    return isinstance(value,str) and value.strip() and value.isprintable()


def validate_settings(settings):
    require(set((*PROFILES,*PROCESS_KEYS,*TUNING)) <= settings.keys(), 'incomplete print plan settings')
    for key,value in settings.items():
        items=value if isinstance(value,list) else [value]
        require(text(key) and items and all(map(text,items)), f'invalid print plan setting {key}')
    for key in ('filament_type','filament_settings_id','nozzle_diameter'):
        require(isinstance(settings[key],list) and len(settings[key])==1, f'expected one {key}')
    for key in ('printer_settings_id','print_settings_id','curr_bed_type',*PROCESS_KEYS):
        require(text(settings[key]), f'expected scalar {key}')
    for key in ('layer_height','nozzle_diameter',*TUNING):
        value=settings[key]
        if isinstance(value,list):
            require(len(value)==1, f'expected one {key}')
            value=value[0]
        require(math.isfinite(float(value)) and float(value)>0, f'invalid print plan {key}')
    for key in ('wall_loops','top_shell_layers','bottom_shell_layers'):
        value=settings[key]
        require(isinstance(value,str) and value.isdecimal() and int(value)>=int(key=='wall_loops'),
                f'invalid print plan {key}')
    for key in settings.keys() & set(OPTIONAL_SCALARS):
        value=settings[key]
        if isinstance(value,list):
            require(len(value)==1,f'expected one {key}')
            value=value[0]
        require(text(value),f'expected scalar {key}')
        n=float(value.removesuffix('%'))
        require(math.isfinite(n) and n>=0,f'invalid print plan {key}')
    density=settings['sparse_infill_density']
    require(text(density) and 0<=float(density.removesuffix('%'))<=100 and settings['enable_support'] in ('0','1'),
            'invalid print plan infill or support')


def bind_design(plan,files,meshes):
    origin=plan.get('origin')
    if origin=='external':
        return
    trials=[]
    require(isinstance(origin,dict) and origin,'declare print origin and current design receipts')
    for path,sha in origin.items():
        receipt=Path(path)
        require(receipt.is_absolute() and receipt.name=='evidence.json' and digest(receipt)==sha,
                'changed design evidence')
        data=semantic_gate.load_json(receipt.read_bytes())
        require(isinstance(data,dict) and data.get('format')==3 and data.get('action') in ('part','motion','trial')
                and isinstance(data.get('files'),dict) and isinstance(data.get('spec'),str)
                and Path(data['spec']).is_absolute(),'expected current design evidence')
        files[str(receipt.resolve())]=sha
        if data['action']=='trial':
            require(all(Path(f).is_file() and digest(f)==s for f,s in data['files'].items()),'changed file in the design evidence of the test piece')
            require('function' in data,'old receipt of the test piece: run check.py trial again')
            require(data['revision']==plan['revision'],'print a test piece under its own revision')
            trials.append(data['files'][data['stl']])
        for name in ('semantic.json','approval.json'):
            file=Path(data['spec']).with_name(name)
            require(str(file) in data['files'] and file.is_file() and digest(file)==data['files'][str(file)],
                    'missing or stale design review or approval')
            files[str(file.resolve())]=data['files'][str(file)]
    # A test piece is printed as a job of its own, from its own STL
    require(not trials or (len(origin)==1 and len(meshes)==len(plan['inputs'])==1 and {digest(m) for m in meshes}==set(trials)),
            'a test piece receipt does not cover this: print the test piece alone, from its own STL')


def read(folder):
    require(folder,'reviewed print plan required (--plan FOLDER)')
    folder=Path(folder).resolve()
    files={str(folder/name):digest(folder/name) for name in ('request.txt','print.json')}
    record=semantic_gate.validate(folder,'print')
    files[str(folder/'semantic.json')]=digest(folder/'semantic.json')
    token,_,docs=semantic_gate.snapshot(folder,'print')
    require(token==record['candidate_sha256'],'print plan changed during preflight')
    plan=docs['print']
    fields={'revision','mode','scope','plates','inputs','settings'}
    require(fields<=plan.keys()<=fields|{'constraints','origin'} and text(plan['revision']) and
            all(isinstance(plan.get(k,{}),dict) for k in ('inputs','plates','settings','constraints')),
            'invalid print plan fields')
    plates,inputs=plan['plates'],plan['inputs']
    scope,mode=plan['scope'],plan['mode']
    require(mode in ('prepare','inspect') and scope in ('single','whole','selective') and
            plates and inputs and (scope=='whole' or len(plates)==1), 'invalid print plan mode, scope or inputs')
    for n,row in plates.items():
        require(n.isdecimal() and int(n)>0 and n==str(int(n)) and isinstance(row,dict) and
                set(row)=={'objects','local_settings'} and isinstance(row['objects'],list) and
                row['objects'] and all(map(text,row['objects'])) and isinstance(row['local_settings'],dict),
                f'invalid print plan plate {n}')
        for oid,changes in row['local_settings'].items():
            require(oid.isdecimal() and isinstance(changes,list) and changes and
                    all(isinstance(item,list) and len(item)==4 and all(map(text,item)) and item[1].isdecimal()
                        and ((item[0]=='object' and item[1]==oid) or item[0].startswith('part:')) for item in changes),
                    f'invalid local settings on plate {n}')
    sources=[Path(name) for name in inputs]
    require(all(p.is_absolute() and p.is_file() for p in sources) and len(set(p.resolve() for p in sources))==len(inputs),
            'missing or duplicate print plan inputs')
    projects=[p for p in sources if p.suffix.lower()=='.3mf']
    meshes=[p for p in sources if p.suffix.lower()=='.stl']
    require(len(projects)<=1 and len(projects)+len(meshes)==len(sources),'unknown input or extra project')
    if mode=='inspect':
        require(projects and not meshes and scope!='selective' and not plan['settings'] and 'origin' not in plan,
                'read-only inspect requires one original project and no tuning')
    else:
        bind_design(plan,files,meshes)
        require((scope=='single' and not projects) or scope=='whole' or
                (scope=='selective' and projects),'expected original 3MF for edits or STL for single')
        names={name[:-4] if name.lower().endswith('.stl') else name
               for row in plates.values() for name in row['objects']}
        stems={p.stem for p in meshes}
        require(len({p.stem.casefold() for p in meshes})==len(meshes) and
                (stems<=names if projects else stems==names),'print plan objects must match STL names or stems')
        validate_settings(plan['settings'])
    for p,sha in zip(sources,inputs.values()):
        require(digest(p)==sha, f'changed print plan input: {p}')
        files[str(p.resolve())]=sha
    return plan,token,files


def match(plan,job,plate,revision,scope,original=None,sliced=None):
    plates=plan['plates']
    require(plan['revision']==revision and plan['scope']==scope and plate in plates,
            'revision, scope or plate differs from reviewed print plan')
    actual={p['plate']:p for p in job['plates'] if scope!='selective' or p['plate']==plate}
    require(actual.keys()==plates.keys(), 'plate list differs from reviewed print plan')
    for n,row in actual.items():
        require(Counter(row['objects'])==Counter(plates[n]['objects']), 'objects or copies differ from reviewed print plan')
        require(row['local_settings']==plates[n]['local_settings'], 'local settings differ from reviewed print plan')
    source=next((Path(f).resolve() for f in plan['inputs'] if Path(f).suffix.lower()=='.3mf'),None)
    if plan['mode']=='inspect':
        require(not sliced and Path(job['project']).resolve()==source,'inspect only the reviewed original 3MF')
    elif scope=='selective':
        require(original and original.resolve()==source,'baseline differs from reviewed print plan input')
    if source and plan['mode']=='prepare':
        require(not Path(job['project']).samefile(source),'save edits to a new project')
    with ZipFile(job['project']) as z:
        config=semantic_gate.load_json(z.read('Metadata/project_settings.config'))
    for key,value in plan['settings'].items():
        require(config.get(key)==value, f'{key} differs from reviewed print plan')
