"""Send Telegram notifications and collect provider updates."""

from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .common import (
    ToolError,
    _button_list,
    _new_notification_id,
    _optional_bool,
    _optional_string,
    _require_string,
)
from .config import _telegram_chat_id, _telegram_token
from .replies import classify_reply_strategy


def _telegram_api_call(
    token: str,
    method: str,
    payload: dict[str, Any] | None = None,
    *,
    timeout_seconds: float = 20,
) -> dict[str, Any]:
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"

    request = Request(url, data=data, headers=headers, method="POST" if payload is not None else "GET")
    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            raw = response.read().decode("utf-8")
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise ToolError(f"Telegram API HTTP {exc.code}: {body}") from exc
    except URLError as exc:
        raise ToolError(f"Telegram API connection failed: {exc}") from exc

    try:
        result = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ToolError(f"Telegram API returned non-JSON response: {raw[:200]}") from exc

    if not result.get("ok"):
        raise ToolError(f"Telegram API error: {result}")
    return result


def _telegram_inline_keyboard(buttons: list[str]) -> dict[str, Any]:
    rows: list[list[dict[str, str]]] = []
    for button in buttons:
        rows.append([{"text": button, "callback_data": button}])
    return {"inline_keyboard": rows}


def send_telegram_notification(args: dict[str, Any]) -> dict[str, Any]:
    token = _telegram_token(args)
    chat_id = _telegram_chat_id(args)
    text = _require_string(args, "message")
    notification_id = _optional_string(args, "notification_id") or _new_notification_id()
    buttons = args.get("buttons")
    include_tracking = _optional_bool(args, "include_tracking", True)

    payload: dict[str, Any] = {
        "chat_id": chat_id,
        "text": text,
    }

    if include_tracking:
        payload["text"] = f"{text.rstrip()}\n\nnotify_me_id: {notification_id}"

    if buttons is not None:
        payload["reply_markup"] = _telegram_inline_keyboard(_button_list({"buttons": buttons}))

    parse_mode = _optional_string(args, "parse_mode")
    if parse_mode is not None:
        payload["parse_mode"] = parse_mode

    result = _telegram_api_call(token, "sendMessage", payload)
    message = result["result"]

    return {
        "notification_id": notification_id,
        "provider": "telegram",
        "chat_id": str(chat_id),
        "message_id": message.get("message_id"),
        "date": message.get("date"),
        "text": message.get("text"),
        "has_buttons": buttons is not None,
        "raw_result": message,
    }


def get_telegram_updates(args: dict[str, Any]) -> dict[str, Any]:
    token = _telegram_token(args)
    payload: dict[str, Any] = {}

    offset = args.get("offset")
    if offset is not None:
        if not isinstance(offset, int):
            raise ToolError("`offset` must be an integer when provided.")
        payload["offset"] = offset

    limit = args.get("limit", 10)
    if not isinstance(limit, int) or limit < 1 or limit > 100:
        raise ToolError("`limit` must be an integer between 1 and 100.")
    payload["limit"] = limit

    timeout = args.get("timeout", 0)
    if not isinstance(timeout, int) or timeout < 0 or timeout > 50:
        raise ToolError("`timeout` must be an integer between 0 and 50.")
    payload["timeout"] = timeout

    result = _telegram_api_call(token, "getUpdates", payload, timeout_seconds=timeout + 10)
    updates = result["result"]
    next_offset = None
    if updates:
        next_offset = max(update["update_id"] for update in updates) + 1

    return {
        "provider": "telegram",
        "updates": updates,
        "next_offset": next_offset,
        "count": len(updates),
    }


def handle_telegram_callback(args: dict[str, Any]) -> dict[str, Any]:
    """Classify a callback and optionally acknowledge it through Telegram."""
    callback_data = _require_string(args, "callback_data")
    notification_id = _optional_string(args, "notification_id")
    strategy_args = {
        "notification_id": notification_id or "telegram-callback",
        "reply_text": callback_data,
        "strategy": _optional_string(args, "strategy"),
    }
    result = classify_reply_strategy(strategy_args)
    result["provider"] = "telegram"
    result["callback_data"] = callback_data
    result["callback_answered"] = False
    result["acknowledged"] = False

    callback_query_id = _optional_string(args, "callback_query_id")
    chat_id = args.get("chat_id")
    if chat_id is not None and (isinstance(chat_id, bool) or not isinstance(chat_id, (str, int))):
        raise ToolError("`chat_id` must be a string or integer when provided.")

    # Both identifiers come from one callback update; requiring the pair prevents
    # a silent half-acknowledgement that still leaves the user uncertain.
    if (callback_query_id is None) != (chat_id is None):
        raise ToolError("`callback_query_id` and `chat_id` must be provided together.")

    if callback_query_id is not None:
        ack_message = _optional_string(args, "ack_message")
        if ack_message is None:
            ack_message = {
                "approved": "已收到你的确认。",
                "rejected": "已收到你的拒绝。",
                "done": "已收到，已记录为完成。",
            }.get(result["decision"], "已收到你的反馈。")

        token = _telegram_token(args)
        _telegram_api_call(
            token,
            "answerCallbackQuery",
            {
                "callback_query_id": callback_query_id,
                "text": ack_message,
                "show_alert": False,
            },
        )
        ack = _telegram_api_call(
            token,
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": ack_message,
            },
        )
        result["callback_answered"] = True
        result["acknowledged"] = True
        result["ack_message"] = ack_message
        result["ack_message_id"] = ack["result"].get("message_id")

    return result
