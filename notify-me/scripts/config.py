"""Load per-user routing data and resolve notification credentials."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .common import ToolError, _optional_string


CONFIG_PATH_ENV = "NOTIFY_ME_CONFIG_PATH"
TELEGRAM_TOKEN_ENV = "NOTIFY_ME_TELEGRAM_BOT_TOKEN"
TELEGRAM_CHAT_ID_ENV = "NOTIFY_ME_TELEGRAM_CHAT_ID"
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "notify_me.local.json"


def _config_path(args: dict[str, Any] | None = None) -> Path:
    """Resolve the per-user config without embedding personal data in source."""
    explicit = _optional_string(args or {}, "config_path")
    raw_path = explicit or os.environ.get(CONFIG_PATH_ENV)
    return Path(raw_path).expanduser() if raw_path else DEFAULT_CONFIG_PATH


def _load_local_config(args: dict[str, Any] | None = None) -> dict[str, Any]:
    """Load the ignored local JSON config and report actionable format errors."""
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
    """Read a trimmed string from a nested configuration key."""
    current: Any = config
    for part in dotted_key.split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    if isinstance(current, str) and current.strip():
        return current.strip()
    return None


def _recipient_email(args: dict[str, Any] | None = None) -> str:
    """Return the configured email recipient or fail without a hidden default."""
    recipient = _config_get(_load_local_config(args), "email.recipient")
    if not recipient:
        raise ToolError(
            f"Email recipient is required at `email.recipient` in `{_config_path(args)}`."
        )
    return recipient


def _telegram_token(args: dict[str, Any]) -> str:
    """Resolve the Telegram token from arguments, environment, then local config."""
    token = (
        _optional_string(args, "bot_token")
        or os.environ.get(TELEGRAM_TOKEN_ENV)
        or _config_get(_load_local_config(args), "telegram.bot_token")
    )
    if not token:
        raise ToolError(
            "Telegram bot token is required. Pass `bot_token`, set "
            f"`{TELEGRAM_TOKEN_ENV}`, or add `telegram.bot_token` to `{_config_path(args)}`."
        )
    return token


def _telegram_chat_id(args: dict[str, Any]) -> str:
    """Resolve the Telegram chat id from arguments, environment, then local config."""
    chat_id = (
        _optional_string(args, "chat_id")
        or os.environ.get(TELEGRAM_CHAT_ID_ENV)
        or _config_get(_load_local_config(args), "telegram.chat_id")
    )
    if not chat_id:
        raise ToolError(
            "Telegram chat id is required. Pass `chat_id`, set "
            f"`{TELEGRAM_CHAT_ID_ENV}`, or add `telegram.chat_id` to `{_config_path(args)}`."
        )
    return chat_id
