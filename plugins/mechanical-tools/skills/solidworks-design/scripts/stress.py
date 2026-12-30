"""Linear static stress of one part from STEP, with NGSolve. Small strain, isotropic, bonded. No contact, no buckling.
uv run --with ngsolve python stress.py CASE.json
CASE.json (mm, N, MPa): {"step":"part.step","E":3500,"nu":0.36,"fixed":[[x,y,z],…],"loads":[{"at":[[x,y,z],…],"force":[Fx,Fy,Fz],"area":mm2},…],"size":[6,4],"points":[[x,y,z],…],"limit":MPa}
"fixed" and "at" are points on the faces meant. A force is spread evenly over its faces: split the face in CAD to load only a patch. Export STEP after the split. "area" is the loaded area meant, and a face more than 5% off stops the run.
"order" is 3 unless given: thin walls reach the same accuracy with fewer nodes than at order 2.
"points": where the stress is wanted, a little inside the part. The peak at a sharp inner corner grows with every finer mesh, so judge by the points and by "change".
"limit" is the allowable von Mises stress at the points. For a printed part give "layer":[nx,ny,nz], the normal of the layers in STEP coordinates, and "layer_limit", the allowable tension across them. "principal_limit" is optional, for a brittle material.
"principal" is the largest principal stress. "layer" is the normal stress across the layers. Tension is positive in both. "size" takes two or three mesh sizes, run coarse to fine, each with at least 10% more nodes than the one before. "change" compares the last two.
"peaks_over" lists where the largest stress of the whole part exceeds a limit although the points do not. Only at a sharp inner corner may it be ignored. Elsewhere add a point there and run again.
Prints JSON. Exits 0 for pass, 1 for over (a point exceeds a limit) or unsettled (a point still moves by more than 5% of a limit), named in "judged", 2 for a wrong case, 3 with a "fallback" when NGSolve is missing or cannot solve it."""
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
    from ngsolve import (CF, TET, VOL, BilinearForm, Det, GridFunction, Grad, Id, IfPos, InnerProduct, Integrate, IntegrationRule, LinearForm, Mesh, Norm,
                         Preconditioner, Projector, SetNumThreads, Sym, TaskManager, Trace, VectorH1, acos, cos, ds, dx, solvers, sqrt, x, y, z)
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
        free = r.CreateVector()
        free.data = Projector(V.FreeDofs(), True)*r
        if not Norm(free) <= 1e-6*Norm(b.vec):
            unavailable(f'not solved at size {h}: residual {Norm(free):.3g} after {cg.iterations} iterations')
        r.data -= free
        one = GridFunction(V)
        reaction = []
        for i in range(3):
            one.Set(CF(tuple(float(i == j) for j in range(3))))
            reaction.append(InnerProduct(r, one.vec))
        if not np.isfinite(reaction).all() or np.linalg.norm(np.array(reaction)+total) > 1e-3*max(1e-9, sum(np.linalg.norm(l['force']) for l in c['loads'])):
            unavailable(f'not in balance at size {h}: force {total.tolist()}, reaction {reaction}, {cg.iterations} iterations')
        s = stress(w)
        dev = s - Trace(s)/3*Id(3)
        j2 = InnerProduct(dev, dev)/2 + 1e-30
        lode = 1.5*math.sqrt(3)*Det(dev)/(j2*sqrt(j2))
        lode = IfPos(lode-1, 1, IfPos(-1-lode, -1, lode))
        want = dict(mises=sqrt(3*j2), principal=Trace(s)/3 + 2*sqrt(j2/3)*cos(acos(lode)/3))
        if 'layer' in c:
            n = np.array(c['layer'], float)/np.abs(c['layer']).max()                # first to a middling size: squares of tiny numbers lose digits
            n = CF(tuple(n/np.linalg.norm(n)))
            want['layer'] = InnerProduct(s*n, n)
        inside = m.MapToAllElements(IntegrationRule(TET, 2*p), VOL)
        found = {}
        for key, f in want.items():
            try:
                found[key+'_at_points'] = [round(float(f(m(*q))), 4) for q in c.get('points', [])]
            except Exception:
                fail('a point lies outside the part')
            peak = np.asarray(f(inside)).ravel()
            k = int(peak.argmax())
            found[key+'_peak'] = round(float(peak[k]), 3)
            found['peak_at' if key == 'mises' else key+'_peak_at'] = [round(q, 2) for q in np.asarray(CF((x, y, z))(inside))[k]]
        move = max(float(sqrt(InnerProduct(w, w))(m(*vert.point))) for vert in m.vertices)
        rows.append(dict(size=h, nodes=V.ndof//3, max_move=round(move, 5), **found,
                         work=InnerProduct(b.vec, w.vec)/2, reaction=[round(q, 5) for q in reaction], seconds=round(time.perf_counter()-t0, 2)))
    if any(new['nodes'] < 1.1*old['nodes'] for old, new in zip(rows, rows[1:])):
        fail(f"sizes {sorted(c['size'], reverse=True)} gave {[r['nodes'] for r in rows]} nodes, nearly the same mesh: use sizes further apart, the last one smaller")
    out = dict(result='ok', solver='NGSolve', runs=rows)
    if len(rows) > 1:
        old, new = rows[-2:]
        d = lambda i, j: abs(i-j)/max(abs(j), 1e-12)
        out['change'] = {k: [round(d(i, j), 4) for i, j in zip(old[k], v)] if k.endswith('_points') else round(d(old[k], v), 4)
                         for k, v in new.items() if k.endswith(('_points', '_peak', '_move'))}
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
    try:
        numbers = [case['E'], case['nu'], *case['size'], *(q for l in case['loads'] for q in (*l['force'], l.get('area', 1))),
                   *(case[k] for k in ('limit', 'principal_limit', 'layer_limit') if k in case),
                   *(q for l in [*case['fixed'], *case.get('points', []), *(a for l in case['loads'] for a in l['at']), case.get('layer', [0]*3)] for q in l)]
        vectors = [*case['fixed'], *case.get('points', []), *(l['force'] for l in case['loads']), case.get('layer', [0]*3)]
        sound = np.isfinite(np.array(numbers, float)).all() and all(len(q) == 3 for q in vectors) and min(case['size']) > 0
    except (TypeError, KeyError) as e:
        fail(f'incomplete case: {type(e).__name__} {e}')
    if not (sound and case.get('order', 3) in range(1, 7)):
        fail('give finite numbers, three coordinates each, sizes above 0 and an order from 1 to 6')
    if ('layer' in case) != ('layer_limit' in case) or ('layer' in case and not (any(case['layer']))):
        fail('give layer, a direction, together with layer_limit')
    limits = {k: case[n] for k, n in (('mises', 'limit'), ('principal', 'principal_limit'), ('layer', 'layer_limit')) if n in case}
    if not (limits.get('mises') and min(limits.values()) > 0 and case.get('points') and len(set(case['size'])) == len(case['size']) in (2, 3) and all('area' in l for l in case['loads'])):
        fail('give limits above 0, at least one point, two or three different sizes, and the area of each load')
    if not (case['loads'] and case['fixed'] and min(l['area'] for l in case['loads']) > 0 and all(any(l['force']) for l in case['loads']) and case['E'] > 0 and -1 < case['nu'] < .5):
        fail('give loads, fixed faces, areas and E above 0, and nu between -1 and 0.5')
    SetNumThreads(min(8, os.cpu_count() or 1))
    with TaskManager():
        out = run(case)
    old, new = out['runs'][-2:]
    out['judged'] = {k: judge(new[k+'_at_points'], v, [abs(i-j) for i, j in zip(old[k+'_at_points'], new[k+'_at_points'])]) for k, v in limits.items()}
    out['peaks_over'] = {k: new['peak_at' if k == 'mises' else k+'_peak_at'] for k, v in limits.items() if new[k+'_peak'] > v and out['judged'][k] != 'over'}
    out['result'] = next((r for r in ('over', 'unsettled') if r in out['judged'].values()), 'pass')
    print(json.dumps(out, ensure_ascii=False))
    return int(out['result'] != 'pass')


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as e:       # a traceback would exit 1, which means over the limit
        fail(f'{type(e).__name__}: {e}')
    except Exception as e:                                        # Netgen and NGSolve raise their own types
        unavailable(f'{type(e).__name__}: {e}')
