"""Continuous interference check of one rigid part moving past a fixed one.
uv run --with numpy --with manifold3d --with cadquery-ocp-novtk python sweep.py FIXED.step MOVING.step PATH.csv --control CLASH.csv [--tol 0.05] [--facet 0.02]
PATH.csv: one key pose per row, name,r00..r22,tx,ty,tz as SolidWorks gives them (row vectors, p' = p R + t), mm. Between two rows the part turns about a fixed axis while its middle moves on a line. CLASH.csv: the same columns, one or more poses that must each clash. It proves that the coordinates are right.
STEP is meshed here, within facet for both parts together. STL also works, without cadquery-ocp-novtk: binary, saved with "Do not translate STL output data to positive space" on, and --facet must then state how far both meshes lie from the CAD surfaces. SolidWorks "Fine" was 0.047 mm off on a 100 mm long shallow curve.
Each stretch is tested in its middle. If the gap there is larger than the way any point of the part has to either end, the whole stretch is clear. Otherwise it is halved.
Prints one JSON line and exits 0 for clear or contact, 1 for clash, 2 for a file or input error, 3 with a "fallback" when a library is missing.
 clear: no contact anywhere on the path, within facet.
 contact: closer than the method can tell apart somewhere, but no sampled overlap deeper than tol. Between samples a point moves at most tol / 2.
 clash: overlap deeper than tol, as mean thickness. A pointed overlap goes about three times deeper. "first" is the boundary found by bisection, 0 to 1 between the two poses. Check it once in SolidWorks."""
import argparse
import csv
import json
import math
import sys


FALLBACK = ('SolidWorks: IBody2.Copy both bodies, ApplyTransform on the moving copy, Operations2(15901, ...), add up the volumes. Bisect between a clear and a clashing pose. '
            'If that fails: interference detection on the assembly, without ForceRebuild3. Both test single poses only, so say in the report that the motion between them is unchecked.')


def fail(text):
    """Wrong input: correct it and run again."""
    print(json.dumps(dict(result='error', reason=text), ensure_ascii=False))
    raise SystemExit(2)


def unavailable(text):
    """This tool cannot do it here: use the fallback."""
    print(json.dumps(dict(result='unavailable', reason=text, fallback=FALLBACK), ensure_ascii=False))
    raise SystemExit(3)


try:
    import numpy as np
    from manifold3d import Manifold, Mesh
except ImportError as e:
    unavailable(f'numpy and manifold3d are needed: {e}')


def load(path, deviation=.005):
    if path.lower().endswith(('.step', '.stp')):
        return load_step(path, deviation)
    with open(path, 'rb') as f:
        data = f.read()
    n = int.from_bytes(data[80:84], 'little')
    if len(data) != 84 + 50*n or not n:
        fail(f'{path}: not a binary STL')
    v = np.frombuffer(data, np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]), n, 84)['v'].reshape(-1, 3)
    points, index = np.unique(np.round(v, 5), axis=0, return_inverse=True)
    return solid(points, index.reshape(-1, 3), path)


def load_step(path, deviation):
    try:
        from OCP.BRep import BRep_Tool
        from OCP.BRepMesh import BRepMesh_IncrementalMesh
        from OCP.IFSelect import IFSelect_RetDone
        from OCP.STEPControl import STEPControl_Reader
        from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopLoc import TopLoc_Location
        from OCP.TopoDS import TopoDS
    except ImportError as e:
        unavailable(f'cadquery-ocp-novtk is needed for STEP, or use STL: {e}')
    to_face = getattr(TopoDS, 'Face_s', None) or TopoDS.Face     # renamed between OCP versions
    reader = STEPControl_Reader()
    if reader.ReadFile(path) != IFSelect_RetDone or not reader.TransferRoots():
        fail(f'{path}: cannot read')
    shape = reader.OneShape()                                 # OCP converts to mm
    BRepMesh_IncrementalMesh(shape, deviation, False, .1, True)
    points, tri, faces = [], [], TopExp_Explorer(shape, TopAbs_FACE)
    while faces.More():
        face, place, n = to_face(faces.Current()), TopLoc_Location(), len(points)
        t = BRep_Tool.Triangulation_s(face, place)
        if t is None:
            fail(f'{path}: a face could not be meshed')
        for i in range(1, t.NbNodes()+1):
            q = t.Node(i).Transformed(place.Transformation())
            points.append((q.X(), q.Y(), q.Z()))
        for i in range(1, t.NbTriangles()+1):
            a, b, c = t.Triangle(i).Get()
            tri.append((n+a-1, n+c-1, n+b-1) if face.Orientation() == TopAbs_REVERSED else (n+a-1, n+b-1, n+c-1))
        faces.Next()
    points, index = np.unique(np.round(points, 5), axis=0, return_inverse=True)
    return solid(points, index.reshape(-1)[np.array(tri)], path)


def solid(points, tri, name='mesh'):
    tri = np.asarray(tri, np.uint32)
    tri = tri[(tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])]
    m = Manifold(Mesh(np.asarray(points, np.float32), tri))
    if m.is_empty() or m.volume() <= 0:
        fail(f'{name}: not a closed solid mesh ({m.status()})')
    return m, np.asarray(points, float)


def turn_vector(r):
    c = (np.trace(r) - 1)/2
    a = math.acos(max(-1, min(1, c)))
    if a > math.radians(170):
        fail('almost half a turn between two poses: add a pose between them')
    v = np.array([r[2, 1]-r[1, 2], r[0, 2]-r[2, 0], r[1, 0]-r[0, 1]])/2
    s = np.linalg.norm(v)
    return v if s < 1e-12 else v/s*math.atan2(s, c)


def rotation(w):
    a = np.linalg.norm(w)
    if a < 1e-15:
        return np.eye(3)
    x, y, z = w/a
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + math.sin(a)*k + (1-math.cos(a))*k@k


class Sweep:
    def __init__(self, fixed, moving, tol=.05, facet=.02):
        self.fixed, (m, v) = fixed[0], moving
        self.tol, self.facet, self.queries = tol, facet, 0
        self.middle = (v.min(0)+v.max(0))/2                  # turning about the middle keeps the motion bound small
        self.moving = m.translate(-self.middle)
        self.radius = np.linalg.norm(v-self.middle, axis=1).max()

    def pose(self, r, t):
        """Rotation (column vectors) and position of the middle."""
        return r, r@self.middle + t

    def gap(self, pose, reach):
        """Distance, cut off at reach. Overlap: minus the mean thickness 2 V / A of its thickest piece."""
        self.queries += 1
        b = self.moving.transform(np.column_stack(pose))
        x = self.fixed ^ b
        if not x.is_empty() and x.volume() > 1e-9:
            return -max(2*c.volume()/c.surface_area() for c in x.decompose())
        return self.fixed.min_gap(b, reach)

    def path(self, p, q):
        w, d = turn_vector(q[0]@p[0].T), q[1]-p[1]
        return lambda u: (rotation(w*u)@p[0], p[1]+d*u), np.linalg.norm(d)+np.linalg.norm(w)*self.radius

    def stretch(self, p, q):
        """(result, u of the first contact, depth) between two poses."""
        at, way = self.path(p, q)
        touch, clear, todo = None, 0., [(0., 1.)]
        while todo:
            a, b = todo.pop()
            m, half = (a+b)/2, way*(b-a)/2
            g = self.gap(at(m), half+self.facet+1e-6)
            if g < -self.tol:
                if m > clear:
                    lo, hi = clear, m
                    while (hi-lo)*way > self.tol/10:
                        u = (lo+hi)/2
                        lo, hi = (lo, u) if self.gap(at(u), 1e-6) < -self.tol else (u, hi)
                    return 'clash', hi, -g
                return 'clash', m, -g
            if g > half+self.facet:
                clear = b
            elif half <= self.tol/2:
                touch, clear = a if touch is None else touch, m
            else:
                todo += [(m, b), (a, m)]
        return ('clear', None, 0.) if touch is None else ('contact', touch, 0.)

    def check(self, poses):
        near = []
        a, p = poses[0]
        g = self.gap(p, 1e-6)
        if g < -self.tol:
            return dict(result='clash', between=[a, a], first=0., depth=round(-g, 4))
        for (a, p), (b, q) in zip(poses, poses[1:]):
            result, u, depth = self.stretch(p, q)
            if result != 'clash':
                g = self.gap(q, 1e-6)
                if g < -self.tol:                             # only within the last tol / 2 of the way
                    result, u, depth = 'clash', 1., -g
            if result == 'clash':
                return dict(result=result, between=[a, b], first=round(u, 5), depth=round(depth, 4))
            if result == 'contact':
                near.append([a, b, round(u, 5)])
        return dict(result='contact' if near else 'clear', near=near)


def read(path, least=2):
    rows = []
    with open(path, encoding='utf-8-sig', newline='') as f:
        for n, r in enumerate(csv.reader(f), 1):
            try:
                v = np.array([float(x) for x in r[1:]])
                m = v[:9].reshape(3, 3).T
                assert len(v) == 12 and np.isfinite(v).all() and abs(m@m.T-np.eye(3)).max() < 1e-5 and np.linalg.det(m) > 0
            except (ValueError, AssertionError):
                fail(f'{path} row {n}: expected name, 9 rotation and 3 translation numbers')
            rows.append((r[0], m, v[9:]))
    if len(rows) < least:
        fail(f'{path}: at least {least} pose(s)')
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('fixed')
    p.add_argument('moving')
    p.add_argument('path')
    p.add_argument('--control', required=True)
    p.add_argument('--tol', type=float, default=.05)
    p.add_argument('--facet', type=float, default=.02)
    a = p.parse_args()
    if not (a.tol > 0 and a.facet > 0):
        fail('tol and facet must be above 0')
    s = Sweep(load(a.fixed, a.facet/4), load(a.moving, a.facet/4), a.tol, a.facet)
    for n, m, t in read(a.control, 1):
        if s.gap(s.pose(m, t), 1e-6) >= -a.tol:
            fail(f'{a.control}: pose {n} does not clash, so the coordinates or files are wrong')
    r = s.check([(n, s.pose(m, t)) for n, m, t in read(a.path)])
    print(json.dumps(dict(r, queries=s.queries, tol=a.tol, facet=a.facet), ensure_ascii=False))
    return int(r['result'] == 'clash')


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as e:                                    # a traceback would exit 1, which means clash
        fail(f'{type(e).__name__}: {e}')
