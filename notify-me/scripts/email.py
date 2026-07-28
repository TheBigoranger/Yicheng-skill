"""Prepare tracked Gmail requests without owning the host Gmail session."""

from __future__ import annotations

import textwrap
from typing import Any

from .common import (
    DEFAULT_BUTTONS,
    JSONL_MANUAL_REVIEW_INSTRUCTION,
    ToolError,
    _new_notification_id,
    _optional_bool,
    _optional_string,
    _require_string,
)
from .config import _recipient_email
from .desktop import show_desktop_feedback_prompt
from .replies import _reply_search_queries, _tracked_body, _tracked_subject


def build_gmail_send_request(args: dict[str, Any]) -> dict[str, Any]:
    subject = _require_string(args, "subject")
    body = _require_string(args, "body")
    notification_id = _optional_string(args, "notification_id") or _new_notification_id()
    strategy_note = _optional_string(args, "strategy")
    recipient = _recipient_email(args)

    payload: dict[str, Any] = {
        "to": recipient,
        "subject": _tracked_subject(subject, notification_id),
        "body": _tracked_body(body, notification_id, strategy_note),
    }

    for key in ("cc", "bcc", "attachment_files"):
        value = _optional_string(args, key)
        if value is not None:
            payload[key] = value

    reply_message_id = args.get("reply_message_id")
    if reply_message_id is not None:
        if not isinstance(reply_message_id, str) or not reply_message_id.strip():
            raise ToolError("`reply_message_id` must be a non-empty string or null.")
        payload["reply_message_id"] = reply_message_id.strip()
    else:
        payload["reply_message_id"] = None

    return {
        "status": "needs_host_gmail_send",
        "notification_id": notification_id,
        "recipient": recipient,
        "gmail_plugin": "@gmail",
        "gmail_tool": "mcp__codex_apps__gmail._send_email",
        "payload": payload,
        "reply_catch": {
            "gmail_plugin": "@gmail",
            "search_tool": "mcp__codex_apps__gmail._search_email_ids",
            "read_tool": "mcp__codex_apps__gmail._read_email",
            "queries": _reply_search_queries(notification_id),
            "handle_tool": "notify_me_handle_email_reply",
        },
        "jsonl_manual_review_instruction": JSONL_MANUAL_REVIEW_INSTRUCTION,
        "host_instruction": (
            "Call the Gmail plugin send-email tool with `payload`. Later, search Gmail "
            "with one of `reply_catch.queries`, read matching replies, and call "
            "`notify_me_handle_email_reply` with the reply text. The local MCP server "
            "cannot directly access the host's @gmail connector session. "
            f"{JSONL_MANUAL_REVIEW_INSTRUCTION}"
        ),
    }


def prompt_then_gmail_request(args: dict[str, Any]) -> dict[str, Any]:
    prompt_args = {
        "title": args.get("title", "桌面确认"),
        "message": _require_string(args, "message"),
        "detail": _optional_string(args, "detail"),
        "buttons": args.get("buttons", DEFAULT_BUTTONS),
        "timeout_seconds": args.get("timeout_seconds"),
        "default_button": args.get("default_button"),
        "width": args.get("width", 560),
        "allow_input": _optional_bool(args, "allow_input", True),
        "input_label": args.get("input_label", "补充说明（可选）"),
        "input_placeholder": args.get("input_placeholder"),
    }
    prompt_result = show_desktop_feedback_prompt(prompt_args)

    subject = args.get("subject", "桌面反馈结果")
    if not isinstance(subject, str) or not subject.strip():
        raise ToolError("`subject` must be a non-empty string when provided.")

    body_prefix = args.get("body_prefix", "桌面弹窗收到以下反馈：")
    if not isinstance(body_prefix, str) or not body_prefix.strip():
        raise ToolError("`body_prefix` must be a non-empty string when provided.")

    feedback = prompt_result["button"]
    if feedback is None:
        if prompt_result["timed_out"]:
            feedback = "未选择（超时）"
        elif prompt_result["closed"]:
            feedback = "未选择（窗口关闭）"
        else:
            feedback = "未选择"

    input_text = prompt_result.get("input_text")
    input_section = f"\n        补充说明：{input_text}" if input_text else ""

    body = textwrap.dedent(
        f"""\
        {body_prefix.strip()}

        反馈按钮：{feedback}{input_section}
        弹窗标题：{prompt_args["title"]}
        弹窗内容：{prompt_args["message"]}
        耗时：{prompt_result["elapsed_seconds"]} 秒
        """
    ).strip()

    request = build_gmail_send_request(
        {
            "subject": subject.strip(),
            "body": body,
            "strategy": "根据邮件回复判断：同意则继续；不同意则停止；操作好了则视为完成。",
        }
    )
    request["desktop_feedback"] = prompt_result
    return request
