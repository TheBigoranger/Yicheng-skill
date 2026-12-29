"""Read-only STL checks in confirmed mm. No repair, reorientation or slicing."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct


def triangles(raw):
    if len(raw) >= 84 and len(raw) == 84 + 50 * struct.unpack_from('<I', raw, 80)[0]:
        for row in struct.iter_unpack('<12x9f2x', memoryview(raw)[84:]):
            yield row[:3], row[3:6], row[6:]
        return
    lines = iter(line.split() for line in raw.splitlines() if line.strip())
    def read(*words):
        fields = next(lines, [])
        if fields[:len(words)] != list(words):
            raise ValueError('truncated or unsupported STL, check the triangle count and file format')
        return fields[len(words):]
    read(b'solid')
    for fields in lines:
        if fields[0] == b'endsolid' and not next(lines, None):
            return
        if fields[:2] != [b'facet', b'normal'] or len(fields) != 5:
            raise ValueError('expected an ASCII STL facet')
        read(b'outer', b'loop')
        yield tuple(tuple(map(float, read(b'vertex'))) for _ in range(3))
        read(b'endloop')
        read(b'endfacet')
    raise ValueError('missing endsolid')


def bounds(faces):
    box = [[math.inf, -math.inf] for _ in range(3)]
    for face in faces:
        for point in face:
            for limits, v in zip(box, point):
                if v < limits[0]:
                    limits[0] = v
                if v > limits[1]:
                    limits[1] = v
    return box


def measure(path):
    raw = path.read_bytes()
    links, faces = {}, set()
    for index, face in enumerate(triangles(raw), 1):
        if not all(len(p) == 3 and all(map(math.isfinite, p)) for p in face):
            raise ValueError(f'{path}: invalid vertex at triangle {index}')
        a, b, c = face
        for u, v, w in ((a,b,c), (b,c,a), (c,a,b)):
            ring = links.setdefault(u, {})
            if v in ring:
                raise ValueError(f'{path}: repeated directed edge at triangle {index}, check winding or non-manifold faces')
            ring[v] = w
        start = face.index(min(face))
        faces.add(face[start:] + face[:start])
    if not faces:
        raise ValueError(f'{path}: empty mesh')
    # At each vertex, incident triangles must form exactly one oriented cycle.
    for point, neighbours in links.items():
        ring = neighbours.copy()
        first = v = next(iter(ring))
        while v in ring:
            v = ring.pop(v)
        if v != first or ring:
            raise ValueError(f'{path}: open or non-manifold surface near {point}')
    pending = [next(iter(links))]
    while pending:
        pending.extend(links.pop(pending.pop(), ()))
    if links:
        raise ValueError(f'{path}: multiple shells, check cavities and instance count separately')
    box = bounds(faces)
    size = [hi-lo for lo,hi in box]
    poses = {sign+axis:dict(height_mm=size[i], contact_mm2=0., overhang_mm2=0.)
             for i,axis in enumerate('XYZ') for sign in '+-'}
    area = 0.
    volumes = []
    for a,b,c in sorted(faces):
        x,y,z = (v-u for u,v in zip(a,b))
        i,j,k = (v-u for u,v in zip(a,c))
        normal = (y*k-z*j, z*i-x*k, x*j-y*i)
        length = math.hypot(*normal)
        if not math.isfinite(length) or not length:
            raise ValueError(f'{path}: degenerate triangle near {a}')
        area += length/2
        volumes.append(sum((v-lo)*n for v,(lo,hi),n in zip(a,box,normal))/6)
        for d, n in enumerate(normal):
            if abs(n) <= length * math.sqrt(0.5):
                continue
            # The named axis points up. Exclude faces on the build plane.
            pose = poses[('+' if n < 0 else '-') + 'XYZ'[d]]
            plane = box[d][int(n > 0)]
            contact = a[d] == b[d] == c[d] == plane
            pose['contact_mm2' if contact else 'overhang_mm2'] += length/2
    volume = math.fsum(volumes)
    if not math.isfinite(volume) or not math.isfinite(area) or volume <= 0 or min(size) <= 0:
        raise ValueError(f'{path}: invalid size or signed volume, check outward winding')
    return dict(file=str(path.resolve()), sha256=hashlib.sha256(raw).hexdigest(),
                triangles=len(faces), bounds_mm=box, size_mm=size, volume_mm3=volume,
                area_mm2=area, up=poses), faces


def report(path, prior=None):
    current, faces = measure(path)
    if prior:
        old, before = measure(prior)
        changed = faces ^ before
        current['change'] = dict(previous=old['file'], previous_sha256=old['sha256'],
                                 delta_size_mm=[v-u for u,v in zip(old['size_mm'],current['size_mm'])],
                                 delta_volume_mm3=current['volume_mm3']-old['volume_mm3'],
                                 delta_area_mm2=current['area_mm2']-old['area_mm2'],
                                 changed_triangle_bounds_mm=bounds(changed) if changed else None)
    return current


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stl', type=Path)
    parser.add_argument('--previous', type=Path, help='previous single shell, same units and reference frame')
    args = parser.parse_args()
    try:
        print(json.dumps(report(args.stl, args.previous), allow_nan=False, indent=2))
    except (OSError, ValueError, OverflowError) as exc:
        parser.error(str(exc))
