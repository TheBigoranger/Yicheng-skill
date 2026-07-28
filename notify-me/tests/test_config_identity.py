from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT))

import server  # noqa: E402


class ConfigIdentityTests(unittest.TestCase):
    """Verify that personal routing data comes from the ignored local config."""

    def _config_path(self, config: dict[str, object]) -> Path:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        path = Path(temp_dir.name) / "notify_me.local.json"
        path.write_text(json.dumps(config), encoding="utf-8")
        return path

    def test_gmail_recipient_comes_from_local_config(self) -> None:
        path = self._config_path({"email": {"recipient": "configured@example.com"}})

        request = server.build_gmail_send_request(
            {
                "config_path": str(path),
                "subject": "Subject",
                "body": "Body",
                "notification_id": "configured-recipient",
            }
        )

        self.assertEqual(request["recipient"], "configured@example.com")
        self.assertEqual(request["payload"]["to"], "configured@example.com")

    def test_reply_plan_sender_comes_from_local_config(self) -> None:
        path = self._config_path({"email": {"recipient": "configured@example.com"}})

        plan = server.build_reply_catch_plan(
            {
                "config_path": str(path),
                "notification_id": "configured-sender",
            }
        )

        self.assertTrue(all("from:configured@example.com" in query for query in plan["queries"]))

    def test_missing_email_recipient_fails_clearly(self) -> None:
        path = self._config_path({"telegram": {}})

        with self.assertRaisesRegex(server.ToolError, "email.recipient"):
            server.build_gmail_send_request(
                {
                    "config_path": str(path),
                    "subject": "Subject",
                    "body": "Body",
                }
            )

    def test_tool_descriptions_do_not_contain_an_email_address(self) -> None:
        descriptions = "\n".join(tool["description"] for tool in server.TOOLS)
        self.assertNotRegex(descriptions, r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")

    def test_example_config_documents_the_complete_shape(self) -> None:
        example = json.loads(
            (SKILL_ROOT / "notify_me.local.example.json").read_text(encoding="utf-8")
        )

        self.assertEqual({"email", "telegram"}, example.keys())
        self.assertEqual({"recipient"}, example["email"].keys())
        self.assertEqual({"bot_token", "chat_id"}, example["telegram"].keys())
        self.assertEqual("REPLACE_WITH_YOUR_EMAIL", example["email"]["recipient"])


if __name__ == "__main__":
    unittest.main()
