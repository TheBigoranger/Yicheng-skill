"""Keep the former check.py CLI and Python functions, including plate validation."""
import sys
from _legacy import load


def main():
    args = sys.argv[1:]
    if not args or args[0] in ('-h','--help') or args in (['verify','-h'], ['verify','--help']):
        print('solidworks-design: stamp, archive, status, part, clip, frames, motion, trial, verify REV RECEIPT {part,clip,motion,trial}')
        print('orca-print-prep: print-plan, copy, paths --plan FOLDER, verify REV RECEIPT paths --plate N')
        sys.exit(0 if args else 2)
    printing = args[0] in ('copy','paths','print-plan') or (args[0]=='verify' and
               any(a.split('=')[0] in ('--p','--pl','--pla','--plat','--plate') for a in args))
    if printing:
        import paths
    load('orca-print-prep' if printing else 'solidworks-design', 'check.py', '__main__')


if __name__ == '__main__':
    main()
else:
    # Reserve the legacy draw adapter before the print checker imports paths.
    import paths as _paths

    _cad = load('solidworks-design', 'check.py', 'design_check')
    _print = load('orca-print-prep', 'check.py', 'print_check')
    for _name in ('relative_pixels','video','study','specification','design','stamp','functional_inputs',
                  'clip','need','match_targets','document'):
        globals()[_name] = _cad[_name]
    for _name in ('handoff','check_native','compare','digest','snapshot','preview'):
        globals()[_name] = _print[_name]
    heat_only = _paths.heat_only

    def verify(receipt, revision, action, plate=None):
        target = _print if action in ('copy','paths','print-plan') else _cad
        return target['verify'](receipt, revision, action, plate)

    def run(a=None, *, args=None):
        if (a is None) == (args is None):
            raise TypeError('pass one argument to run')
        if a is None:
            a = args
        if a.action == 'verify':
            return verify(a.receipt, a.revision, a.kind, getattr(a, 'plate', None))
        target = _print if a.action in ('copy','paths','print-plan') else _cad
        return target['run'](a)
