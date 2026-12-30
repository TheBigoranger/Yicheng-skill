"""Offline regression cases. Run with python -B test_preflight.py."""
from io import BytesIO
from pathlib import Path
import struct
import tempfile
import unittest

from mesh import report
from paths import draw


def tetrahedron(side):
    a, b, c, d = (0,0,0), (side,0,0), (0,side,0), (0,0,side)
    return [(a,c,b), (a,b,d), (a,d,c), (b,c,d)]


def binary(faces):
    return struct.pack('<80sI', b'solid', len(faces)) + b''.join(
        struct.pack('<12x9f2x', *a, *b, *c) for a,b,c in faces)


class Geometry(unittest.TestCase):
    def test_ascii_matches_binary_despite_facet_order(self):
        faces = tetrahedron(2)
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder)/'text.stl', Path(folder)/'binary.stl'
            b.write_bytes(binary(faces))
            lines = ['solid part']
            for u,v,w in reversed(faces):
                lines.extend(['facet normal 0 0 0','outer loop'])
                lines.extend('vertex %g %g %g' % p for p in (v,w,u))
                lines.extend(['endloop','endfacet'])
            a.write_text('\n'.join([*lines, 'endsolid part']))
            self.assertIsNone(report(a,b)['change']['changed_triangle_bounds_mm'])

    def test_size_volume_poses_and_change(self):
        with tempfile.TemporaryDirectory() as folder:
            old, new = (Path(folder)/f'{n}.stl' for n in (1,2))
            old.write_bytes(binary(tetrahedron(1)))
            new.write_bytes(binary(tetrahedron(2)))
            result = report(new, old)
            self.assertEqual(result['size_mm'], [2,2,2])
            self.assertAlmostEqual(result['change']['delta_volume_mm3'], 7/6)
            self.assertEqual(result['change']['changed_triangle_bounds_mm'], [[0,2]]*3)
            self.assertEqual(len(result['up']), 6)
            self.assertEqual(result['up']['+Z']['contact_mm2'], 2)
            self.assertEqual(result['up']['+Z']['overhang_mm2'], 0)
            self.assertEqual(result['up']['-Z']['contact_mm2'], 0)
            self.assertIsNone(report(new,new)['change']['changed_triangle_bounds_mm'])

    def test_invalid_meshes(self):
        faces = tetrahedron(2)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'bad.stl'
            for raw in (b'', binary([]), binary(faces)[:-1], binary(faces[:-1]),
                        binary(faces + faces[:1]), binary([f[::-1] for f in faces]),
                        binary(tetrahedron(float('nan'))), binary(tetrahedron(0))):
                path.write_bytes(raw)
                with self.subTest(raw=raw[:90]), self.assertRaises(ValueError):
                    report(path)


BED = dict(printable_area=['-5x-4','5x-4','5x4','-5x4'], printable_height='10')
START = b'G90\nM83\nG1 X-1 Y0 Z0.2\n;LAYER_CHANGE\nG1 X1 E1\n;LAYER_CHANGE\n'


class Extrusion(unittest.TestCase):
    def test_empty_intermediate_layer(self):
        with self.assertRaisesRegex(ValueError,'layer 2'):
            draw(BytesIO(START+b';LAYER_CHANGE\nG1 Y3 E1\n'),[1,3],config=BED)

    def test_absolute_e_reset_park_and_hop(self):
        code = START + b'G1 Z11\nG1 Z1\nM82\nG92 E0\nG1 Y3 E1\nG1 Z15\nG1 X50 E0\n; max_z_height: 1.00\n'
        _, layers, limits = draw(BytesIO(code), [1], config=BED)
        self.assertEqual(layers[1], [(-1,0,1,0)])
        self.assertEqual(limits['max_mm'], [1,3,1])
        self.assertEqual(limits['xy_margin_mm'], 1)
        self.assertEqual(limits['z_margin_mm'], 9)

    def test_unpictured_layer_and_unsupported_coordinates(self):
        for line in (b'G1 X6 E1', b'G1 Y-5 E1', b'G1 Z11\nG1 X0 E1', b'G1 Z-1 X0 E1',
                     b'G1 X8\nG1 X0 E1', b'G92 X0', b'G2 X2 E1', b'G91', b'G1 Znan',
                     b'; max_z_height: 1.3', b'; max_z_height: nan', b'; printable_height = 20',
                     b'; printable_area = 0x0,10x0,10x8,0x8'):
            with self.subTest(line=line), self.assertRaises(ValueError):
                draw(BytesIO(START + line), [1], config=BED)
        with self.assertRaises(ValueError):
            draw(BytesIO(START), [1], config=dict(BED, bed_exclude_area=['1x1','2x2']))


if __name__ == '__main__':
    unittest.main()
