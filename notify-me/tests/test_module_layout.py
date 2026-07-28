from __future__ import annotations

import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]


class ModuleLayoutTests(unittest.TestCase):
    """Keep the MCP entry point thin and functional code discoverable."""

    def test_scripts_are_split_by_responsibility(self) -> None:
        expected = {
            "__init__.py",
            "common.py",
            "config.py",
            "desktop.py",
            "email.py",
            "protocol.py",
            "replies.py",
            "telegram.py",
            "tools.py",
        }
        scripts_dir = SKILL_ROOT / "scripts"

        self.assertTrue(scripts_dir.is_dir())
        self.assertEqual(expected, {path.name for path in scripts_dir.glob("*.py")})

    def test_server_is_only_an_entry_point(self) -> None:
        lines = (SKILL_ROOT / "server.py").read_text(encoding="utf-8").splitlines()

        self.assertLessEqual(len(lines), 35)


if __name__ == "__main__":
    unittest.main()
