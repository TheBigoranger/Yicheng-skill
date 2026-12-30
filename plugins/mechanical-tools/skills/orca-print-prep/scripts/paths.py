"""Read Orca plate state and render selected layers of linear FDM G-code."""
import hashlib
import json
import math
import re
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import geometry
from orca import meta, TUNING, local_process
from print_plan import digest


def plates(z):
    if len(z.namelist()) != len(set(z.namelist())):
        raise ValueError("ambiguous ZIP entries")
    model = ET.fromstring(z.read("Metadata/model_settings.config"))
    rows = model.findall("plate")
    by_id = {meta(p)["plater_id"]: p for p in rows}
    if not by_id or len(by_id) != len(rows):
        raise ValueError("missing or duplicate plate ID")
    # A missing plate mapping cannot turn an embedded slice into an unsliced baseline.
    members={key for key in z.namelist() if key.lower().endswith('.gcode')}
    for number,plate in by_id.items():
        member=meta(plate).get('gcode_file')
        if member:
            if member!=f'Metadata/plate_{number}.gcode' or member not in members:
                raise ValueError('invalid G-code mapping for plate '+number)
            members.remove(member)
    if members:
        raise ValueError('missing G-code mapping: '+', '.join(sorted(members)))
    return model, by_id


def xml_bytes(node):
    return ET.canonicalize(ET.tostring(node,encoding='unicode'), strip_text=True).encode('utf8')


def shared_inputs(z, model, by_id, target):
    # Preserve unparsed editable data (height ranges, pauses, variable layers) as shared state.
    known={'Metadata/'+name for name in ('model_settings.config','project_settings.config',
                                         'slice_info.config','filament_sequence.json')}
    for n in by_id:
        known.update(f'Metadata/plate_{n}.{ext}' for ext in ('json','gcode','gcode.md5'))
    extra={name:hashlib.sha256(z.read(name)).hexdigest() for name in z.namelist()
           if name.startswith('Metadata/') and name not in known and not name.endswith(('.png','.jpg','.rels','/'))}
    if 'Metadata/filament_sequence.json' in z.namelist():
        sequence=json.loads(z.read('Metadata/filament_sequence.json'))
        for plate,value in sequence.items():
            if plate!=f'plate_{target}':
                extra['sequence/'+plate]=value
    extra['config']=[hashlib.sha256(xml_bytes(node)).hexdigest() for node in model
                     if node.tag not in ('object','plate') and
                     (node.tag!='assemble' or len(node) or node.attrib or (node.text or '').strip())]
    return json.dumps(extra,sort_keys=True).encode()


def snapshot(path, target, sliced=None, *, screen=False, positions=False):
    """Compare plate configuration, object geometry, placement and shared process settings."""
    with ZipFile(path) as z:
        model, by_id = plates(z)
        if target not in by_id:
            raise ValueError("target plate not found")
        root = geometry.root_model(z)
        bounds = {}
        dependencies = geometry.validate(z, root, bounds=bounds, model=model, target=target)
        unmatched=set(bounds)
        state = {}
        conf = json.loads(z.read("Metadata/project_settings.config"))
        shared=shared_inputs(z,model,by_id,target)
        slices = {}
        if "Metadata/slice_info.config" in z.namelist():
            for item in ET.fromstring(z.read("Metadata/slice_info.config")).findall("plate"):
                key = meta(item)["index"]
                if key in slices or key not in by_id:
                    raise ValueError("ambiguous slice IDs")
                slices[key] = xml_bytes(item)
        current = {}
        overrides={}
        densities=[]
        for number, plate in by_id.items():
            h = hashlib.sha256()
            member = meta(plate).get('gcode_file')
            if sliced and number == target:
                member = f'Metadata/plate_{number}.gcode'
            if member:
                if number != target:
                    h.update(z.read(member))
                else:
                    motion = hashlib.sha256()
                    if screen and (len(conf['filament_type'])!=1 or not all(k in conf for k in TUNING)):
                        raise ValueError('need a single material, nozzle temperatures and travel speed')
                    audit=geometry.Extrusions(z,model,plate,number,bounds,conf) if screen else None
                    with ZipFile(sliced or path) as source, source.open(member) as gcode:
                        sha, layers, envelope = draw(gcode, [1] if positions else [], motion, conf if screen else None,
                                                travel=conf.get('travel_speed'), stats=current, audit=audit)
                    if screen:
                        audit.finish(envelope)
                        if positions:
                            validate_positions(z,model,root,plate,number,layers[1])
                        current['extrusion'] = envelope
                        current['gcode_sha256'] = sha
                    current['movement'] = motion.hexdigest()
            if number != target:
                h.update(slices.get(number,b"no slice"))
                for key in (f"Metadata/plate_{number}.json",f"Metadata/plate_{number}.gcode.md5"):
                    if key in z.namelist():
                        h.update(z.read(key))
            for field in plate.findall("metadata"):
                if field.get("key") in ("gcode_file", "thumbnail_file", "thumbnail_no_light_file", "top_file", "pick_file"):
                    plate.remove(field)
                # 2.6 materializes the single slot's inherited zero volume map after slicing.
                elif (number == target and field.get('key') == 'filament_volume_maps' and field.get('value') == '0'
                      and conf.get('filament_volume_map') == ['0'] and len(conf.get('filament_type', [])) == 1):
                    plate.remove(field)
            h.update(xml_bytes(plate))
            for inst in plate.findall("model_instance"):
                data = meta(inst)
                oid, index = int(data["object_id"]), int(data["instance_id"])
                items = root.findall(f"./{geometry.CORE}build/{geometry.CORE}item[@objectid='{oid}']")
                if number == target and not items:
                    raise ValueError("target object missing in 3D model")
                if not 0 <= index < len(items):
                    raise ValueError("unresolved plate instance")
                if (str(oid),index) not in unmatched or (number==target and items[index].get('printable','1') not in ('1','true')):
                    raise ValueError("duplicate or disabled plate instance")
                unmatched.remove((str(oid),index))
                obj = root.find(f"./{geometry.CORE}resources/{geometry.CORE}object[@id='{oid}']")
                settings = model.find(f"object[@id='{oid}']")
                if obj is None or settings is None:
                    raise ValueError("missing object definition")
                if number==target:
                    if local_process(settings):
                        overrides[str(oid)]=local_process(settings)
                    density=meta(settings).get('sparse_infill_density',conf.get('sparse_infill_density'))
                    densities.append(density)
                    densities.extend(meta(p).get('sparse_infill_density',density) for p in settings.findall('part'))
                for node in (items[index], settings, obj):
                    h.update(xml_bytes(node))
                for data in dependencies[str(oid)]:
                    h.update(data)
            if number == target:
                current['local_settings']=overrides
                if screen and current.get('sparse_infill') and densities and all(
                        float(str(v).removesuffix('%'))==0 for v in densities):
                    raise ValueError('sparse infill extrusion conflicts with zero infill settings')
                h.update(shared)
                fixed=h.copy()
                fixed.update(json.dumps({k:v for k,v in conf.items() if k not in TUNING},sort_keys=True).encode())
                current.update(without_tuning=fixed.hexdigest(),temperature=conf.get('nozzle_temperature'),
                               tuning={k:conf.get(k) for k in TUNING})
                h.update(json.dumps(conf, sort_keys=True).encode())
                current['layout'] = h.hexdigest()
            else:
                state[number] = h.hexdigest()
        if unmatched:
            raise ValueError("3MF build instances missing from plate layout")
        # Process settings are shared only when another plate exists.
        protected = shared + (json.dumps(conf,sort_keys=True).encode() if state else b'')
        state['shared'] = hashlib.sha256(protected).hexdigest()
        current['protected'] = state
        return current


def bed_limits(config):
    corners = [tuple(map(float, p.split('x'))) for p in config['printable_area']]
    height = float(config['printable_height'])
    if (len(corners) != 4 or len(set(corners)) != 4 or height <= 0 or not math.isfinite(height)
            or any(len(p) != 2 or not all(map(math.isfinite, p)) for p in corners)
            or any(a != x and b != y for (a,b),(x,y) in zip(corners, corners[1:]+corners[:1]))
            or config.get('bed_exclude_area') not in (None, [], ['0x0'])):
        raise ValueError('need a rectangular bed without exclusion zones, check the effective bed in Orca')
    x, y = zip(*corners)
    if min(x) == max(x) or min(y) == max(y):
        raise ValueError('invalid printable_area')
    return [min(x), min(y), 0.], [max(x), max(y), height]


def positive(value, label):
    if isinstance(value,list) and len(value)==1:
        value=value[0]
    if type(value) not in (str,int,float) or not math.isfinite(float(value)) or float(value)<=0:
        raise ValueError(f'invalid single {label}')
    return float(value)


def extends_line(x,y,u,v,a,b):
    if None in (x,y,u,v,a,b):
        return False
    if x==u==a:
        return y<v<b or y>v>b
    if y==v==b:
        return x<u<a or x>u>a
    if not ((x<u<a or x>u>a) and (y<v<b or y>v>b)):
        return False
    # Compare decimal G-code coordinates without rounding small bends into straight lines.
    x,y,u,v,a,b=map(Decimal,map(str,(x,y,u,v,a,b)))
    return (u-x)*(b-v)==(v-y)*(a-u)


class PathHash:
    """Keep only the last straight run. Screen and render the original moves."""
    def __init__(self,digest):
        self.digest=digest
        self.last=None

    def add(self,layer,x,y,a,b,feed=''):
        if self.last:
            n,s,t,u,v,speed=self.last
            if n==layer and speed==feed and u==x and v==y and extends_line(s,t,x,y,a,b):
                x,y=s,t
            else:
                self.flush()
        self.last=layer,x,y,a,b,feed

    def flush(self):
        if self.last:
            layer,x,y,a,b,feed=self.last
            self.digest.update(f'{layer}:{x},{y}>{a},{b}{feed}\n'.encode('ascii'))
            self.last=None


# A blank or unknown type cannot end the startup purge and certify model extrusion.
MODEL_FEATURES = {b'INNER WALL', b'OUTER WALL', b'OVERHANG WALL', b'SPARSE INFILL',
                  b'INTERNAL SOLID INFILL', b'TOP SURFACE', b'BOTTOM SURFACE', b'BRIDGE',
                  b'INTERNAL BRIDGE', b'GAP INFILL', b'IRONING', b'SKIRT', b'BRIM',
                  b'SKIRT/BRIM', b'SUPPORT', b'SUPPORT INTERFACE', b'SUPPORT TRANSITION',
                  b'SUPPORT MATERIAL', b'SUPPORT MATERIAL INTERFACE', b'RAFT'}


def draw(stream, chosen, movements=None, config=None, *, travel=None, stats=None, audit=None):
    """Read absolute linear moves in mm. Screen both endpoints of each depositing segment."""
    layers = {n: [] for n in chosen}
    x = y = z = None
    feed=active=None
    deposited=0
    baseline=stats is not None and config is None
    custom=False
    layer_started=False
    declared_layers=set()
    extrusion=PathHash(movements) if movements is not None else None
    # Moving a layer comment must not make identical toolpaths look re-sliced.
    complete=PathHash(hashlib.sha256()) if stats is not None else None
    travel_moves=PathHash(hashlib.sha256())
    committed=travel_moves.digest.copy()
    matched=0
    other=set()
    pending=set()
    pending_matches=0
    nominal=60*positive(travel,'travel speed') if travel is not None else None
    temperatures=None
    wrong_heat=None
    sparse=False
    layer_header=False
    if config is not None:
        low, high = bed_limits(config)
        lower, upper = [math.inf]*3, [-math.inf]*3
        if any(k in config for k in TUNING[:2]):
            temperatures=[positive(config.get(k),k) for k in TUNING[:2]]
    declared = None
    e, layer, relative = 0., 0, False
    fingerprint = hashlib.sha256()
    for raw in stream:
        fingerprint.update(raw)
        if raw.lstrip().startswith(b';'):
            tag=raw.lstrip()[1:].strip().upper()
            key,colon,value=tag.partition(b':')
            if colon and key.rstrip()==b'TYPE':
                layer_header=False
                feature=value.partition(b';')[0].strip()
                if feature==b'CUSTOM':
                    custom=True
                elif feature in MODEL_FEATURES:
                    custom=False
                elif config is not None and (not feature or feature.startswith(b'CUSTOM')):
                    raise ValueError('ambiguous custom feature, review the layer in Orca')
                sparse=feature==b'SPARSE INFILL'
                if not custom:
                    layer_started=True
            elif re.match(rb'(?:BEFORE|AFTER)_LAYER_CHANGE\b',tag):
                if config is not None and layer and layer==deposited:
                    raise ValueError('layer change annotation after extrusion')
                layer_started=True
        # Orca also emits HEIGHT for individual bridge and wall features.
        if audit is not None and (raw.startswith(b';Z:') or layer_header and raw.startswith(b';HEIGHT:')):
            audit.marker(layer,raw)
        if baseline and raw.startswith(b'; total layers count = '):
            declared_layers.add(raw.partition(b' = ')[2].strip())
        if raw.strip() == b";LAYER_CHANGE":
            if (baseline or config is not None) and deposited!=layer:
                raise ValueError(f'layer {layer}: no XY extrusion')
            layer += 1
            layer_header=True
            sparse=False
        if config is not None and raw.startswith(b"; "):
            if raw.startswith(b"; max_z_height:"):
                if declared is not None:
                    raise ValueError("duplicate max_z_height")
                declared = float(raw.split(b':',1)[1])
            elif raw.startswith(b"; printable_height = ") and float(raw.partition(b'=')[2]) != high[2]:
                raise ValueError("G-code and project printable_height differ")
            elif raw.startswith(b"; printable_area = "):
                points = raw.partition(b'=')[2].decode('ascii').strip().split(',')
                if bed_limits(dict(config, printable_area=points)) != (low,high):
                    raise ValueError("G-code and project printable_area differ")
        fields = raw.partition(b";")[0].upper().split()
        if not fields:
            continue
        layer_header=False
        cmd, *args = fields
        if cmd in (b"M82", b"M83"):
            relative = cmd == b"M83"
        elif cmd in (b'M104',b'M109') and temperatures:
            targets=[t for t in args if t!=b'T0']
            if (len(targets)!=1 or len(args)>2 or targets[0][:1] not in
                    ((b'S',b'R') if cmd==b'M109' else (b'S',))):
                raise ValueError('ambiguous nozzle temperature command')
            if not re.fullmatch(rb'[SR]\d+(?:\.\d+)?',targets[0]):
                raise ValueError('invalid nozzle temperature syntax')
            active=float(targets[0][1:])
            if not math.isfinite(active) or active<0:
                raise ValueError('invalid nozzle temperature')
        elif cmd in (b"G0", b"G1", b"G92"):
            # Signed zero must not change the travel or extrusion path fingerprints.
            values = {t[:1]: float(t[1:]) or 0.0 for t in args}
            if (len(values) != len(args) or not values.keys() <= {b'X',b'Y',b'Z',b'E',b'F'}
                    or not all(map(math.isfinite, values.values())) or any(b'E' in t[1:] or b'_' in t for t in args)):
                raise ValueError("invalid coordinates")
            a, b, c = values.get(b'X', x), values.get(b'Y', y), values.get(b'Z', z)
            if b'F' in values:
                feed=values[b'F']
                if feed<=0:
                    raise ValueError('invalid feed rate')
            unchanged_e=b'E' not in values or values[b'E']==(0 if relative else e)
            if stats is not None and layer and unchanged_e and (x,y)!=(a,b):
                if config is not None and feed is None:
                    raise ValueError('unknown XY travel feed')
                at_speed=nominal is not None and feed is not None and math.isclose(feed,nominal,abs_tol=.001)
                if at_speed:
                    pending_matches+=1
                elif feed is not None:
                    pending.add(feed)
                travel_moves.add(layer,x,y,a,b,':nominal' if at_speed else f':{feed}')
            if cmd == b"G92":
                if set(values) != {b'E'}:
                    raise ValueError('G92 coordinate reset, verify the physical origin in Orca')
                e = values.get(b'E', e)
            elif b'E' in values:
                end = e + values[b'E'] if relative else values[b'E']
                if not math.isfinite(end):
                    raise ValueError('invalid extruder position')
                depositing=(values[b'E'] > 0 if relative else end > e) and (x,y)!=(a,b)
                if depositing and not layer and (baseline or config is not None):
                    if not custom or layer_started or None in (x,y,a,b):
                        raise ValueError('ambiguous extrusion before first layer, review in Orca')
                    if audit is not None:
                        audit.startup(x,y,a,b)
                if depositing and complete is not None:
                    complete.add(0,x,y,a,b)
                if layer and depositing:
                    if custom and config is not None:
                        raise ValueError(f'layer {layer}: custom extrusion cannot count as a model path')
                    deposited=layer
                    if sparse and stats is not None:
                        stats['sparse_infill']=True
                    # Commit travel only when another deposition follows, excluding end parking.
                    if stats is not None and (pending or pending_matches):
                        travel_moves.flush()
                        committed=travel_moves.digest.copy()
                        matched+=pending_matches
                        pending_matches=0
                        other.update(pending)
                        pending.clear()
                    if None in (a, b, x, y):
                        raise ValueError("unknown extrusion start")
                    if config is not None:
                        if temperatures and active!=temperatures[int(layer>1)] and not wrong_heat:
                            wrong_heat=f'layer {layer}: nozzle temperature {active} differs from project'
                        if z is None:
                            raise ValueError(f'layer {layer}: unknown extrusion Z')
                        for i,(u,v) in enumerate(((x,a),(y,b),(z,c))):
                            if min(u,v) < low[i] or max(u,v) > high[i]:
                                raise ValueError(f"layer {layer}: extrusion {'XYZ'[i]} {u:g} → {v:g} mm outside [{low[i]:g}, {high[i]:g}] mm")
                            lower[i] = min(lower[i],u,v)
                            upper[i] = max(upper[i],u,v)
                        if audit is not None:
                            audit.add(layer,x,y,z,a,b,c)
                    if extrusion is not None:
                        extrusion.add(layer,x,y,a,b)
                    if layer in layers:
                        layers[layer].append((x,y,a,b))
                e = end
            x, y, z = a, b, c
        elif (config is not None or cmd.startswith(b'G')) and cmd not in (
                b'G21', b'G90', b'G4', b'M73', b'M104', b'M106', b'M107', b'M109', b'M140',
                b'M190', b'M204', b'M205', b'M400', b'SET_PRESSURE_ADVANCE', b'SET_VELOCITY_LIMIT'):
            raise ValueError(f"unsupported command {cmd!r}, inspect final G-code in Orca")
    if baseline and (not layer or declared_layers!={str(layer).encode()} or deposited!=layer):
        raise ValueError('missing or inconsistent G-code layers in baseline')
    if extrusion is not None:
        extrusion.flush()
    if any(not segs for segs in layers.values()):
        raise ValueError("requested layer has no XY extrusion")
    envelope = None
    if config is not None:
        if not math.isfinite(upper[2]):
            raise ValueError('no layer extrusion to check')
        if declared is not None and (not 0 < declared <= high[2] or abs(declared-upper[2]) > 0.005001):
            raise ValueError(f'max_z_height {declared:g} disagrees with extrusion Z {upper[2]:g} or bed limit {high[2]:g}')
        if deposited!=layer:
            raise ValueError(f'layer {layer}: no XY extrusion')
        if wrong_heat:
            raise ValueError(wrong_heat)
        if nominal is not None and other and (not matched or max(other)>nominal+.001):
            raise ValueError('XY travel speed inconsistent with project, inspect any special speed limits')
        envelope = dict(min_mm=lower, max_mm=upper, bed_min_mm=low, bed_max_mm=high,
                        xy_margin_mm=min(lower[0]-low[0], lower[1]-low[1], high[0]-upper[0], high[1]-upper[1]),
                        z_margin_mm=high[2]-upper[2])
    if stats is not None:
        complete.flush()
        stats['all_extrusions']=complete.digest.hexdigest()
        stats.update(travel_moves=committed.hexdigest(),nominal_moves=matched,other_feeds=sorted(other),layers=layer)
    return fingerprint.hexdigest(), layers, envelope


def tuning_only(prior,current):
    if prior['without_tuning']!=current['without_tuning']:
        return False
    changed={k for k in TUNING if prior['tuning'][k]!=current['tuning'][k]}
    if not changed or ('nozzle_temperature' in changed and current['layers']<2):
        return False
    # Replace only actual nominal travel feeds by a common marker in each trace.
    return (current['travel_moves']==prior['travel_moves'] and
            ('travel_speed' not in changed or current['nominal_moves']>0))


def heat_only(project,n,prior,current):
    """Legacy adapter. Validate actual setpoints even for pre-split snapshots."""
    temps=current.get('temperature')
    if not temps or temps==prior.get('temperature'):
        return False
    if 'without_tuning' in current:
        if not tuning_only(prior,current) or any(prior['tuning'][k]!=current['tuning'][k]
                                                for k in TUNING if k!='nozzle_temperature'):
            return False
    elif not current.get('without_heat') or prior.get('without_heat')!=current['without_heat']:
        return False
    try:
        with ZipFile(project) as z, z.open(f'Metadata/plate_{n}.gcode') as stream:
            config=json.loads(z.read('Metadata/project_settings.config'))
            if config.get('nozzle_temperature')!=temps or 'nozzle_temperature_initial_layer' not in config:
                return False
            draw(stream,[2],config=config)
        return True
    except (KeyError,ValueError):
        return False


def validate_positions(z, model, root, plate, n, segments):
    # Validate a single plate-local translation, with a distinct footprint per instance.
    info=json.loads(z.read(f'Metadata/plate_{n}.json'))
    boxes=info['bbox_objects']
    nozzle=info['nozzle_diameter']
    tol=float(nozzle[0] if isinstance(nozzle,list) else nozzle)
    if not math.isfinite(tol) or tol<=0:
        raise ValueError('invalid nozzle diameter')
    items=[]
    for inst in plate.findall('model_instance'):
        data=meta(inst)
        oid=int(data['object_id'])
        name=meta(model.find(f"object[@id='{oid}']"))['name']
        obj=root.findall(f"./{geometry.CORE}build/{geometry.CORE}item[@objectid='{oid}']")[int(data['instance_id'])]
        mat=list(map(float,obj.get('transform','1 0 0 0 1 0 0 0 1 0 0 0').split()))
        if len(mat)!=12 or not all(map(math.isfinite,mat)):
            raise ValueError('invalid target transform')
        offsets={}
        for j,box in enumerate(boxes):
            if box['name']==name:
                b=box['bbox']
                offsets[j]=tuple((b[k]+b[k+2])/2-mat[k+9] for k in (0,1))
        items.append(offsets)
    def matches(origin):
        used=set()
        for offsets in items:
            possible=[j for j,v in offsets.items() if math.dist(v,origin)<=tol]
            if len(possible)!=1 or possible[0] in used:
                return False
            used.add(possible[0])
        return len(used)==len(boxes)
    cfg=json.loads(z.read('Metadata/project_settings.config'))
    offset=geometry.origin(cfg,n,len(model.findall('plate')))
    if not boxes or not matches((-offset[0],-offset[1])):
        raise ValueError('target XY or instances do not match sliced footprints; check placement and re-slice')
    # Screen gross mismatches, allowing a centerline offset plus first-layer compensation.
    width=str(cfg.get('initial_layer_line_width',tol))
    line=tol*float(width[:-1])/100 if width.endswith('%') else float(width)
    shrink=abs(float(cfg.get('elefant_foot_compensation',0)))
    tol=max(tol,line/2+shrink)+tol/2
    if not math.isfinite(tol):
        raise ValueError('invalid first layer settings')
    limits=[r['bbox'] for r in boxes]
    for x,y,a,b in segments:
        if not any(x0-tol<=min(x,a) and max(x,a)<=x1+tol and
                   y0-tol<=min(y,b) and max(y,b)<=y1+tol for x0,y0,x1,y1 in limits):
            raise ValueError('first-layer extrusion exceeds sliced footprints, inspect skirt, support and brim in Orca')
    for record in boxes:
        x0,y0,x1,y1=record['bbox']
        points=[(x,y) for a,b,c,d in segments for x,y in ((a,b),(c,d))
                if x0-tol<=x<=x1+tol and y0-tol<=y<=y1+tol]
        if not points or any(min(abs(p[i]-v) for p in points)>tol
                             for i,v in [(0,x0),(1,y0),(0,x1),(1,y1)]):
            raise ValueError('first-layer extrusion misses object boundary; check each instance and re-slice')


def preview(project, plate, extra, out, sliced=None, *, verify=False):
    n, count = plate['plate'], plate['layers']
    chosen = sorted({1, (count + 1)//2, count, *extra})
    with ZipFile(project) as z:
        model, by_id = plates(z)
        root = geometry.root_model(z)
        member = f'Metadata/plate_{n}.gcode' if sliced else meta(by_id[n])['gcode_file']
        if not n.isdecimal() or member != f'Metadata/plate_{n}.gcode':
            raise ValueError("check plate/G-code mapping in Orca")
        with ZipFile(sliced or project) as source, source.open(member) as g:
            sha, layers, _ = draw(g, chosen)
        validate_positions(z,model,root,by_id[n],n,layers[1])
    for k, segments in layers.items():
        coords = [p for x,y,a,b in segments for p in ((x,-y),(a,-b))]
        xs, ys = zip(*coords)
        box = f"{min(xs)-1} {min(ys)-1} {max(xs)-min(xs)+2} {max(ys)-min(ys)+2}"
        lines = ''.join(f'M{x},{-y}L{a},{-b}' for x,y,a,b in segments)
        svg=out / f"plate{n}-L{k}.svg"
        content=(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}" width="960" height="720">'
            f'<title>Plate {n} | Layer {k}/{count} | G-code SHA256 {sha}</title>'
            f'<rect x="{min(xs)-1}" y="{min(ys)-1}" width="{max(xs)-min(xs)+2}" height="{max(ys)-min(ys)+2}" fill="white"/>'
            f'<path stroke="#095675" stroke-width="0.18" fill="none" d="{lines}"/></svg>').encode('ascii')
        if verify:
            if svg.read_bytes()!=content:
                raise ValueError('preview differs from G-code')
        else:
            svg.write_bytes(content)
    return dict(gcode=member, gcode_sha256=sha, segments={k:len(v) for k,v in layers.items()})
