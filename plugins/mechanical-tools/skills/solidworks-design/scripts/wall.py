"""Thinnest walls of one part, from STEP or binary STL. No SolidWorks.
uv run --with numpy --with manifold3d --with cadquery-ocp-novtk python wall.py PART.step MIN_MM [--spacing 1]
Casts rays from the whole surface straight into the material and measures the way to the next surface. Every mesh triangle gets at least one ray, larger ones about one per spacing x spacing mm. From inner edges and corners, such as the bottom of a groove or pocket, it computes the shortest way through the material. A thin spot narrower than the spacing can be missed: use a smaller --spacing there.
Prints one JSON line and exits 0 for pass, 1 for thin, 2 for a file or input error, 3 with a "fallback" when a library is missing.
 min, at, to: the thinnest wall in mm and the two points it was measured between, in STEP coordinates.
 thin: up to 10 separate places below MIN_MM - slack, a chamfered rim included. slack covers the meshing of curved faces.
 native_check: true when min lies below MIN_MM by less than slack. Measure that place in SolidWorks, which decides.
 edge: the smallest reading beside an edge where two faces meet at an angle. It tends to 0 at every such edge, so it is not judged. Look at it when the part has a sharp lip or blade."""
import argparse
import json
import math
import sys

FALLBACK = ('SolidWorks MCP list_ray_hits across each wall, snap root, hole edge and tapering place. On a small new part also check_design_rules with '
            'rule_set "machined" and min_wall_mm in limits, reading only that rule: it takes 2 to 3 minutes and measures one point per flat face. '
            'Say in the report that only these places were measured.')

try:
    import numpy as np
    import manifold3d
    manifold3d.Manifold.ray_cast
    if any(a.lower().endswith(('.step', '.stp')) for a in sys.argv[1:]):
        import OCP.STEPControl  # noqa: F401
except (ImportError, AttributeError) as e:
    print(json.dumps(dict(result='unavailable', reason=f'numpy, manifold3d 4 and, for STEP, cadquery-ocp-novtk are needed: {e}', fallback=FALLBACK)))
    raise SystemExit(3)

from sweep import fail, load

FACET = .002
ASKEW = np.array([.4231, .5497, .7203])          # along no usual face or edge: from inside, a ray crosses the surface an odd number of times


def patches(tri, normal):
    """Number the smooth patches, and list for each patch the ones it touches."""
    parent = list(range(len(tri)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    seen, corner = {}, {}
    for i, t in enumerate(tri):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            j = seen.setdefault((min(a, b), max(a, b)), i)
            if j != i and normal[i]@normal[j] > math.cos(math.radians(20)):
                parent[root(i)] = root(j)
    name = [root(i) for i in range(len(tri))]
    for i, t in enumerate(tri):
        for a in t:
            corner.setdefault(a, set()).add(name[i])
    touch = {}
    for group in corner.values():
        for g in group:
            touch.setdefault(g, set()).update(group)
    return name, touch


def closest(p, a, b, c):
    """The point of triangle abc nearest to p."""
    n = np.cross(b-a, c-a)
    if n@n > 0:
        q = p - (p-a)@n/(n@n)*n
        if all(np.cross(t-s, q-s)@n >= 0 for s, t in ((a, b), (b, c), (c, a))):
            return q
    ends = [s + min(1., max(0., (p-s)@(t-s)/max((t-s)@(t-s), 1e-300)))*(t-s) for s, t in ((a, b), (b, c), (c, a))]
    return min(ends, key=lambda q: np.linalg.norm(q-p))


def nearest(p0, p1, a, b, c):
    """The closest pair of points on segment p0 p1 and triangle abc that do not cross."""
    pairs = [(p, closest(p, a, b, c)) for p in (p0, p1)]
    d = p1-p0
    for s, t in ((a, b), (b, c), (c, a)):
        e = t-s
        n = (d@d)*(e@e) - (d@e)**2
        x = min(1., max(0., ((d@e)*(e@(p0-s)) - (e@e)*(d@(p0-s)))/n)) if n > 1e-12*(d@d)*(e@e) else 0.
        y = min(1., max(0., (p0+x*d-s)@e/max(e@e, 1e-300)))
        q = s+y*e
        pairs.append((p0 + min(1., max(0., (q-p0)@d/max(d@d, 1e-300)))*d, q))
    return min(pairs, key=lambda w: np.linalg.norm(w[1]-w[0]))


def within(body, p, q, reach):
    """Whether the whole way from p to q runs through material."""
    way = (q-p)/np.linalg.norm(q-p)
    first = body.ray_cast(p + 1e-5*way, q + 1e-5*way)
    return (not first or np.linalg.norm(np.array(first[0].position)-q) < 1e-3) and len(body.ray_cast((p+q)/2, (p+q)/2 + reach*ASKEW)) % 2 == 1


def inner_edges(tri, v, normal):
    """Edges where the material turns by more than 20 degrees around a groove, notch or inner corner: end points and the two triangles."""
    seen = {}
    for i, t in enumerate(tri):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            j = seen.setdefault((min(a, b), max(a, b)), i)
            if j != i and normal[i]@normal[j] < math.cos(math.radians(20)):
                other = next(k for k in tri[j] if k not in (a, b))
                if normal[i]@(v[other]-v[a]) > 1e-9:
                    yield v[a], v[b], i, j


def measure(body, least, spacing=1.):
    mesh = body.to_mesh64()
    mesh = manifold3d.Mesh64(np.asarray(mesh.vert_properties)[:, :3], mesh.tri_verts, face_id=np.arange(body.num_tri(), dtype=np.uint64))
    body = manifold3d.Manifold(mesh)                            # with this, a hit names its triangle
    tri, v = np.asarray(mesh.tri_verts), np.asarray(mesh.vert_properties)
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    cross = np.cross(b-a, c-a)
    area = np.linalg.norm(cross, axis=1)/2
    normal = cross/np.maximum(2*area, 1e-300)[:, None]
    name, touch = patches(tri.tolist(), normal)
    reach, walls, edge, rays = float(np.linalg.norm(np.ptp(v, axis=0)))*1.01, [], None, 0
    for i in np.flatnonzero(area > 1e-9):
        n = 1 + int(area[i]/spacing**2)
        r = (np.arange(n)[:, None]*[.7548776662466927, .5698402909980532] + 1/3) % 1       # evenly spread, starts at the middle
        flip = r.sum(1) > 1
        r[flip] = 1 - r[flip]
        rays += n
        for p in a[i] + r[:, :1]*(b[i]-a[i]) + r[:, 1:]*(c[i]-a[i]):
            hit = body.ray_cast(p - 1e-5*normal[i], p - reach*normal[i])
            if not hit:
                continue
            q, k = np.array(hit[0].position), int(hit[0].face_id)
            row = (float(np.linalg.norm(q-p)), p, q)
            if normal[i]@normal[k] > -math.cos(math.radians(30)) and name[k] in touch[name[i]]:
                edge = row if edge is None or row[0] < edge[0] else edge
            else:
                walls.append(row)
    # The nearest surface can lie beside every ray. So from inner edges look for it directly, among the triangles that can be nearer than what matters.
    middle = (a+b+c)/3
    radius = np.sqrt(np.max([((q-middle)**2).sum(1) for q in (a, b, c)], axis=0))
    names = np.array(name)
    for p0, p1, i, j in inner_edges(tri.tolist(), v, normal):
        far = ~np.isin(names, list(touch[name[i]] | touch[name[j]]))
        half, center = np.linalg.norm(p1-p0)/2, (p0+p1)/2
        best = max(least, min((w[0] for w in walls), default=reach))
        for k in np.flatnonzero(far & (np.sqrt(((middle-center)**2).sum(1)) - radius - half < best)):
            p, q = nearest(p0, p1, a[k], b[k], c[k])
            if not 2e-5 < np.linalg.norm(q-p) < best:
                continue
            for p in (p, p + min(.01/half, 1)*(center-p)):                                  # an end of the edge can lie in an outer face: also just beside it
                q = closest(p, a[k], b[k], c[k])
                if within(body, p, q, reach):
                    walls.append((float(np.linalg.norm(q-p)), p, q))
                    break
    if not walls:
        fail('no wall found: is this one closed solid?')
    walls.sort(key=lambda w: w[0])
    show = lambda w: dict(mm=round(w[0], 4), at=[round(float(q), 3) for q in w[1]], to=[round(float(q), 3) for q in w[2]])
    slack, thin = 2*FACET, []
    for w in walls:
        if w[0] >= least-slack or len(thin) == 10:
            break
        if all(min(np.linalg.norm(w[1]-t[1]), np.linalg.norm(w[1]-t[2])) > 5*spacing for t in thin):
            thin.append(w)
    first = show(walls[0])
    return dict(result='thin' if thin else 'pass', min=first['mm'], at=first['at'], to=first['to'], limit=least, slack=slack, native_check=bool(least-slack <= walls[0][0] < least),
                thin=[show(w) for w in thin], edge=show(edge) if edge else None, rays=rays, spacing=spacing)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('part')
    p.add_argument('least', type=float)
    p.add_argument('--spacing', type=float, default=1.)
    a = p.parse_args()
    if not (0 < a.least < math.inf and 0 < a.spacing < math.inf):
        fail('MIN_MM and --spacing must be above 0')
    out = measure(load(a.part, FACET)[0], a.least, a.spacing)
    print(json.dumps(out))
    return int(out['result'] != 'pass')


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as e:                        # a traceback would exit 1, which means too thin
        fail(f'{type(e).__name__}: {e}')
