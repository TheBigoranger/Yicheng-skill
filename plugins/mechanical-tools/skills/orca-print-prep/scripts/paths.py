"""Read Orca plate state and render selected layers of linear FDM G-code."""
import hashlib
import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from orca import meta


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def plates(z):
    if len(z.namelist()) != len(set(z.namelist())):
        raise ValueError("ambiguous ZIP entries")
    model = ET.fromstring(z.read("Metadata/model_settings.config"))
    rows = model.findall("plate")
    by_id = {meta(p)["plater_id"]: p for p in rows}
    if not by_id or len(by_id) != len(rows):
        raise ValueError("missing or duplicate plate ID")
    return model, by_id


def xml_bytes(node):
    return ET.canonicalize(ET.tostring(node,encoding='unicode'), strip_text=True).encode('utf8')


def snapshot(path, target, sliced=None, *, screen=False):
    """Compare plate configuration, object geometry, placement and shared process settings."""
    with ZipFile(path) as z:
        model, by_id = plates(z)
        if target not in by_id:
            raise ValueError("target plate not found")
        root = ET.fromstring(z.read("3D/3dmodel.model"))
        state = {}
        conf = json.loads(z.read("Metadata/project_settings.config"))
        slices = {}
        if "Metadata/slice_info.config" in z.namelist():
            for item in ET.fromstring(z.read("Metadata/slice_info.config")).findall("plate"):
                key = meta(item)["index"]
                if key in slices or key not in by_id:
                    raise ValueError("ambiguous slice IDs")
                slices[key] = xml_bytes(item)
        current = {}
        for number, plate in by_id.items():
            h = hashlib.sha256()
            member = meta(plate).get('gcode_file')
            if sliced and number == target:
                member = f'Metadata/plate_{number}.gcode'
            if member:
                if member != f'Metadata/plate_{number}.gcode':
                    raise ValueError("non-target G-code mapping changed")
                if number != target:
                    h.update(z.read(member))
                else:
                    motion = hashlib.sha256()
                    with ZipFile(sliced or path) as source, source.open(member) as gcode:
                        sha, _, envelope = draw(gcode, [], motion, conf if screen else None)
                    if screen:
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
                items = root.findall(f"./{{*}}build/{{*}}item[@objectid='{oid}']")
                if number == target and not items:
                    raise ValueError("target object missing in 3D model")
                if not 0 <= index < len(items):
                    raise ValueError("unresolved plate instance")
                obj = root.find(f"./{{*}}resources/{{*}}object[@id='{oid}']")
                settings = model.find(f"object[@id='{oid}']")
                if obj is None or settings is None:
                    raise ValueError("missing object definition")
                for node in (items[index], settings, obj):
                    h.update(xml_bytes(node))
                for comp in obj.findall(".//{*}component"):
                    ref = next((v for k, v in comp.items() if k.split('}')[-1] == "path"), None)
                    if not ref:
                        raise ValueError("unresolved embedded component, compare in Orca")
                    h.update(z.read(ref.lstrip('/')))
            if number == target:
                thermal = conf.get('nozzle_temperature')
                if thermal:
                    nonthermal = h.copy()
                    nonthermal.update(json.dumps({k:v for k,v in conf.items() if k!='nozzle_temperature'},sort_keys=True).encode())
                    current.update(without_heat=nonthermal.hexdigest(),temperature=thermal)
                h.update(json.dumps(conf, sort_keys=True).encode())
                current['layout'] = h.hexdigest()
            else:
                state[number] = h.hexdigest()
        if state:
            state['shared'] = hashlib.sha256(json.dumps(conf,sort_keys=True).encode()).hexdigest()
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


def draw(stream, chosen, movements=None, config=None):
    """Read absolute linear moves in mm. Screen both endpoints of each depositing segment."""
    layers = {n: [] for n in chosen}
    x = y = z = None
    if config is not None:
        low, high = bed_limits(config)
        lower, upper = [math.inf]*3, [-math.inf]*3
    declared = None
    e, layer, relative = 0., 0, False
    fingerprint = hashlib.sha256()
    for raw in stream:
        fingerprint.update(raw)
        if raw.strip() == b";LAYER_CHANGE":
            layer += 1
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
        cmd, *args = fields
        if cmd in (b"M82", b"M83"):
            relative = cmd == b"M83"
        elif cmd in (b"G0", b"G1", b"G92"):
            values = {t[:1]: float(t[1:]) for t in args}
            if (len(values) != len(args) or not values.keys() <= {b'X',b'Y',b'Z',b'E',b'F'}
                    or not all(map(math.isfinite, values.values())) or any(b'E' in t[1:] for t in args)):
                raise ValueError("invalid coordinates")
            a, b, c = values.get(b'X', x), values.get(b'Y', y), values.get(b'Z', z)
            if cmd == b"G92":
                if set(values) != {b'E'}:
                    raise ValueError('G92 coordinate reset, verify the physical origin in Orca')
                e = values.get(b'E', e)
            elif b'E' in values:
                end = e + values[b'E'] if relative else values[b'E']
                if not math.isfinite(end):
                    raise ValueError('invalid extruder position')
                if layer and (values[b'E'] > 0 if relative else end > e) and (x, y) != (a, b):
                    if None in (a, b, x, y):
                        raise ValueError("unknown extrusion start")
                    if config is not None:
                        if z is None:
                            raise ValueError(f'layer {layer}: unknown extrusion Z')
                        for i,(u,v) in enumerate(((x,a),(y,b),(z,c))):
                            if min(u,v) < low[i] or max(u,v) > high[i]:
                                raise ValueError(f"layer {layer}: extrusion {'XYZ'[i]} {u:g} → {v:g} mm outside [{low[i]:g}, {high[i]:g}] mm")
                            lower[i] = min(lower[i],u,v)
                            upper[i] = max(upper[i],u,v)
                    if movements is not None:
                        movements.update(f'{layer}:{x},{y}>{a},{b}\n'.encode('ascii'))
                    if layer in layers:
                        layers[layer].append((x,y,a,b))
                e = end
            x, y, z = a, b, c
        elif (config is not None or cmd.startswith(b'G')) and cmd not in (
                b'G21', b'G90', b'G4', b'M73', b'M104', b'M106', b'M107', b'M109', b'M140',
                b'M190', b'M204', b'M205', b'M400', b'SET_PRESSURE_ADVANCE', b'SET_VELOCITY_LIMIT'):
            raise ValueError(f"unsupported command {cmd!r}, inspect final G-code in Orca")
    if any(not segs for segs in layers.values()):
        raise ValueError("requested layer has no XY extrusion")
    envelope = None
    if config is not None:
        if not math.isfinite(upper[2]):
            raise ValueError('no layer extrusion to check')
        if declared is not None and (not 0 < declared <= high[2] or abs(declared-upper[2]) > 0.005001):
            raise ValueError(f'max_z_height {declared:g} disagrees with extrusion Z {upper[2]:g} or bed limit {high[2]:g}')
        envelope = dict(min_mm=lower, max_mm=upper, bed_min_mm=low, bed_max_mm=high,
                        xy_margin_mm=min(lower[0]-low[0], lower[1]-low[1], high[0]-upper[0], high[1]-upper[1]),
                        z_margin_mm=high[2]-upper[2])
    return fingerprint.hexdigest(), layers, envelope


def heat_only(project,n,prior,current):
    # Only the verified single-material, post-first-layer nozzle setpoint may differ.
    temps=current.get('temperature')
    if not (isinstance(temps,list) and len(temps)==1 and temps!=prior.get('temperature')
            and prior.get('without_heat')==current.get('without_heat')):
        return False
    target=float(temps[0])
    if not math.isfinite(target) or target<=0:
        return False
    with ZipFile(project) as z, z.open(f'Metadata/plate_{n}.gcode') as stream:
        layer=0
        active=None
        observed=False
        for raw in stream:
            if raw.startswith(b';LAYER_CHANGE'):
                layer+=1
            args=raw.partition(b';')[0].split()
            if not args:
                continue
            if args[0] in (b'M104',b'M109'):
                active=next((float(v[1:]) for v in args[1:] if v.startswith(b'S')),None)
            if layer>1 and args[0] in (b'G0',b'G1') and any(t.startswith(b'E') for t in args) and any(t[:1] in (b'X',b'Y') for t in args):
                if active!=target:
                    return False
                observed=True
        return observed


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
        obj=root.findall(f"./{{*}}build/{{*}}item[@objectid='{oid}']")[int(data['instance_id'])]
        mat=list(map(float,obj.attrib['transform'].split()))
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
    origins=[(0.,0.)] if n=='1' else min(items,key=len).values()
    if not boxes or not any(map(matches,origins)):
        raise ValueError('target XY or instances do not match sliced footprints; check placement and re-slice')
    # Screen gross mismatches, allowing a centerline offset plus first-layer compensation.
    cfg=json.loads(z.read('Metadata/project_settings.config'))
    width=str(cfg.get('initial_layer_line_width',tol))
    line=tol*float(width[:-1])/100 if width.endswith('%') else float(width)
    shrink=abs(float(cfg.get('elefant_foot_compensation',0)))
    tol=max(tol,line/2+shrink)+tol/2
    if not math.isfinite(tol):
        raise ValueError('invalid first layer settings')
    for record in boxes:
        x0,y0,x1,y1=record['bbox']
        points=[(x,y) for a,b,c,d in segments for x,y in ((a,b),(c,d))
                if x0-tol<=x<=x1+tol and y0-tol<=y<=y1+tol]
        if not points or any(min(abs(p[i]-v) for p in points)>tol
                             for i,v in [(0,x0),(1,y0),(0,x1),(1,y1)]):
            raise ValueError('first-layer extrusion misses object boundary; check each instance and re-slice')


def preview(project, plate, extra, out, sliced=None):
    n, count = plate['plate'], plate['layers']
    chosen = sorted({1, (count + 1)//2, count, *extra})
    with ZipFile(project) as z:
        model, by_id = plates(z)
        root = ET.fromstring(z.read("3D/3dmodel.model"))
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
        (out / f"plate{n}-L{k}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}" width="960" height="720">'
            f'<title>Plate {n} | Layer {k}/{count} | G-code SHA256 {sha}</title>'
            f'<rect x="{min(xs)-1}" y="{min(ys)-1}" width="{max(xs)-min(xs)+2}" height="{max(ys)-min(ys)+2}" fill="white"/>'
            f'<path stroke="#095675" stroke-width="0.18" fill="none" d="{lines}"/></svg>', encoding="ascii")
    return dict(gcode=member, gcode_sha256=sha, segments={k:len(v) for k,v in layers.items()})
