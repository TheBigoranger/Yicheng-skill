"""Check editable 3MF solids and gross agreement with the sliced plate."""
from functools import cache
import json
import math
import posixpath
from urllib.parse import unquote
from xml.etree import ElementTree as ET

from orca import meta


MAIN = '3D/3dmodel.model'
CORE = '{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}'
PRODUCTION_PATH = '{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}path'
RELS = '{http://schemas.openxmlformats.org/package/2006/relationships}'
MODEL_REL = 'http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel'
IDENTITY = '1 0 0 0 1 0 0 0 1 0 0 0'


def root_model(z):
    try:
        rels = ET.fromstring(z.read('_rels/.rels'))
        start, = [r for r in rels.findall(RELS + 'Relationship') if r.get('Type') == MODEL_REL]
        if (rels.tag != RELS + 'Relationships' or start.get('TargetMode', 'Internal') != 'Internal'
                or start.get('Target') not in (MAIN, '/' + MAIN)):
            raise ValueError('unexpected model relationship')
        return ET.fromstring(z.read(MAIN))
    except (KeyError, ET.ParseError, ValueError) as exc:
        raise ValueError(f'missing or invalid 3MF root model or relationship: {exc}') from exc


def cross(a, b):
    x, y, z = a
    i, j, k = b
    return y*k-z*j, z*i-x*k, x*j-y*i


def dot(a, b):
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]


def coordinate(value):
    if not value.isascii() or '_' in value:
        raise ValueError('invalid 3MF coordinate')
    return float(value)


def transform(ref, *, modifier=False):
    values = tuple(map(coordinate, ref.get('transform', IDENTITY).split()))
    if len(values) != 12 or not all(map(math.isfinite, values)):
        raise ValueError('invalid 3MF transform')
    rows = tuple(values[i:i+3] for i in range(0, 12, 3))
    det = dot(cross(rows[0], rows[1]), rows[2])
    if modifier:
        if not math.isfinite(det) or det <= 0:
            raise ValueError('invalid modifier transform, check in Orca')
        return rows
    # Six-place rotation coefficients can perturb a dot product by about 2e-6.
    if (any(abs(dot(rows[i], rows[j]) - (i == j)) > 3e-6 for i in range(3) for j in range(i+1))
            or det <= 0):
        raise ValueError('non-rigid or mirrored 3MF transform, check scale and orientation')
    return rows


def solid(mesh, ns):
    vertices, = mesh.findall(ns + 'vertices')
    triangles, = mesh.findall(ns + 'triangles')
    points = [tuple(coordinate(v.attrib[k]) for k in 'xyz') for v in vertices.findall(ns + 'vertex')]
    if not points or not all(all(map(math.isfinite, p)) for p in points):
        raise ValueError('empty or non-finite 3MF vertices')
    edges, volumes = set(), []
    origin = None
    for face in triangles.findall(ns + 'triangle'):
        indices = tuple(face.attrib[k] for k in ('v1','v2','v3'))
        if not all(i.isascii() and i.isdecimal() for i in indices):
            raise ValueError('invalid 3MF vertex index')
        ids = tuple(map(int, indices))
        if max(ids) >= len(points):
            raise ValueError('invalid 3MF vertex index')
        a, b, c = (points[i] for i in ids)
        normal = cross(tuple(x-y for x,y in zip(b,a)), tuple(x-y for x,y in zip(c,a)))
        if not any(normal) or not all(map(math.isfinite, normal)):
            raise ValueError('degenerate 3MF triangle')
        for i in range(3):
            edge = ids[i-1], ids[i]
            if edge in edges:
                raise ValueError('repeated or misoriented 3MF edge')
            edges.add(edge)
        if origin is None:
            origin = a
        volumes.append(dot(tuple(x-y for x,y in zip(a,origin)), normal))
    volume6 = math.fsum(volumes)
    if not math.isfinite(volume6) or volume6 <= 0 or any((v,u) not in edges for u,v in edges):
        raise ValueError('expected a closed 3MF mesh with positive signed volume')
    return [points[i] for i in {u for u,v in edges}]


def validate(z, root, *, bounds=None, model=None, target=None):
    """Resolve build instances. Return per-object snapshot inputs, including transitive dependencies."""
    models, files, active, meshes, children = {}, {}, set(), {}, {}
    ns = CORE
    selected = None
    settings = {}
    if model is not None:
        settings = {obj.attrib['id']: obj for obj in model.findall('object')}
        if len(settings) != len(model.findall('object')):
            raise ValueError('ambiguous Orca object settings')
        if target is not None:
            selected = {(str(int(row['object_id'])), int(row['instance_id']))
                        for plate in model.findall('plate') if meta(plate)['plater_id'] == target
                        for row in map(meta, plate.findall('model_instance'))}

    def objects(path):
        if path not in models:
            if path == MAIN:
                model = root
            else:
                files[path] = z.read(path)
                model = ET.fromstring(files[path])
            if model.tag != ns + 'model' or model.get('unit', 'millimeter') != 'millimeter':
                raise ValueError(f'{path}: expected a millimeter 3MF model')
            resources, = model.findall(ns + 'resources')
            models[path] = {}
            for obj in resources.findall(ns + 'object'):
                oid = obj.attrib['id']
                if not oid.isascii() or not oid.isdecimal() or oid.startswith('0') or oid in models[path]:
                    raise ValueError(f'{path}: missing or ambiguous 3MF object ID')
                models[path][oid] = obj
        return models[path]

    @cache
    def related_models(path):
        folder, name = posixpath.split(path)
        table = posixpath.join(folder, '_rels', name + '.rels')
        if table not in z.namelist():
            return None
        rels = ET.fromstring(z.read(table))
        if rels.tag != RELS + 'Relationships':
            raise ValueError(f'{table}: invalid component relationships')
        return {posixpath.normpath(posixpath.join(folder, unquote(r.attrib['Target']))).removeprefix('/')
                for r in rels.findall(RELS + 'Relationship')
                if r.get('Type') == MODEL_REL and r.get('TargetMode', 'Internal') == 'Internal'}

    @cache
    def resolve(key, check):
        path, oid = key
        if key in active:
            raise ValueError('cyclic 3MF component reference')
        active.add(key)
        obj = objects(path)[oid]
        if check and obj.get('type','model')!='model':
            raise ValueError(f'{path}: unsupported 3MF object type, inspect in Orca')
        deps = {}
        if path != MAIN:
            deps[path] = files[path]
        parts = settings[oid].findall('part') if check and path == MAIN and oid in settings else []
        roles = {part.attrib['id']: part.get('subtype', 'normal_part') for part in parts}
        if len(roles) != len(parts):
            raise ValueError('ambiguous part IDs, verify modifiers in Orca')
        for role in roles.values():
            if role not in ('normal_part', 'modifier_part', 'parameter_modifier', 'support_blocker', 'support_enforcer'):
                raise ValueError(f'unsupported or subtractive part {role!r}, verify final solids in Orca')
        body, = obj.findall(ns + 'mesh') + obj.findall(ns + 'components')
        if body.tag == ns + 'mesh':
            if roles and (len(roles) != 1 or 'normal_part' not in roles.values()):
                raise ValueError('ambiguous solid or modifier, verify in Orca')
            if check:
                meshes[key] = solid(body, ns)
        else:
            refs = body.findall(ns + 'component')
            if not refs:
                raise ValueError('empty 3MF component list')
            if roles and set(roles) != {ref.attrib['objectid'] for ref in refs}:
                raise ValueError('component and part IDs disagree, verify modifiers in Orca')
            visible = []
            for ref in refs:
                if any(k.rsplit('}',1)[-1]=='path' and k!=PRODUCTION_PATH for k in ref.attrib):
                    raise ValueError('invalid 3MF component path namespace')
                source = path
                if PRODUCTION_PATH in ref.attrib:
                    source = ref.attrib[PRODUCTION_PATH].removeprefix('/')
                    if '\\' in source or any(p in ('', '.', '..') for p in source.split('/')):
                        raise ValueError('invalid 3MF component path')
                    if source != path:
                        targets = related_models(path)
                        if targets is not None and source not in targets:
                            raise ValueError(f'{path}: no matching component relationship for {source}')
                child = source, ref.attrib['objectid']
                if check:
                    modifier = roles.get(child[1], 'normal_part') != 'normal_part'
                    rows = transform(ref, modifier=modifier)
                    if not modifier:
                        visible.append((child, rows))
                deps.update(resolve(child, check))
                if source == MAIN:
                    deps[child] = ET.tostring(objects(source)[child[1]])
            if check:
                if not visible:
                    raise ValueError('no printable solid after excluding modifiers, verify in Orca')
                children[key] = visible
        active.remove(key)
        return deps

    @cache
    def extent(key, axis):
        # Project the actual vertices, since rotating a bounding box overestimates part height.
        if key in meshes:
            values = [dot(p, axis) for p in meshes[key]]
            return min(values), max(values)
        spans = [placed(child, rows, axis) for child, rows in children[key]]
        return min(lo for lo,hi in spans), max(hi for lo,hi in spans)

    def placed(key, rows, axis):
        # 3MF uses row vectors: (p R + t) dot d = p dot (R d) + t dot d.
        lo, hi = extent(key, tuple(dot(row, axis) for row in rows[:3]))
        offset = dot(rows[3], axis)
        return lo + offset, hi + offset

    result, counts = {}, {}
    try:
        build, = root.findall(ns + 'build')
        for item in build.findall(ns + 'item'):
            if any(k.rsplit('}',1)[-1]=='path' for k in item.attrib):
                raise ValueError('external 3MF build item, verify in Orca')
            oid = item.attrib['objectid']
            key = MAIN, oid
            index = counts.get(oid, 0)
            counts[oid] = index + 1
            check = selected is None or (oid, index) in selected
            result[oid] = tuple(resolve(key, check).values())
            if not check:
                # Preserve other instances and dependencies without applying target print criteria.
                if bounds is not None:
                    bounds[oid, index] = None
                continue
            rows = transform(item)
            if bounds is not None:
                box = tuple(placed(key, rows, axis) for axis in ((1,0,0), (0,1,0), (0,0,1)))
                if not all(math.isfinite(lo) and math.isfinite(hi) and lo < hi for lo,hi in box):
                    raise ValueError('invalid transformed 3MF bounds')
                bounds[oid, index] = box
        if not result:
            raise ValueError('empty 3MF build')
    except (KeyError, ET.ParseError, OverflowError, RecursionError) as exc:
        raise ValueError(f'missing or invalid 3MF component: {exc}') from exc
    return result


def origin(config, n, count):
    """Global XY of the plate origin for the standard Orca row-major grid only."""
    if not 1 <= int(n) <= count:
        raise ValueError('non-standard plate numbering, verify plate origins in Orca')
    row, col = divmod(int(n)-1, math.ceil(math.sqrt(count)))
    x, y = zip(*(map(float, p.split('x')) for p in config['printable_area']))
    return col*1.2*(max(x)-min(x)), -row*1.2*(max(y)-min(y))


class Extrusions:
    """Accumulate one XYZ centerline envelope per unambiguous build instance."""
    def __init__(self, z, model, plate, number, bounds, config):
        if float(config.get('raft_layers', 0)) != 0:
            raise ValueError('raft changes the part height, verify in Orca')
        info = json.loads(z.read(f'Metadata/plate_{number}.json'))
        nozzle = info['nozzle_diameter']
        nominal = config['nozzle_diameter']
        self.tol = float(nominal[0] if isinstance(nominal, list) else nominal)
        actual = float(nozzle[0] if isinstance(nozzle, list) else nozzle)
        if not math.isclose(actual, self.tol, abs_tol=1e-6):
            raise ValueError('plate and project nozzle diameters differ, check in Orca')
        self.layer = float(config['layer_height'])
        self.first = float(config.get('initial_layer_print_height', self.layer))
        self.current_layer=0
        self.current_z=0.
        def limit(key):
            value=config.get(key,self.layer)
            if isinstance(value,list):
                value,=value
            return float(value)
        self.minimum=limit('min_layer_height')
        self.maximum=limit('max_layer_height')
        if not 0 < self.minimum <= self.maximum or not math.isfinite(self.maximum):
            raise ValueError('invalid layer height range')
        self.declared={}
        if not all(math.isfinite(v) and v > 0 for v in (self.tol, self.layer, self.first)):
            raise ValueError('invalid 3MF nozzle or layer height')
        self.auxiliary = (config.get('enable_support') in (True, '1', 'true') or
                          (config.get('brim_type', 'no_brim') != 'no_brim' and
                           float(config.get('brim_width', 0)) > 0))
        shift = (*origin(config, number, len(model.findall('plate'))), 0.)
        self.items = []
        for instance in plate.findall('model_instance'):
            data = meta(instance)
            oid = str(int(data['object_id']))
            name = meta(model.find(f"object[@id='{oid}']"))['name']
            source = bounds[oid, int(data['instance_id'])]
            box = [(lo-d, hi-d) for (lo,hi),d in zip(source, shift)]
            # Only the first-layer footprint can be narrower than the full projection.
            if not any(record['name'] == name and
                       all(box[i][0]-self.tol <= b[i] < b[i+2] <= box[i][1]+self.tol for i in (0,1))
                       for record in info['bbox_objects'] for b in [record['bbox']]):
                raise ValueError(f'{name}: footprint outside editable mesh, verify grid, placement and brim in Orca')
            self.items.append((name, box, [math.inf]*3, [-math.inf]*3))
        if not self.items:
            raise ValueError('no target 3MF instances')

    def startup(self,x,y,a,b):
        # A possible overlap with the model cannot be certified as a purge line.
        for name,((x0,x1),(y0,y1),_),_,_ in self.items:
            if (max(x,a)>=x0-self.tol and min(x,a)<=x1+self.tol and
                    max(y,b)>=y0-self.tol and min(y,b)<=y1+self.tol):
                raise ValueError(f'{name}: extrusion near model before first layer, review in Orca')

    def marker(self, layer, raw):
        key,_,value=raw.partition(b':')
        if layer<=self.current_layer or key in self.declared:
            raise ValueError('late or repeated layer height marker')
        self.declared[key]=float(value)

    def add(self, layer, x, y, z, a, b, c):
        if self.current_layer!=layer:
            delta=z-self.current_z
            lo,hi=(self.first,self.first) if layer==1 else (self.minimum,self.maximum)
            if delta<=0 or not lo-.005001<=delta<=hi+.005001:
                raise ValueError(f'layer {layer}: deposition step {delta:g} outside [{lo:g},{hi:g}], check max_z_height')
            for k,v in ((b';Z',z),(b';HEIGHT',delta)):
                if not math.isclose(self.declared.get(k,v),v,abs_tol=.005001):
                    raise ValueError(f'layer {layer}: {k!r} marker conflicts with actual deposition height')
            self.declared.clear()
            self.current_z=z
            self.current_layer=layer
        reference=self.first if layer==1 else self.current_z
        if max(abs(z-reference),abs(c-reference))>.005001:
            raise ValueError(f'layer {layer}: inconsistent deposition height, verify layer Z and max_z_height')
        # Assign the whole segment. A jump between two parts must not count for either.
        match = None
        t = self.tol
        for item in self.items:
            (x0,x1), (y0,y1), _ = item[1]
            if (x0-t <= x <= x1+t and y0-t <= y <= y1+t and
                    x0-t <= a <= x1+t and y0-t <= b <= y1+t):
                if match is not None:
                    raise ValueError('ambiguous overlapping instance bounds, verify toolpaths in Orca')
                match = item
        if match is None:
            reason = 'support, brim or skirt' if self.auxiliary else 'scale, placement or skirt'
            raise ValueError(f'extrusion outside editable mesh bounds, verify {reason} in Orca')
        _, _, low, high = match
        for i, (u,v) in enumerate(((x,a), (y,b), (z,c))):
            low[i] = min(low[i], u, v)
            high[i] = max(high[i], u, v)

    def finish(self, envelope):
        for name, box, low, high in self.items:
            for i, (lo,hi) in enumerate(box):
                if lo < envelope['bed_min_mm'][i]-0.0001 or hi > envelope['bed_max_mm'][i]+0.0001:
                    raise ValueError(f'{name}: editable mesh exceeds bed, check grid and placement in Orca')
            if any(max(abs(low[i]-box[i][0]), abs(high[i]-box[i][1])) > self.tol for i in (0,1)):
                raise ValueError(f'{name}: extrusion XY differs from editable mesh, verify scale and walls in Orca')
            if (abs(box[2][0]) > 0.0001 or abs(low[2]-self.first) > 0.005001 or
                    abs(box[2][1]-high[2]) > self.layer+0.005001):
                raise ValueError(f'{name}: extrusion Z differs from editable mesh, verify base, tip and layers in Orca')
