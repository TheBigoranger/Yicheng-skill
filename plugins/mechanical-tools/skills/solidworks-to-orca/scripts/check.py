"""Forward the former check.py CLI to the two standalone skills."""
import sys
from _legacy import load


if __name__ == '__main__':
    args = sys.argv[1:]
    if not args or args[0] in ('-h','--help') or args in (['verify','-h'], ['verify','--help']):
        print('solidworks-design: stamp, archive, part, clip, frames, motion, verify REV RECEIPT {part,clip,motion}')
        print('orca-print-prep: copy, paths, verify REV RECEIPT paths --plate N')
        sys.exit(0 if args else 2)
    printing = args[0] in ('copy','paths') or (args[0]=='verify' and any(a.startswith('--plate') for a in args))
    load('orca-print-prep' if printing else 'solidworks-design', 'check.py', __name__)
else:
    _cad = load('solidworks-design', 'check.py', 'design_check')
    _print = load('orca-print-prep', 'check.py', 'print_check')
    handoff = _print['handoff']

    def verify(receipt, revision, action, plate=None):
        target = _print if action in ('copy','paths') else _cad
        return target['verify'](receipt, revision, action, plate)

    def run(args):
        kind = args.kind if args.action == 'verify' else args.action
        target = _print if kind in ('copy','paths') else _cad
        return target['run'](args)
