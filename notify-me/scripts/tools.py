"""Declare the public MCP tools and route calls to functional modules."""

from __future__ import annotations

from typing import Any

from .common import DEFAULT_BUTTONS, ToolError, _tool_result
from .config import TELEGRAM_CHAT_ID_ENV, TELEGRAM_TOKEN_ENV
from .desktop import show_desktop_feedback_prompt
from .email import build_gmail_send_request, prompt_then_gmail_request
from .replies import build_reply_catch_plan, classify_reply_strategy
from .telegram import (
    get_telegram_updates,
    handle_telegram_callback,
    send_telegram_notification,
)


TOOLS: list[dict[str, Any]] = [
    {
        "name": "notify_me",
        "description": (
            "Show a local desktop modal with customizable feedback buttons and an optional "
            "text input field. Returns both the selected button and any typed input."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "default": "桌面确认"},
                "message": {"type": "string"},
                "detail": {"type": "string"},
                "buttons": {
                    "type": "array",
                    "items": {"type": "string"},
                    "default": DEFAULT_BUTTONS,
                },
                "default_button": {"type": "string"},
                "timeout_seconds": {"type": "number"},
                "width": {"type": "integer", "minimum": 320, "maximum": 1600, "default": 560},
                "allow_input": {
                    "type": "boolean",
                    "default": True,
                    "description": "Show a multi-line text input below the message.",
                },
                "input_label": {
                    "type": "string",
                    "default": "补充说明（可选）",
                    "description": "Label shown above the optional text input.",
                },
                "input_placeholder": {
                    "type": "string",
                    "description": "Placeholder hint shown in the empty input field.",
                },
            },
            "required": ["message"],
            "additionalProperties": False,
        },
    },
    {
        "name": "notify_me_email_to_ethan",
        "description": (
            "Prepare a tracked Gmail-plugin send request for the configured recipient. "
            "The returned token and Gmail queries let the host catch replies later."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "subject": {"type": "string"},
                "body": {"type": "string"},
                "notification_id": {"type": "string"},
                "strategy": {"type": "string"},
                "cc": {"type": "string"},
                "bcc": {"type": "string"},
                "attachment_files": {"type": "string"},
                "reply_message_id": {"type": ["string", "null"]},
            },
            "required": ["subject", "body"],
            "additionalProperties": False,
        },
    },
    {
        "name": "notify_me_prompt_then_email_to_ethan",
        "description": (
            "Show a desktop feedback prompt with optional text input and prepare a "
            "Gmail-plugin send request with the selected feedback for the configured recipient."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "default": "桌面确认"},
                "message": {"type": "string"},
                "detail": {"type": "string"},
                "buttons": {
                    "type": "array",
                    "items": {"type": "string"},
                    "default": DEFAULT_BUTTONS,
                },
                "default_button": {"type": "string"},
                "timeout_seconds": {"type": "number"},
                "width": {"type": "integer", "minimum": 320, "maximum": 1600, "default": 560},
                "allow_input": {
                    "type": "boolean",
                    "default": True,
                    "description": "Show a multi-line text input below the message.",
                },
                "input_label": {
                    "type": "string",
                    "default": "补充说明（可选）",
                    "description": "Label shown above the optional text input.",
                },
                "input_placeholder": {
                    "type": "string",
                    "description": "Placeholder hint shown in the empty input field.",
                },
                "subject": {"type": "string", "default": "桌面反馈结果"},
                "body_prefix": {"type": "string", "default": "桌面弹窗收到以下反馈："},
            },
            "required": ["message"],
            "additionalProperties": False,
        },
    },
    {
        "name": "notify_me_reply_catch_plan",
        "description": (
            "Build the Gmail search/read plan for catching replies to a tracked notify_me email."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "notification_id": {"type": "string"},
                "from_email": {
                    "type": "string",
                    "description": "Defaults to the configured email.recipient.",
                },
                "newer_than": {"type": "string", "default": "7d"},
            },
            "required": ["notification_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "notify_me_telegram_send",
        "description": (
            "Send a Telegram message through the Telegram Bot API, optionally with inline "
            "feedback buttons."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "message": {"type": "string"},
                "buttons": {"type": "array", "items": {"type": "string"}},
                "notification_id": {"type": "string"},
                "bot_token": {
                    "type": "string",
                    "description": f"Optional; otherwise read from {TELEGRAM_TOKEN_ENV}.",
                },
                "chat_id": {
                    "type": "string",
                    "description": f"Optional; otherwise read from {TELEGRAM_CHAT_ID_ENV}.",
                },
                "include_tracking": {"type": "boolean", "default": True},
                "parse_mode": {"type": "string"},
            },
            "required": ["message"],
            "additionalProperties": False,
        },
    },
    {
        "name": "notify_me_telegram_updates",
        "description": (
            "Poll Telegram Bot API getUpdates so the host can catch text replies or button callbacks."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "bot_token": {
                    "type": "string",
                    "description": f"Optional; otherwise read from {TELEGRAM_TOKEN_ENV}.",
                },
                "offset": {"type": "integer"},
                "limit": {"type": "integer", "default": 10, "minimum": 1, "maximum": 100},
                "timeout": {"type": "integer", "default": 0, "minimum": 0, "maximum": 50},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "notify_me_telegram_handle_callback",
        "description": (
            "Classify Telegram inline button callback data. When callback_query_id and chat_id "
            "are supplied, also answer the callback and post a visible acknowledgement in chat."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "callback_data": {"type": "string"},
                "notification_id": {"type": "string"},
                "strategy": {"type": "string"},
                "callback_query_id": {
                    "type": "string",
                    "description": "The callback_query.id returned by Telegram getUpdates.",
                },
                "chat_id": {
                    "type": ["string", "integer"],
                    "description": "The callback_query.message.chat.id returned by Telegram.",
                },
                "ack_message": {
                    "type": "string",
                    "description": (
                        "Optional visible acknowledgement. Defaults according to the classified "
                        "decision, for example `已收到你的确认。` for approval."
                    ),
                },
                "bot_token": {
                    "type": "string",
                    "description": f"Optional; otherwise read from {TELEGRAM_TOKEN_ENV}.",
                },
            },
            "required": ["callback_data"],
            "additionalProperties": False,
        },
    },
    {
        "name": "notify_me_handle_email_reply",
        "description": (
            "Classify a reply to a tracked notify_me email and return the strategy "
            "decision the host agent should execute."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "notification_id": {"type": "string"},
                "reply_text": {"type": "string"},
                "strategy": {"type": "string"},
            },
            "required": ["notification_id", "reply_text"],
            "additionalProperties": False,
        },
    },
]


def _handle_tool_call(params: dict[str, Any]) -> dict[str, Any]:
    name = params.get("name")
    arguments = params.get("arguments") or {}
    if not isinstance(arguments, dict):
        raise ToolError("`arguments` must be an object.")

    if name in ("notify_me", "desktop_feedback_prompt"):
        return _tool_result(show_desktop_feedback_prompt(arguments))
    if name in ("notify_me_email_to_ethan", "gmail_message_to_ethan"):
        return _tool_result(build_gmail_send_request(arguments))
    if name in ("notify_me_prompt_then_email_to_ethan", "prompt_then_gmail_to_ethan"):
        return _tool_result(prompt_then_gmail_request(arguments))
    if name == "notify_me_reply_catch_plan":
        return _tool_result(build_reply_catch_plan(arguments))
    if name == "notify_me_telegram_send":
        return _tool_result(send_telegram_notification(arguments))
    if name == "notify_me_telegram_updates":
        return _tool_result(get_telegram_updates(arguments))
    if name == "notify_me_telegram_handle_callback":
        return _tool_result(handle_telegram_callback(arguments))
    if name == "notify_me_handle_email_reply":
        return _tool_result(classify_reply_strategy(arguments))
    raise ToolError(f"Unknown tool: {name}")
