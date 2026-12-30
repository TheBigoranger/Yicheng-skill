"""Boxes with known gaps. uv run --with numpy --with manifold3d python -m unittest test_sweep"""
import math
import unittest

try:
    import numpy as np
    from manifold3d import Manifold
except ImportError as e:
    raise unittest.SkipTest(str(e))

import sweep


def box(size, at=(0, 0, 0)):
    m = Manifold.cube(size, True).translate(at)
    return m, m.to_mesh().vert_properties[:, :3].astype(float)


def join(*parts):
    m = parts[0][0]
    for q in parts[1:]:
        m += q[0]
    return m, m.to_mesh().vert_properties[:, :3].astype(float)


def turn(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


class SweepTest(unittest.TestCase):
    def run_path(self, fixed, moving, *poses, **k):
        s = sweep.Sweep(fixed, moving, **k)
        return s.check([(str(i), s.pose(r, np.array(t, float))) for i, (r, t) in enumerate(poses)])

    def test_thin_wall_between_clear_ends(self):
        # Both ends and the middle are clear: bisection on the ends alone, or a coarse step, misses this.
        r = self.run_path(box((.4, 10, 10), (7, 0, 0)), box((1, 1, 1)), (np.eye(3), (0, 0, 0)), (np.eye(3), (40, 0, 0)))
        self.assertEqual(r['result'], 'clash')
        self.assertAlmostEqual(r['first']*40, 6.3, delta=.15)

    def test_boundary_before_a_key_pose_that_clashes(self):
        r = self.run_path(box((1, 1, 1)), box((1, 1, 1)), (np.eye(3), (-9, 0, 0)), (np.eye(3), (-5, 0, 0)), (np.eye(3), (0, 0, 0)), (np.eye(3), (5, 0, 0)))
        self.assertEqual((r['result'], r['between']), ('clash', ['1', '2']))
        self.assertAlmostEqual(-5+5*r['first'], -.95, delta=.1)

    def test_clear_needs_few_queries(self):
        s = sweep.Sweep(box((10, 1, 10), (0, 6, 0)), box((1, 1, 1)))
        r = s.check([(n, s.pose(np.eye(3), np.array(t, float))) for n, t in (('a', (-20, 0, 0)), ('b', (20, 0, 0)))])
        self.assertEqual(r['result'], 'clear')
        self.assertLess(s.queries, 40)

    def test_sliding_contact_is_not_a_clash(self):
        r = self.run_path(box((40, 1, 10), (0, 1, 0)), box((1, 1, 1)), (np.eye(3), (-5, 0, 0)), (np.eye(3), (5, 0, 0)))
        self.assertEqual(r['result'], 'contact')

    def test_turning_corner(self):
        # A 10 x 2 bar passes a post only while turning: corner radius 5.099, post face at 5.05.
        post = box((1, 1, 1), (5.55, 0, 0))
        bar = box((10, 2, 1))
        for tol, want in ((.01, 'clash'), (.2, 'contact')):
            r = self.run_path(post, bar, (turn(-60), (0, 0, 0)), (turn(60), (0, 0, 0)), tol=tol, facet=0)
            self.assertEqual(r['result'], want)
        self.assertEqual(self.run_path(box((1, 1, 1), (5.7, 0, 0)), bar, (turn(-60), (0, 0, 0)), (turn(60), (0, 0, 0)))['result'], 'clear')

    def test_off_centre_part_and_row_vectors(self):
        import os
        import tempfile
        r = turn(90).T.reshape(-1)                         # SolidWorks order
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'p.csv')
            with open(f, 'w') as o:
                o.write('a,'+','.join(map(str, [*r, 0, 0, 0]))+'\nb,'+','.join(map(str, [*r, 0, 1, 0]))+'\n')
            rows = sweep.read(f)
        s = sweep.Sweep(box((1, 1, 1), (0, 10, 0)), box((1, 1, 1), (10, 0, 0)))   # +x turns to +y
        self.assertEqual(s.check([(n, s.pose(m, t)) for n, m, t in rows])['result'], 'clash')

    def test_half_turn_is_refused(self):
        with self.assertRaises(SystemExit) as e:
            self.run_path(box((1, 1, 1), (9, 9, 9)), box((1, 1, 1)), (turn(0), (0, 0, 0)), (turn(180), (0, 0, 0)))
        self.assertEqual(e.exception.code, 2)


    def test_command_needs_a_control_that_clashes(self):
        import json
        import os
        import struct
        import subprocess
        import sys
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            m = Manifold.cube((1, 1, 1), True).to_mesh()
            tri = m.vert_properties[:, :3][m.tri_verts].astype('<f4')
            with open(os.path.join(d, 'a.stl'), 'wb') as f:
                f.write(bytes(80)+struct.pack('<I', len(tri))+b''.join(bytes(12)+t.tobytes()+bytes(2) for t in tri))
            def poses(name, *xs):
                with open(os.path.join(d, name), 'w') as f:
                    f.writelines(f'p{x},1,0,0,0,1,0,0,0,1,{x},0,0\n' for x in xs)
            poses('clear.csv', 3, 4)
            poses('through.csv', -3, 3)
            poses('hit.csv', 0)
            def go(path, control, moving='a.stl'):
                r = subprocess.run([sys.executable, '-B', sweep.__file__, 'a.stl', moving, path, '--control', control], cwd=d, capture_output=True, text=True)
                return r.returncode, json.loads(r.stdout)['result']
            self.assertEqual(go('clear.csv', 'hit.csv'), (0, 'clear'))
            self.assertEqual(go('through.csv', 'hit.csv'), (1, 'clash'))
            self.assertEqual(go('clear.csv', 'clear.csv'), (2, 'error'))
            self.assertEqual(go('clear.csv', 'hit.csv', 'none.stl'), (2, 'error'))      # a traceback would exit 1, clash


if __name__ == '__main__':
    unittest.main()
