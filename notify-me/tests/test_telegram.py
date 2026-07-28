from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch


SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT))

from scripts.common import ToolError  # noqa: E402
from scripts.telegram import handle_telegram_callback  # noqa: E402
from scripts.tools import TOOLS  # noqa: E402


class TelegramCallbackTests(unittest.TestCase):
    """Verify callback classification and visible Telegram acknowledgement."""

    @patch("scripts.telegram._telegram_api_call")
    def test_callback_is_answered_and_acknowledged_in_chat(self, api_call) -> None:
        api_call.side_effect = [
            {"ok": True, "result": True},
            {
                "ok": True,
                "result": {
                    "message_id": 99,
                    "date": 1_785_200_000,
                    "text": "已收到你的确认。",
                },
            },
        ]

        result = handle_telegram_callback(
            {
                "callback_data": "确认，我看到了",
                "notification_id": "nm-test",
                "callback_query_id": "callback-123",
                "chat_id": "chat-456",
                "bot_token": "test-token",
            }
        )

        self.assertEqual(result["decision"], "approved")
        self.assertTrue(result["callback_answered"])
        self.assertTrue(result["acknowledged"])
        self.assertEqual(result["ack_message_id"], 99)
        self.assertEqual(
            api_call.call_args_list[0].args,
            (
                "test-token",
                "answerCallbackQuery",
                {
                    "callback_query_id": "callback-123",
                    "text": "已收到你的确认。",
                    "show_alert": False,
                },
            ),
        )
        self.assertEqual(
            api_call.call_args_list[1].args,
            (
                "test-token",
                "sendMessage",
                {
                    "chat_id": "chat-456",
                    "text": "已收到你的确认。",
                },
            ),
        )

    @patch("scripts.telegram._telegram_api_call")
    def test_legacy_classification_does_not_call_telegram(self, api_call) -> None:
        result = handle_telegram_callback({"callback_data": "确认"})

        self.assertEqual(result["decision"], "approved")
        self.assertFalse(result["callback_answered"])
        self.assertFalse(result["acknowledged"])
        api_call.assert_not_called()

    def test_partial_callback_metadata_is_rejected(self) -> None:
        with self.assertRaisesRegex(ToolError, "provided together"):
            handle_telegram_callback(
                {
                    "callback_data": "确认",
                    "callback_query_id": "callback-123",
                }
            )

    def test_callback_tool_schema_exposes_acknowledgement_fields(self) -> None:
        callback_tool = next(
            tool for tool in TOOLS if tool["name"] == "notify_me_telegram_handle_callback"
        )
        properties = callback_tool["inputSchema"]["properties"]

        self.assertIn("callback_query_id", properties)
        self.assertIn("chat_id", properties)
        self.assertIn("ack_message", properties)
        self.assertIn("bot_token", properties)


if __name__ == "__main__":
    unittest.main()
