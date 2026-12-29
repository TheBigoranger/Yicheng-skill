from _legacy import load
globals().update(load('orca-print-prep', 'paths.py', __name__))


# Pre-envelope callers unpack two values when drawing without a machine configuration.
_draw = draw
def draw(stream, chosen, *args, **kwargs):
    result = _draw(stream, chosen, *args, **kwargs)
    return result if args or kwargs else result[:2]
