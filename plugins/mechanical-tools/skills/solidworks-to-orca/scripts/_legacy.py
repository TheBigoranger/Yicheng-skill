"""Forward standalone scripts and imports from projects using the old skill path."""
from pathlib import Path
from runpy import run_path
import sys


def load(skill, filename, name):
    folder = Path(__file__).resolve().parents[2] / skill / 'scripts'
    sys.path.insert(0, str(folder))
    try:
        return run_path(str(folder / filename), run_name=name)
    finally:
        sys.path.pop(0)
