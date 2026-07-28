from __future__ import annotations

import json
import os
import re
import sys
import textwrap
import time
import traceback
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4


SERVER_NAME = "notify_me"
SERVER_VERSION = "0.3.2"
ETHAN_EMAIL = "ethanxuyicheng@gmail.com"
DEFAULT_BUTTONS = ["我同意", "我确认", "我操作好了", "我不同意"]
TRACKING_PREFIX = "notify_me"
TELEGRAM_TOKEN_ENV = "NOTIFY_ME_TELEGRAM_BOT_TOKEN"
TELEGRAM_CHAT_ID_ENV = "NOTIFY_ME_TELEGRAM_CHAT_ID"
CONFIG_PATH_ENV = "NOTIFY_ME_CONFIG_PATH"
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "notify_me.local.json"
JSONL_MANUAL_REVIEW_INSTRUCTION = (
    "As the final step, manually review every JSONL record that the Python program "
    "added or modified. Verify that the Python output is correct. If any record is "
    "wrong, read the relevant email through the host Gmail connector and overwrite "
    "the JSONL record with the agent-level email reading result."
)

APPROVE_KEYWORDS = ("我同意", "同意", "确认", "可以", "继续", "允许", "approve", "yes", "ok", "proceed")
DONE_KEYWORDS = ("我操作好了", "操作好了", "好了", "完成", "已完成", "done", "finished", "complete")
REJECT_KEYWORDS = ("我不同意", "不同意", "拒绝", "不可以", "停止", "取消", "reject", "no", "stop", "cancel")


class ToolError(Exception):
    """Error that should be returned as a tool result rather than a JSON-RPC crash."""


@dataclass
class JsonRpcError:
    code: int
    message: str
    data: Any | None = None


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _write_message(message: dict[str, Any]) -> None:
    sys.stdout.buffer.write((_json_dumps(message) + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def _response(request_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error_response(request_id: Any, error: JsonRpcError) -> dict[str, Any]:
    body: dict[str, Any] = {"code": error.code, "message": error.message}
    if error.data is not None:
        body["data"] = error.data
    return {"jsonrpc": "2.0", "id": request_id, "error": body}


def _tool_result(payload: dict[str, Any], *, is_error: bool = False) -> dict[str, Any]:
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


def _config_path(args: dict[str, Any] | None = None) -> Path:
    explicit_path = _optional_string(args or {}, "config_path")
    raw_path = explicit_path or os.environ.get(CONFIG_PATH_ENV)
    if raw_path:
        return Path(raw_path).expanduser()
    return DEFAULT_CONFIG_PATH


def _load_local_config(args: dict[str, Any] | None = None) -> dict[str, Any]:
    path = _config_path(args)
    if not path.exists():
        return {}
    if not path.is_file():
        raise ToolError(f"Config path is not a file: {path}")

    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except json.JSONDecodeError as exc:
        raise ToolError(f"Config file is not valid JSON: {path}: {exc}") from exc
    except OSError as exc:
        raise ToolError(f"Could not read config file: {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ToolError(f"Config file must contain a JSON object: {path}")
    return data


def _config_get(config: dict[str, Any], dotted_key: str) -> str | None:
    current: Any = config
    for part in dotted_key.split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    if isinstance(current, str) and current.strip():
        return current.strip()
    return None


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
    from_email = _optional_string(args, "from_email") or ETHAN_EMAIL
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


def _telegram_token(args: dict[str, Any]) -> str:
    config = _load_local_config(args)
    token = (
        _optional_string(args, "bot_token")
        or os.environ.get(TELEGRAM_TOKEN_ENV)
        or _config_get(config, "telegram.bot_token")
    )
    if not token:
        raise ToolError(
            "Telegram bot token is required. Pass `bot_token`, set "
            f"`{TELEGRAM_TOKEN_ENV}`, or add `telegram.bot_token` to `{_config_path(args)}`."
        )
    return token


def _telegram_chat_id(args: dict[str, Any]) -> str:
    config = _load_local_config(args)
    chat_id = (
        _optional_string(args, "chat_id")
        or os.environ.get(TELEGRAM_CHAT_ID_ENV)
        or _config_get(config, "telegram.chat_id")
    )
    if not chat_id:
        raise ToolError(
            "Telegram chat id is required. Pass `chat_id`, set "
            f"`{TELEGRAM_CHAT_ID_ENV}`, or add `telegram.chat_id` to `{_config_path(args)}`."
        )
    return chat_id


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
    return result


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


def show_desktop_feedback_prompt(args: dict[str, Any]) -> dict[str, Any]:
    title = args.get("title", "桌面确认")
    if not isinstance(title, str) or not title.strip():
        raise ToolError("`title` must be a non-empty string.")
    title = title.strip()

    message = _require_string(args, "message")
    detail = _optional_string(args, "detail")
    buttons = _button_list(args)
    timeout_seconds = _timeout_seconds(args)
    default_button = args.get("default_button")
    if default_button is not None and default_button not in buttons:
        raise ToolError("`default_button` must match one of the provided buttons.")

    allow_input = _optional_bool(args, "allow_input", True)
    input_label = args.get("input_label", "补充说明（可选）")
    if not isinstance(input_label, str) or not input_label.strip():
        raise ToolError("`input_label` must be a non-empty string when provided.")
    input_label = input_label.strip()
    input_placeholder = _optional_string(args, "input_placeholder")

    width = args.get("width", 560)
    if not isinstance(width, int) or width < 320 or width > 1600:
        raise ToolError("`width` must be an integer between 320 and 1600.")

    try:
        import tkinter as tk
        from tkinter import ttk
    except Exception as exc:  # pragma: no cover - depends on local Python build
        raise ToolError(f"tkinter is not available in this Python environment: {exc}") from exc

    started_at = time.time()
    root = tk.Tk()
    root.title(title)
    root.resizable(True, True)
    root.attributes("-topmost", True)
    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)

    state: dict[str, Any] = {
        "button": None,
        "button_index": None,
        "input_text": None,
        "timed_out": False,
        "closed": False,
    }

    input_widget: Any | None = None

    def _read_input_text() -> str | None:
        if input_widget is None:
            return None
        text = input_widget.get("1.0", "end-1c").strip()
        if not text:
            return None
        if input_placeholder and text == input_placeholder:
            return None
        return text

    def finish(button: str | None, *, timed_out: bool = False, closed: bool = False) -> None:
        state["button"] = button
        state["button_index"] = buttons.index(button) if button in buttons else None
        state["input_text"] = _read_input_text()
        state["timed_out"] = timed_out
        state["closed"] = closed
        root.quit()

    outer_frame = ttk.Frame(root, padding=(18, 16, 18, 14))
    outer_frame.grid(row=0, column=0, sticky="nsew")
    outer_frame.columnconfigure(0, weight=1)
    outer_frame.rowconfigure(0, weight=1)

    canvas = tk.Canvas(outer_frame, highlightthickness=0, borderwidth=0)
    scrollbar = ttk.Scrollbar(outer_frame, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.grid(row=0, column=0, sticky="nsew")
    scrollbar.grid(row=0, column=1, sticky="ns")

    frame = ttk.Frame(canvas)
    frame.columnconfigure(0, weight=1)
    canvas_window = canvas.create_window((0, 0), window=frame, anchor="nw")

    wrap_labels: list[Any] = []

    def _update_scroll_region(_event: Any | None = None) -> None:
        canvas.configure(scrollregion=canvas.bbox("all"))

    def _resize_content(event: Any) -> None:
        content_width = max(280, event.width)
        canvas.itemconfigure(canvas_window, width=content_width)
        wraplength = max(260, content_width - 4)
        for label in wrap_labels:
            label.configure(wraplength=wraplength)

    def _scroll_content(event: Any) -> None:
        if canvas.bbox("all") is not None:
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    frame.bind("<Configure>", _update_scroll_region)
    canvas.bind("<Configure>", _resize_content)
    canvas.bind_all("<MouseWheel>", _scroll_content)

    message_label = ttk.Label(
        frame,
        text=message,
        wraplength=width - 36,
        justify="left",
    )
    message_label.grid(row=0, column=0, sticky="ew")
    wrap_labels.append(message_label)

    next_row = 1
    if detail:
        detail_label = ttk.Label(
            frame,
            text=detail,
            wraplength=width - 36,
            justify="left",
            foreground="#555555",
        )
        detail_label.grid(row=next_row, column=0, sticky="ew", pady=(10, 0))
        wrap_labels.append(detail_label)
        next_row += 1

    if allow_input:
        input_label_widget = ttk.Label(frame, text=input_label, justify="left")
        input_label_widget.grid(row=next_row, column=0, sticky="w", pady=(12, 4))
        next_row += 1

        input_frame = ttk.Frame(frame)
        input_frame.grid(row=next_row, column=0, sticky="ew", pady=(0, 0))
        input_frame.columnconfigure(0, weight=1)
        next_row += 1

        input_widget = tk.Text(
            input_frame,
            height=3,
            wrap="word",
            relief="solid",
            borderwidth=1,
            font=("Segoe UI", 10),
        )
        input_widget.grid(row=0, column=0, sticky="ew")
        if input_placeholder:
            input_widget.insert("1.0", input_placeholder)
            input_widget.config(foreground="#888888")

            def _clear_placeholder(_event: Any) -> None:
                if input_widget.get("1.0", "end-1c") == input_placeholder:
                    input_widget.delete("1.0", "end")
                    input_widget.config(foreground="#000000")

            def _restore_placeholder(_event: Any) -> None:
                if not input_widget.get("1.0", "end-1c").strip():
                    input_widget.insert("1.0", input_placeholder)
                    input_widget.config(foreground="#888888")

            input_widget.bind("<FocusIn>", _clear_placeholder)
            input_widget.bind("<FocusOut>", _restore_placeholder)

    button_frame = ttk.Frame(outer_frame)
    button_frame.grid(row=1, column=0, columnspan=2, sticky="e", pady=(16, 0))

    button_widgets: list[Any] = []
    for index, button in enumerate(buttons):
        widget = ttk.Button(button_frame, text=button, command=lambda choice=button: finish(choice))
        widget.grid(row=0, column=index, padx=(8 if index else 0, 0))
        button_widgets.append(widget)

    default_widget = button_widgets[buttons.index(default_button)] if default_button else button_widgets[0]

    def _submit_default(_event: Any | None = None) -> None:
        default_widget.invoke()

    if input_widget is not None:
        input_widget.bind("<Control-Return>", _submit_default)

    default_widget.focus_set()

    root.protocol("WM_DELETE_WINDOW", lambda: finish(None, closed=True))

    if timeout_seconds is not None:
        root.after(int(timeout_seconds * 1000), lambda: finish(None, timed_out=True))

    root.update_idletasks()
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    max_window_width = max(320, min(int(screen_width * 0.92), 1600))
    max_window_height = max(240, int(screen_height * 0.88))
    window_width = min(max(width, root.winfo_reqwidth()), max_window_width)
    window_height = min(root.winfo_reqheight(), max_window_height)
    x = int((screen_width - window_width) / 2)
    y = int((screen_height - window_height) / 2)
    root.geometry(f"{window_width}x{window_height}+{max(x, 0)}+{max(y, 0)}")
    root.minsize(320, 240)
    root.deiconify()
    root.lift()
    root.focus_force()
    root.bell()

    try:
        root.mainloop()
    finally:
        canvas.unbind_all("<MouseWheel>")
        root.destroy()

    elapsed_seconds = round(time.time() - started_at, 3)
    return {
        "button": state["button"],
        "button_index": state["button_index"],
        "input_text": state["input_text"],
        "buttons": buttons,
        "allow_input": allow_input,
        "timed_out": state["timed_out"],
        "closed": state["closed"],
        "elapsed_seconds": elapsed_seconds,
    }


def build_gmail_send_request(args: dict[str, Any]) -> dict[str, Any]:
    subject = _require_string(args, "subject")
    body = _require_string(args, "body")
    notification_id = _optional_string(args, "notification_id") or _new_notification_id()
    strategy_note = _optional_string(args, "strategy")

    payload: dict[str, Any] = {
        "to": ETHAN_EMAIL,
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
        "recipient": ETHAN_EMAIL,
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
            "Prepare a tracked Gmail-plugin send request to ethanxuyicheng@gmail.com. "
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
            "Gmail-plugin send request with the selected feedback for ethanxuyicheng@gmail.com."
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
                "from_email": {"type": "string", "default": ETHAN_EMAIL},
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
            "Classify Telegram inline button callback data using notify_me's approval strategy."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "callback_data": {"type": "string"},
                "notification_id": {"type": "string"},
                "strategy": {"type": "string"},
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


def _handle_request(message: dict[str, Any]) -> dict[str, Any] | None:
    request_id = message.get("id")
    method = message.get("method")
    params = message.get("params") or {}

    if request_id is None:
        return None
    if not isinstance(params, dict):
        return _error_response(request_id, JsonRpcError(-32602, "`params` must be an object."))

    try:
        if method == "initialize":
            protocol_version = params.get("protocolVersion", "2024-11-05")
            return _response(
                request_id,
                {
                    "protocolVersion": protocol_version,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                },
            )
        if method == "ping":
            return _response(request_id, {})
        if method == "tools/list":
            return _response(request_id, {"tools": TOOLS})
        if method == "tools/call":
            return _response(request_id, _handle_tool_call(params))
        if method == "resources/list":
            return _response(request_id, {"resources": []})
        if method == "prompts/list":
            return _response(request_id, {"prompts": []})
    except ToolError as exc:
        return _response(request_id, _tool_result({"error": str(exc)}, is_error=True))
    except Exception as exc:  # pragma: no cover - defensive server boundary
        return _response(
            request_id,
            _tool_result(
                {
                    "error": str(exc),
                    "traceback": traceback.format_exc(),
                },
                is_error=True,
            ),
        )

    return _error_response(request_id, JsonRpcError(-32601, f"Method not found: {method}"))


def serve() -> None:
    for raw_bytes in sys.stdin.buffer:
        raw_line = raw_bytes.decode("utf-8").strip()
        if not raw_line:
            continue
        try:
            message = json.loads(raw_line)
        except json.JSONDecodeError as exc:
            _write_message(_error_response(None, JsonRpcError(-32700, "Parse error", str(exc))))
            continue

        if not isinstance(message, dict):
            _write_message(_error_response(None, JsonRpcError(-32600, "Invalid request")))
            continue

        response = _handle_request(message)
        if response is not None:
            _write_message(response)


def main() -> None:
    serve()


if __name__ == "__main__":
    main()
