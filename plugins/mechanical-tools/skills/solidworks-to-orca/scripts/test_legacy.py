"""Offline compatibility checks, each import order gets a clean interpreter."""
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from textwrap import dedent
import unittest


SCRIPTS = Path(__file__).resolve().parent
PRINT = SCRIPTS.parents[1] / 'orca-print-prep' / 'scripts'
ORDERS = list(permutations(('check', 'paths', 'orca')))


class Legacy(unittest.TestCase):
    def invoke(self, *args, cwd=SCRIPTS, fail=False):
        result = subprocess.run([sys.executable, '-B', '-X', 'utf8', *args],
                                cwd=cwd, capture_output=True, encoding='utf8')
        self.assertEqual(result.returncode != 0, fail, result.stderr or result.stdout)
        return result.stdout

    def test_old_draw_and_native_preview(self):
        for order in ORDERS:
            with self.subTest(order=order):
                self.invoke('-c', 'import ' + ', '.join(order) + '\n' + dedent(r"""
                    from paths import draw
                    import importlib.util
                    assert importlib.util.find_spec('paths') is not None
                    assert paths._draw.__globals__ is vars(paths)
                    code = [b'G1 X1 Y1 Z0.2', b';LAYER_CHANGE', b'G1 X2 E1']
                    bed = dict(printable_area=['0x0','5x0','5x5','0x5'], printable_height='3')
                    sha, layers = draw(code, {1: 'first'})
                    assert layers == {1: [(1,1,2,1)]}
                    assert draw(code, [1]) == (sha, layers, None)
                    assert draw(code, [1], None) == (sha, layers, None)
                    assert draw(code, [1], config=bed)[2]['max_mm'] == [2,1,0.2]
                    assert paths.preview.__globals__['draw'](code, [1]) == (sha, layers, None)
                """))
        self.invoke('-c', 'import paths; assert len(paths.draw([], [])) == 3', cwd=PRINT)

    def test_orca_reassignment(self):
        for order in ORDERS:
            with self.subTest(order=order):
                self.invoke('-c', 'import ' + ', '.join(order) + '\n' + dedent("""
                    orca.MACHINE = 'offline fixture'
                    assert orca.build.__globals__['MACHINE'] == 'offline fixture'
                """))

    def test_check_exports_and_main(self):
        self.invoke('-c', dedent("""
            from check import (relative_pixels, video, study, specification, design, stamp,
                               functional_inputs, check_native, compare, main, handoff, verify, run,
                               digest, snapshot, preview, heat_only, clip, need, match_targets, document)
            main()
        """), '--help')

    def test_structured_plans_route_to_the_print_checker(self):
        self.assertIn('print-plan',self.invoke('check.py','--help'))
        self.assertIn('plan',self.invoke('check.py','print-plan','--help'))
        self.assertIn('--approve-option',self.invoke('approval.py','--help'))
        self.invoke('-c', dedent("""
            import check
            from types import SimpleNamespace
            try: check.run(SimpleNamespace(action='print-plan',plan=None))
            except ValueError as exc: assert 'reviewed print plan' in str(exc)
            else: raise AssertionError('no plan accepted')
        """))

    def test_file_loaders(self):
        self.invoke('-c', dedent("""
            import runpy
            from importlib.util import module_from_spec, spec_from_file_location
            for name, attr in [('orca','build'),('mesh','measure'),('approval','review'),('play','prepare'),
                               ('loads','clip'),('service','intent'),('search','lookup')]:
                spec = spec_from_file_location('legacy_'+name,name+'.py')
                module = module_from_spec(spec)
                spec.loader.exec_module(module)
                assert getattr(module,attr).__globals__ is vars(module)
                assert callable(runpy.run_path(name+'.py')[attr])
        """))

    def test_run_as_main_namespace(self):
        self.invoke('-c', dedent("""
            import runpy
            for script, key in [('play','prepare'),('loads','clip'),('service','evaluate'),('paths','draw')]:
                f=runpy.run_path(script+'.py',run_name='__main__')[key]
                assert callable(f)
                if key=='draw':
                    assert len(f([],{}))==2 and len(f([],[]))==3
        """))

    def test_inline_cli_keeps_dictionary_adapter(self):
        self.invoke('-c', dedent("""
            import runpy,sys
            sys.argv=['check.py','paths','-h']
            try:
                runpy.run_path('check.py',run_name='__main__')
            except SystemExit as end:
                assert end.code==0
            from paths import draw
            assert len(draw([],{}))==2
            assert len(draw([],[]))==3
        """))

    def test_legacy_keywords(self):
        self.invoke('-c', dedent("""
            import check, inspect
            from paths import heat_only
            inspect.signature(check.run).bind(a=None)
            assert not heat_only(None,1,{}, {})
        """))

    def test_wrong_plate_fails_in_cli_and_python(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cad, raw = root/'clip.SLDPRT', root/'raw.csv'
            cad.write_bytes(b'offline test')
            fingerprint = sha256(cad.read_bytes()).hexdigest()
            raw.write_text('revision,cad_sha256,case,deflection,stress,pullout,pinch_total_N,'
                           'left_ms,right_ms,left_N,right_N,travel,engagement\n'
                           f'V1,{fingerprint},load,2,2,2,2,0,0,1,1,2,2\n')
            header = 'revision,case,scope,metric,unit,bound,limit,column,reduce'
            rules = ['V1,load,worst,' + row for row in (
                'deflection,mm,max,3,deflection,max', 'stress,MPa,max,3,stress,max',
                'pullout,N,min,1,pullout,min', 'pinch,N,max,3,pinch_total_N,max',
                'travel,mm,max,3,travel,max', 'engagement,mm,min,1,engagement,min')]
            table = root/'cases.csv'
            (root/'cases.required.csv').write_text('\n'.join([header, *rules]))
            source = sha256(raw.read_bytes()).hexdigest()
            table.write_text(header + ',cad_sha256,actual,source,source_sha256\n' +
                             ''.join(f'{r},{fingerprint},2,raw.csv,{source}\n' for r in rules))
            self.invoke('check.py', 'clip', 'V1', cad, table, root/'result')
            evidence = root/'result/evidence.json'
            verify = ('check.py', 'verify', 'V1', evidence, 'clip')
            self.invoke(*verify)
            self.invoke(*verify, '--plate', '1', fail=True)
            self.invoke('-c', dedent("""
                import check, sys
                from argparse import Namespace
                from pathlib import Path
                args = Namespace(action='verify', receipt=Path(sys.argv[1]),
                                 revision='V1', kind='clip', plate=None)
                assert check.run(args)['valid']
                assert check.run(args=args)==check.run(a=args)
                try:
                    check.run(args,args=args)
                except TypeError:
                    pass
                else:
                    raise AssertionError('ambiguous invocation')
                args.plate = '1'
                try:
                    check.run(args)
                except ValueError as exc:
                    assert 'plate' in str(exc)
                else:
                    raise AssertionError('design receipt accepted an unrelated plate')
            """), evidence)


if __name__ == '__main__':
    unittest.main()
