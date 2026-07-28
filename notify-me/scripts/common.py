"""Shared constants, validation helpers, and MCP response envelopes."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


DEFAULT_BUTTONS = ["我同意", "我确认", "我操作好了", "我不同意"]
TRACKING_PREFIX = "notify_me"
JSONL_MANUAL_REVIEW_INSTRUCTION = (
    "As the final step, manually review every JSONL record that the Python program "
    "added or modified. Verify that the Python output is correct. If any record is "
    "wrong, read the relevant email through the host Gmail connector and overwrite "
    "the JSONL record with the agent-level email reading result."
)

APPROVE_KEYWORDS = (
    "我同意",
    "同意",
    "确认",
    "可以",
    "继续",
    "允许",
    "approve",
    "yes",
    "ok",
    "proceed",
)
DONE_KEYWORDS = (
    "我操作好了",
    "操作好了",
    "好了",
    "完成",
    "已完成",
    "done",
    "finished",
    "complete",
)
REJECT_KEYWORDS = (
    "我不同意",
    "不同意",
    "拒绝",
    "不可以",
    "停止",
    "取消",
    "reject",
    "no",
    "stop",
    "cancel",
)


class ToolError(Exception):
    """Error that should be returned as a tool result rather than a JSON-RPC crash."""


def _tool_result(payload: dict[str, Any], *, is_error: bool = False) -> dict[str, Any]:
    """Build the MCP content and structured-content response envelope."""
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(payload, ensure_ascii=False, indent=2),
            }
        ],
        "structuredContent": payload,
        "isError": is_error,
    }


def _require_string(args: dict[str, Any], key: str) -> str:
    value = args.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ToolError(f"`{key}` must be a non-empty string.")
    return value.strip()


def _optional_string(args: dict[str, Any], key: str) -> str | None:
    value = args.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ToolError(f"`{key}` must be a string when provided.")
    value = value.strip()
    return value or None


def _optional_bool(args: dict[str, Any], key: str, default: bool = False) -> bool:
    value = args.get(key, default)
    if not isinstance(value, bool):
        raise ToolError(f"`{key}` must be a boolean when provided.")
    return value


def _button_list(args: dict[str, Any]) -> list[str]:
    raw_buttons = args.get("buttons", DEFAULT_BUTTONS)
    if not isinstance(raw_buttons, list):
        raise ToolError("`buttons` must be an array of strings.")

    buttons: list[str] = []
    for button in raw_buttons:
        if not isinstance(button, str) or not button.strip():
            raise ToolError("Every button must be a non-empty string.")
        buttons.append(button.strip())

    if not buttons:
        raise ToolError("At least one button is required.")
    if len(buttons) > 8:
        raise ToolError("Use no more than 8 buttons.")
    return buttons


def _timeout_seconds(args: dict[str, Any]) -> float | None:
    value = args.get("timeout_seconds")
    if value is None:
        return None
    if not isinstance(value, int | float) or value <= 0:
        raise ToolError("`timeout_seconds` must be a positive number when provided.")
    return float(value)


def _new_notification_id() -> str:
    now = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"nm-{now}-{uuid4().hex[:8]}"
