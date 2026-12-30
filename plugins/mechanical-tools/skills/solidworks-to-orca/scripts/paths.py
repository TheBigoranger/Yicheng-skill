"""Legacy {layer: label} calls return two values. Sequences and extended calls
retain the native three-value result, regardless of import order.
"""
from _legacy import load
load('orca-print-prep', 'paths.py', __name__, forward=globals())


_draw = draw
def draw(stream, chosen, *args, **kwargs):
    result = _draw(stream, chosen, *args, **kwargs)
    return result[:2] if isinstance(chosen, dict) and not args and not kwargs else result
