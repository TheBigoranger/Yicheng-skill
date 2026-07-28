"""Build tracked reply queries and classify email or callback responses."""

from __future__ import annotations

import re
from typing import Any

from .common import (
    APPROVE_KEYWORDS,
    DONE_KEYWORDS,
    JSONL_MANUAL_REVIEW_INSTRUCTION,
    REJECT_KEYWORDS,
    TRACKING_PREFIX,
    ToolError,
    _optional_string,
    _require_string,
)
from .config import _recipient_email


def _tracked_subject(subject: str, notification_id: str) -> str:
    token = f"[{TRACKING_PREFIX}:{notification_id}]"
    if token in subject:
        return subject
    return f"{subject} {token}"


def _tracked_body(body: str, notification_id: str, strategy_note: str | None) -> str:
    footer = [
        "",
        "---",
        f"notify_me_id: {notification_id}",
        "请直接回复这封邮件；系统会用上面的 notify_me_id 识别你的回复。",
    ]
    if strategy_note:
        footer.append(f"策略说明: {strategy_note}")
    return body.rstrip() + "\n" + "\n".join(footer)


def _reply_search_queries(notification_id: str) -> list[str]:
    token = f"{TRACKING_PREFIX}:{notification_id}"
    return [
        f'"{token}"',
        f'subject:"[{token}]"',
        f'"notify_me_id: {notification_id}"',
    ]


def build_reply_catch_plan(args: dict[str, Any]) -> dict[str, Any]:
    notification_id = _require_string(args, "notification_id")
    from_email = _optional_string(args, "from_email") or _recipient_email(args)
    newer_than = _optional_string(args, "newer_than") or "7d"
    token = f"{TRACKING_PREFIX}:{notification_id}"

    queries = [
        f'from:{from_email} "{token}" newer_than:{newer_than}',
        f'from:{from_email} subject:"[{token}]" newer_than:{newer_than}',
        f'from:{from_email} "notify_me_id: {notification_id}" newer_than:{newer_than}',
    ]

    return {
        "notification_id": notification_id,
        "gmail_plugin": "@gmail",
        "search_tool": "mcp__codex_apps__gmail._search_email_ids",
        "read_tool": "mcp__codex_apps__gmail._read_email",
        "queries": queries,
        "handle_tool": "notify_me_handle_email_reply",
        "jsonl_manual_review_instruction": JSONL_MANUAL_REVIEW_INSTRUCTION,
        "host_instruction": (
            "Search Gmail with these queries. If one or more messages match, read the latest "
            "matching message and pass the user's reply text to `notify_me_handle_email_reply`. "
            f"{JSONL_MANUAL_REVIEW_INSTRUCTION}"
        ),
    }


def _normalize_reply_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip()).lower()


def _contains_keyword(text: str, keywords: tuple[str, ...]) -> str | None:
    normalized = _normalize_reply_text(text)
    for keyword in keywords:
        if keyword.lower() in normalized:
            return keyword
    return None


def classify_reply_strategy(args: dict[str, Any]) -> dict[str, Any]:
    notification_id = _require_string(args, "notification_id")
    reply_text = _require_string(args, "reply_text")

    matched_keyword = _contains_keyword(reply_text, DONE_KEYWORDS)
    decision = "done" if matched_keyword else "unknown"
    recommended_agent_action = "Treat the user as having completed the requested operation."

    if matched_keyword is None:
        matched_keyword = _contains_keyword(reply_text, REJECT_KEYWORDS)
        if matched_keyword is not None:
            decision = "rejected"
            recommended_agent_action = "Stop the pending task and do not perform the gated action."

    if matched_keyword is None:
        matched_keyword = _contains_keyword(reply_text, APPROVE_KEYWORDS)
        if matched_keyword is not None:
            decision = "approved"
            recommended_agent_action = "Continue the pending task that was waiting for confirmation."

    if matched_keyword is None:
        recommended_agent_action = (
            "Ask the agent to inspect the reply content and choose the next step; "
            "no built-in keyword strategy matched."
        )

    custom_strategy = args.get("strategy")
    if custom_strategy is not None and not isinstance(custom_strategy, str):
        raise ToolError("`strategy` must be a string when provided.")

    return {
        "notification_id": notification_id,
        "decision": decision,
        "matched_keyword": matched_keyword,
        "reply_text": reply_text,
        "strategy": custom_strategy,
        "recommended_agent_action": recommended_agent_action,
    }
