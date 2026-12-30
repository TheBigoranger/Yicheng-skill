"""Shapes with known walls. uv run --with numpy --with manifold3d python -m unittest test_wall"""
import unittest

try:
    from manifold3d import CrossSection, Manifold
    Manifold.ray_cast
except (ImportError, AttributeError) as e:
    raise unittest.SkipTest(str(e))

import wall


class WallTest(unittest.TestCase):
    def test_box_with_one_thin_side(self):
        box = Manifold.cube([40, 30, 20]) - Manifold.cube([36.9, 26, 20]).translate([2, 2, 2])      # sides 2, 1.1, 2, 2, floor 2
        r = wall.measure(box, 1.2)
        self.assertEqual(r['result'], 'thin')
        self.assertAlmostEqual(r['min'], 1.1, places=4)
        self.assertGreater(min(r['at'][0], r['to'][0]), 38.8)
        for least, doubt in ((1.1, False), (1.103, True), (1.05, False)):
            r = wall.measure(box, least)
            self.assertEqual((r['result'], r['native_check']), ('pass', doubt))

    def test_sharp_edge_is_reported_apart(self):
        r = wall.measure(CrossSection([[[0, 0], [20, 0], [0, 20]]]).extrude(30), 1.2)
        self.assertEqual(r['result'], 'pass')
        self.assertLess(r['edge']['mm'], 1.2)

    def test_groove_over_a_flat_floor_counts(self):
        plate = Manifold.cube([40, 40, 5]) - CrossSection([[[-6, 6], [0, 0], [6, 6]]]).extrude(20).rotate([90, 0, 0]).translate([20, 30, .8])
        r = wall.measure(plate, 1.2, .5)
        self.assertEqual(r['result'], 'thin')
        self.assertAlmostEqual(r['min'], .8, delta=.1)

    def test_neck_between_two_grooves(self):
        bar = CrossSection([[[0, 0], [9, 0], [10, 2], [11, 0], [20, 0], [20, 4.7], [11, 4.7], [10, 2.7], [9, 4.7], [0, 4.7]]]).extrude(15)
        for shift in (0, .2):                                  # opposite, then the lower one moved to the side
            m = bar.warp(lambda p: (p[0]+shift*(p[1] < 2.1)*(8 < p[0] < 12), p[1], p[2]))
            r = wall.measure(m.rotate([20, 30, 40]), 1.2)
            self.assertEqual(r['result'], 'thin')
            self.assertAlmostEqual(r['min'], (.7**2+shift**2)**.5, places=3)

    def test_web_between_pocket_corners(self):
        block = Manifold.cube([42, 36, 12]) - Manifold.cube([13, 12, 6]).translate([6, 5, 6.525]) - Manifold.cube([13, 12, 5.475]).translate([20.05, 18.05, 0])
        r = wall.measure(block.rotate([20, 30, 40]), 2.4)
        self.assertEqual(r['result'], 'thin')
        self.assertAlmostEqual(r['min'], 1.05*3**.5, places=3)

    def test_gap_between_two_arms_is_no_wall(self):
        fork = (Manifold.cube([34, 12, 4]) + Manifold.cube([12, 2, 10]).translate([0, 10, 0])
                + Manifold.cube([34, 12.4, 3.4]).translate([0, 12.6, 0]) + Manifold.cube([6, 25, 3.4]).translate([28, 0, 0]))
        r = wall.measure(fork, 2.4)
        self.assertEqual(r['result'], 'thin')                  # only the 2 mm stop
        self.assertAlmostEqual(r['min'], 2, places=3)

    def test_neck_between_steep_grooves(self):
        bar = CrossSection([[[0, 0], [9, 0], [10, 5], [11, 0], [20, 0], [20, 10.7], [11.4, 10.7], [10.4, 5.7], [9.4, 10.7], [0, 10.7]]]).extrude(10)
        self.assertAlmostEqual(wall.measure(bar, 1.2)['min'], .65**.5, places=3)

    def test_inner_corners_are_not_thin(self):
        step = CrossSection([[[0, 0], [20, 0], [20, 5], [8, 5], [8, 12], [0, 12]]]).extrude(15)
        self.assertAlmostEqual(wall.measure(step, 1.2)['min'], 5, places=3)

    def test_round_tube(self):
        tube = Manifold.cylinder(30, 10, 10, 200) - Manifold.cylinder(30, 9, 9, 200)
        self.assertAlmostEqual(wall.measure(tube, .5)['min'], 1, delta=.003)


if __name__ == '__main__':
    unittest.main()
