"""A bar with textbook answers. uv run --with ngsolve python -m unittest test_stress"""
import os
import tempfile
import unittest
from unittest import mock

try:
    import ngsolve
    from netgen.occ import Box, Pnt
except ImportError as e:
    raise unittest.SkipTest(str(e))

import stress


class StressTest(unittest.TestCase):
    def case(self, force, points, **k):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'BAR.STEP')
            Box(Pnt(0, 0, 0), Pnt(100, 10, 6)).WriteStep(f)
            return stress.run(dict(dict(step=f, E=3500, nu=.36, fixed=[[0, 5, 3]], loads=[dict(at=[[100, 5, 3]], force=force)], size=[6, 4], points=points), **k))

    def test_tension(self):
        r = self.case([600, 0, 0], [[50, 5, 3], [60, 1, 1]])['runs'][-1]
        for s in r['mises_at_points']:
            self.assertAlmostEqual(s, 10, delta=.02)                  # F / A
        self.assertAlmostEqual(r['max_move'], 600*100/3500/60, delta=.005)
        self.assertAlmostEqual(r['reaction'][0], -600, delta=.01)

    def test_bending(self):
        r = self.case([0, 0, -10], [[50, 5, 5.9]])
        i = 10*6**3/12
        self.assertAlmostEqual(r['runs'][-1]['mises_at_points'][0], 10*50*2.9/i, delta=.03)
        self.assertAlmostEqual(r['runs'][-1]['max_move'], 10*100**3/3/3500/i, delta=.02*5.3)
        self.assertLess(r['change']['max_move'], .01)
        self.assertGreater(r['runs'][-1]['mises_peak'], 15)                # 16.7 at the root surface, sampled inside
        self.assertLess(r['runs'][-1]['peak_at'][0], 5)

    def test_wrong_points_stop(self):
        for k in (dict(fixed=[[0, 0, 3]]), dict(fixed=[[0, 5, 20]]), dict(fixed=[[100, 5, 3]]), dict(points=[[50, 5, 9]])):
            with self.assertRaises(SystemExit) as e:
                self.case([0, 0, -10], **dict(dict(points=[]), **k))
            self.assertEqual(e.exception.code, 2)


    def test_loaded_area_and_node_cap(self):
        self.case([600, 0, 0], [], loads=[dict(at=[[100, 5, 3]], force=[600, 0, 0], area=60)])
        for cap, k in ((stress.MAX_NODES, dict(loads=[dict(at=[[100, 5, 3]], force=[600, 0, 0], area=50)])), (100, {})):
            with mock.patch.object(stress, 'MAX_NODES', cap), self.assertRaises(SystemExit) as e:
                self.case([600, 0, 0], [], **k)
            self.assertEqual(e.exception.code, 2)

    def test_verdict(self):
        self.assertEqual(stress.judge([9, 5], 10, [.4, .1]), 'pass')
        self.assertEqual(stress.judge([9, 5], 10, [.6, .1]), 'unsettled')
        self.assertEqual(stress.judge([10.1, 5], 10, [0, 0]), 'over')

    def test_command(self):
        import json
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as d:
            Box(Pnt(0, 0, 0), Pnt(100, 10, 6)).WriteStep(os.path.join(d, 'bar.step'))
            case = dict(step='bar.step', E=3500, nu=.36, fixed=[[0, 5, 3]], loads=[dict(at=[[100, 5, 3]], force=[600, 0, 0], area=60)], size=[6, 4], points=[[50, 5, 3]], limit=11)
            for change, want in (({}, (0, 'pass')), (dict(limit=9), (1, 'over')), (dict(size=[6]), (2, 'error')), (dict(step='none.step'), (2, 'error')), (dict(step='case.json'), (2, 'error'))):
                with open(os.path.join(d, 'case.json'), 'w') as f:
                    json.dump({**case, **change}, f)
                r = subprocess.run([sys.executable, '-B', stress.__file__, 'case.json'], cwd=d, capture_output=True, text=True)
                self.assertEqual((r.returncode, json.loads(r.stdout.splitlines()[-1])['result']), want, r.stdout+r.stderr)


if __name__ == '__main__':
    unittest.main()
