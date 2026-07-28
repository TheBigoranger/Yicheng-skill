"""Serve notify_me over the line-delimited JSON-RPC stdio transport."""

from __future__ import annotations

import json
import sys
import traceback
from dataclasses import dataclass
from typing import Any

from .common import ToolError, _tool_result
from .tools import TOOLS, _handle_tool_call


SERVER_NAME = "notify_me"
SERVER_VERSION = "0.3.2"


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
