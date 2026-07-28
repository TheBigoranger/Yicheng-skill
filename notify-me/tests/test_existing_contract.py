from __future__ import annotations

import sys
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT))

import server  # noqa: E402


class ExistingContractTests(unittest.TestCase):
    """Characterize the public MCP contract before the module split."""

    def test_tool_names_remain_stable(self) -> None:
        self.assertEqual(
            [tool["name"] for tool in server.TOOLS],
            [
                "notify_me",
                "notify_me_email_to_ethan",
                "notify_me_prompt_then_email_to_ethan",
                "notify_me_reply_catch_plan",
                "notify_me_telegram_send",
                "notify_me_telegram_updates",
                "notify_me_telegram_handle_callback",
                "notify_me_handle_email_reply",
            ],
        )

    def test_initialize_and_tool_listing(self) -> None:
        initialized = server._handle_request(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2024-11-05"},
            }
        )
        listed = server._handle_request(
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
        )

        self.assertEqual(initialized["result"]["serverInfo"]["name"], "notify_me")
        self.assertEqual(listed["result"]["tools"], server.TOOLS)

    def test_reply_classification_contract(self) -> None:
        approved = server.classify_reply_strategy(
            {"notification_id": "approval", "reply_text": "我确认，可以继续"}
        )
        rejected = server.classify_reply_strategy(
            {"notification_id": "rejection", "reply_text": "不同意，请停止"}
        )
        done = server.classify_reply_strategy(
            {"notification_id": "done", "reply_text": "我操作好了"}
        )

        self.assertEqual(approved["decision"], "approved")
        self.assertEqual(rejected["decision"], "rejected")
        self.assertEqual(done["decision"], "done")

    def test_invalid_tool_call_is_returned_as_a_tool_error(self) -> None:
        response = server._handle_request(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "missing_tool", "arguments": {}},
            }
        )

        self.assertTrue(response["result"]["isError"])
        self.assertIn("Unknown tool", response["result"]["structuredContent"]["error"])

    def test_valid_tool_call_returns_structured_content(self) -> None:
        response = server._handle_request(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "notify_me_handle_email_reply",
                    "arguments": {
                        "notification_id": "protocol-call",
                        "reply_text": "确认继续",
                    },
                },
            }
        )

        self.assertFalse(response["result"]["isError"])
        self.assertEqual(response["result"]["structuredContent"]["decision"], "approved")

    def test_unknown_method_returns_json_rpc_error(self) -> None:
        response = server._handle_request(
            {"jsonrpc": "2.0", "id": 5, "method": "unknown/method", "params": {}}
        )

        self.assertEqual(response["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
