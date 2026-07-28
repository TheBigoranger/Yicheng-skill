---
name: notify-me
description: Send notifications and collect user feedback through the local notify_me MCP server. Use when Codex needs to show a desktop confirmation dialog, send or poll Telegram notifications, prepare a tracked email notification, catch a reply, or classify an approval response.
---

# Notify Me

Use the `mcp__notify_me` tools for notification workflows.

- Use `notify_me` for a local desktop prompt and return the selected button plus optional typed feedback.
- Use `notify_me_telegram_send` and `notify_me_telegram_updates` for Telegram delivery and replies.
- Use `notify_me_email_to_ethan` to prepare tracked email metadata. Send the resulting message only through the Gmail tool when the user authorizes sending.
- Use `notify_me_reply_catch_plan` to build the Gmail lookup plan for a tracked notification.
- Use `notify_me_handle_email_reply` or `notify_me_telegram_handle_callback` to classify a received response.

Prefer the least expansive channel that satisfies the request. Do not claim an email or Telegram message was delivered unless the corresponding tool confirms success.
