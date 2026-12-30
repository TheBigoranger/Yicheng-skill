"""Linear static stress of one part from STEP, with NGSolve. Small strain, isotropic, bonded. No contact, no buckling.
uv run --with ngsolve python stress.py CASE.json
CASE.json (mm, N, MPa): {"step":"part.step","E":3500,"nu":0.36,"fixed":[[x,y,z],…],"loads":[{"at":[[x,y,z],…],"force":[Fx,Fy,Fz],"area":mm2},…],"size":[6,4],"points":[[x,y,z],…],"limit":MPa}
"fixed" and "at" are points on the faces meant. A force is spread evenly over its faces: split the face in CAD to load only a patch. Export STEP after the split. "area" is the loaded area meant, and a face more than 5% off stops the run.
"order" is 3 unless given: thin walls reach the same accuracy with fewer nodes than at order 2.
"points": where the stress is wanted, a little inside the part. The peak at a sharp inner corner grows with every finer mesh, so judge by the points and by "change".
"limit" is the allowable von Mises stress at the points. "size" takes two or three mesh sizes, run coarse to fine. "change" compares the last two.
Prints JSON. Exits 0 for pass, 1 for over (a point exceeds the limit) or unsettled (a point still moves by more than 5% of the limit), 2 for a wrong case, 3 with a "fallback" when NGSolve is missing or cannot solve it."""
import json
import math
import os
import sys
import tempfile
import time


MAX_NODES = 300_000
FALLBACK = ('SolidWorks Simulation, two mesh sizes at most, read only the maximum and the points. '
            'If that is unavailable and every load covers a whole CAD face: MATLAB PDE, with STEP coordinates times 1000. Otherwise report the stress as unverified.')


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
    from netgen.occ import OCCGeometry, Pnt, Vertex
    from ngsolve import (CF, TET, VOL, BilinearForm, GridFunction, Grad, Id, InnerProduct, Integrate, IntegrationRule, LinearForm, Mesh,
                         Preconditioner, SetNumThreads, Sym, TaskManager, Trace, VectorH1, ds, dx, solvers, sqrt, x, y, z)
except ImportError as e:
    unavailable(f'NGSolve is not available: {e}')


def pick(shape, points, name, used):
    for p in points:
        d = [f.Distance(Vertex(Pnt(*p))) for f in shape.faces]
        near = [i for i, v in enumerate(d) if v < 1e-3]
        if len(near) != 1:
            fail(f'{p} must lie on exactly one face, away from its edges; it is on {len(near)}, nearest {min(d):.3g} mm')
        if used.setdefault(near[0], name) != name:
            fail(f'{p}: this face is already used for {used[near[0]]}')
        shape.faces[near[0]].name = name


def run(c):
    # Netgen takes lower-case extensions only, and SolidWorks writes .STEP
    with tempfile.TemporaryDirectory() as t:
        f = os.path.join(t, 'part.step')
        with open(c['step'], 'rb') as a, open(f, 'wb') as b:
            b.write(a.read())
        try:
            shape = OCCGeometry(f).shape
        except Exception as e:                                # Netgen's own type
            fail(f'{c["step"]}: cannot read: {e}')
    if len(shape.solids) != 1:
        fail(f'expected one solid, found {len(shape.solids)}')
    for f in shape.faces:
        f.name = 'free'
    used = {}
    pick(shape, c['fixed'], 'fixed', used)
    for i, l in enumerate(c['loads']):
        pick(shape, l['at'], f'load{i}', used)
    geo, E, nu, p = OCCGeometry(shape), c['E'], c['nu'], c.get('order', 3)
    mu, la, total, rows = E/2/(1+nu), E*nu/(1+nu)/(1-2*nu), np.sum([l['force'] for l in c['loads']], axis=0), []
    for h in sorted(c['size'], reverse=True):
        t0 = time.perf_counter()
        m = Mesh(geo.GenerateMesh(maxh=h))
        m.Curve(p)
        V = VectorH1(m, order=p, dirichlet='fixed')
        if V.ndof > 3*MAX_NODES:
            fail(f'{V.ndof//3} nodes at size {h}, more than {MAX_NODES}: use a larger size')
        u, v = V.TnT()
        stress = lambda w: 2*mu*Sym(Grad(w)) + la*Trace(Grad(w))*Id(3)
        a = BilinearForm(InnerProduct(stress(u), Sym(Grad(v)))*dx, symmetric=True)
        b = LinearForm(V)
        for i, l in enumerate(c['loads']):
            area = Integrate(CF(1)*ds(f'load{i}'), m)
            if abs(area/l.get('area', area)-1) > .05:
                fail(f'load {i} acts on {area:.4g} mm2, not {l["area"]}: check the split face')
            b += CF(tuple(q/area for q in l['force']))*v*ds(f'load{i}')
        pre = Preconditioner(a, 'bddc')
        a.Assemble()
        b.Assemble()
        w = GridFunction(V)
        cg = solvers.CGSolver(a.mat, pre.mat, tol=1e-9, maxiter=2000)
        w.vec.data = cg*b.vec
        # Reaction from the residual at the fixed face: it closes only when loads and restraint are where they should be
        r = b.vec.CreateVector()
        r.data = a.mat*w.vec - b.vec
        one = GridFunction(V)
        reaction = []
        for i in range(3):
            one.Set(CF(tuple(float(i == j) for j in range(3))))
            reaction.append(InnerProduct(r, one.vec))
        if not np.isfinite(reaction).all() or np.linalg.norm(np.array(reaction)+total) > 1e-3*max(1e-9, sum(np.linalg.norm(l['force']) for l in c['loads'])):
            unavailable(f'not in balance at size {h}: force {total.tolist()}, reaction {reaction}, {cg.iterations} iterations')
        s = stress(w)
        dev = s - Trace(s)/3*Id(3)
        mises = sqrt(1.5*InnerProduct(dev, dev))
        try:
            at = [float(mises(m(*q))) for q in c.get('points', [])]
        except Exception:
            fail('a point lies outside the part')
        inside = m.MapToAllElements(IntegrationRule(TET, 2*p), VOL)
        peak = np.asarray(mises(inside)).ravel()
        k = int(peak.argmax())
        where = np.asarray(CF((x, y, z))(inside))[k]
        move = max(float(sqrt(InnerProduct(w, w))(m(*vert.point))) for vert in m.vertices)
        rows.append(dict(size=h, nodes=V.ndof//3, max_move=round(move, 5), mises_at_points=[round(q, 4) for q in at], mises_peak=round(float(peak[k]), 3),
                         peak_at=[round(q, 2) for q in where], work=InnerProduct(b.vec, w.vec)/2, reaction=[round(q, 5) for q in reaction], seconds=round(time.perf_counter()-t0, 2)))
    out = dict(result='ok', solver='NGSolve', runs=rows)
    if len(rows) > 1:
        old, new = rows[-2:]
        d = lambda i, j: abs(i-j)/max(abs(j), 1e-12)
        out['change'] = dict(max_move=round(d(old['max_move'], new['max_move']), 4), mises_at_points=[round(d(i, j), 4) for i, j in zip(old['mises_at_points'], new['mises_at_points'])], mises_peak=round(d(old['mises_peak'], new['mises_peak']), 4))
    return out


def judge(points, limit, change):
    """points: stress on the last mesh. change: how far each moved from the mesh before."""
    if max(points) > limit:
        return 'over'
    return 'unsettled' if max(change) > .05*limit else 'pass'


def main():
    if len(sys.argv) != 2:
        fail('usage: stress.py CASE.json')
    with open(sys.argv[1], encoding='utf-8') as f:
        case = json.load(f)
    if not (case.get('limit', 0) > 0 and case.get('points') and len(set(case['size'])) in (2, 3) and all('area' in l for l in case['loads'])):
        fail('give a limit above 0, at least one point, two or three sizes, and the area of each load')
    SetNumThreads(min(8, os.cpu_count() or 1))
    with TaskManager():
        out = run(case)
    old, new = (r['mises_at_points'] for r in out['runs'][-2:])
    out['result'] = judge(new, case['limit'], [abs(i-j) for i, j in zip(old, new)])
    print(json.dumps(out, ensure_ascii=False))
    return int(out['result'] != 'pass')


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as e:       # a traceback would exit 1, which means over the limit
        fail(f'{type(e).__name__}: {e}')
    except Exception as e:                                        # Netgen and NGSolve raise their own types
        unavailable(f'{type(e).__name__}: {e}')
