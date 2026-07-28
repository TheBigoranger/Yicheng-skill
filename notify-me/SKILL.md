---
name: notify-me
description: Send notifications and collect user feedback through the local notify_me MCP server. Use when Codex needs to show a desktop confirmation dialog, prepare a tracked Gmail notification, send or poll Telegram notifications, catch a reply, or classify an approval response.
---

# Notify Me

Use the `mcp__notify_me` tools for notification workflows. Prefer the least expansive
channel that satisfies the request. Do not claim an email or Telegram message was
delivered unless the corresponding host or provider tool confirms success.

## Configuration

Keep personal routing data in `notify_me.local.json`; this file is ignored by Git.
Copy `notify_me.local.example.json` when creating a new local configuration.

```json
{
  "email": {
    "recipient": "you@example.com"
  },
  "telegram": {
    "bot_token": "YOUR_BOT_TOKEN",
    "chat_id": "YOUR_CHAT_ID"
  }
}
```

Use `NOTIFY_ME_CONFIG_PATH` to select a different config file. For Telegram calls,
resolve credentials in this order: explicit tool argument, environment variable,
then local config. Use `NOTIFY_ME_TELEGRAM_BOT_TOKEN` and
`NOTIFY_ME_TELEGRAM_CHAT_ID` for environment overrides.

## Tool interfaces

### `notify_me`

Show a local desktop dialog and wait for feedback.

- Required: `message`
- Optional: `title`, `detail`, `buttons`, `default_button`, `timeout_seconds`,
  `width`, `allow_input`, `input_label`, `input_placeholder`
- Returns: selected `button`, `button_index`, optional `input_text`, and
  `timed_out`/`closed` state

### `notify_me_email_to_ethan`

Prepare a tracked Gmail request for `email.recipient`. Treat the historic tool name
as an interface identifier; it does not define the recipient. This tool does not
send mail itself.

- Required: `subject`, `body`
- Optional: `notification_id`, `strategy`, `cc`, `bcc`, `attachment_files`,
  `reply_message_id`
- Returns: Gmail `payload`, notification id, reply-search queries, and host
  instructions
- Send only by passing the returned payload to the Gmail send tool after the user
  authorizes delivery

### `notify_me_prompt_then_email_to_ethan`

Show the desktop prompt, then prepare a tracked Gmail request containing the
feedback.

- Required: `message`
- Optional: all desktop prompt fields plus `subject` and `body_prefix`
- Returns: the Gmail request together with `desktop_feedback`

### `notify_me_reply_catch_plan`

Build the Gmail search/read plan for a tracked notification.

- Required: `notification_id`
- Optional: `from_email` (defaults to `email.recipient`), `newer_than`
- Returns: ordered Gmail queries and the reply-handling instruction

### `notify_me_telegram_send`

Send a Telegram message, optionally with inline feedback buttons.

- Required: `message`
- Optional: `buttons`, `notification_id`, `bot_token`, `chat_id`,
  `include_tracking`, `parse_mode`
- Returns: provider message metadata and the notification id

### `notify_me_telegram_updates`

Poll Telegram `getUpdates`.

- Optional: `bot_token`, `offset`, `limit`, `timeout`
- Returns: updates, count, and `next_offset`
- For an inline-button update, pass `callback_query.data`,
  `callback_query.id`, and `callback_query.message.chat.id` to
  `notify_me_telegram_handle_callback`
- Reuse `next_offset` on the next poll so the same callback is not handled twice

### `notify_me_telegram_handle_callback`

Classify an inline button callback and, when the callback identifiers are supplied,
acknowledge the click through Telegram.

- Required: `callback_data`
- Optional: `notification_id`, `strategy`, `callback_query_id`, `chat_id`,
  `ack_message`, `bot_token`
- Provide `callback_query_id` and `chat_id` together to make Telegram stop the
  button spinner and send a visible acknowledgement in the chat
- If `ack_message` is omitted, approval defaults to `已收到你的确认。`; rejection,
  completion, and unknown feedback receive corresponding default text
- Returns: approval decision, matched keyword, recommended agent action,
  `callback_answered`, `acknowledged`, and the acknowledgement message id
- Omitting both callback identifiers preserves classification-only behavior and
  does not call Telegram

### `notify_me_handle_email_reply`

Classify a reply to a tracked email.

- Required: `notification_id`, `reply_text`
- Optional: `strategy`
- Returns: `approved`, `rejected`, `done`, or `unknown`, plus the recommended
  agent action
