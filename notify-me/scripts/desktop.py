"""Render the local Tk desktop feedback dialog."""

from __future__ import annotations

import time
from typing import Any

from .common import (
    ToolError,
    _button_list,
    _optional_bool,
    _optional_string,
    _require_string,
    _timeout_seconds,
)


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
