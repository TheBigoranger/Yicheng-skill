"""Forward standalone scripts and imports from projects using the old skill path."""
from importlib.util import spec_from_file_location
from pathlib import Path
from runpy import run_path
import sys


def load(skill, filename, name, *, forward=None):
    folder = Path(__file__).resolve().parents[2] / skill / 'scripts'
    sys.path.insert(0, str(folder))
    try:
        if forward is None:
            return run_path(str(folder / filename), run_name=name)
        # Execute the local sibling in the caller's own module, including file loaders.
        spec = spec_from_file_location(name, folder / filename)
        forward['__file__'] = spec.origin
        exec(spec.loader.get_code(name), forward)
    finally:
        sys.path.pop(0)
