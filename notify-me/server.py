"""Compatibility exports and executable entry point for notify_me."""

from __future__ import annotations

from scripts.common import ToolError
from scripts.desktop import show_desktop_feedback_prompt
from scripts.email import build_gmail_send_request, prompt_then_gmail_request
from scripts.protocol import _handle_request, main, serve
from scripts.replies import build_reply_catch_plan, classify_reply_strategy
from scripts.telegram import (
    get_telegram_updates,
    handle_telegram_callback,
    send_telegram_notification,
)
from scripts.tools import TOOLS


if __name__ == "__main__":
    main()
