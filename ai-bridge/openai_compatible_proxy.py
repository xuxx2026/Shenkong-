#!/usr/bin/env python3
"""Local OpenAI-compatible gateway for MateEngineX-Custom (Python standard library only).

Bridges any OpenAI-compatible upstream (Doubao Ark, OpenAI GPT, DeepSeek, Ollama,
WorkBuddy-compatible endpoints) to the standard /v1/chat/completions + /v1/models
protocol, with SSE streaming passthrough. Binds to 127.0.0.1 by default and never
writes API keys to disk or logs.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

CONFIG: dict[str, Any] = {}


def load_config(config_path: Path | None, preset: str | None) -> dict[str, Any]:
    cfg: dict[str, Any] = {}
    if config_path and config_path.is_file():
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
    if preset:
        providers = cfg.get("providers", {})
        if preset not in providers:
            raise SystemExit(f"Preset '{preset}' not found in {config_path}")
        selected = dict(providers[preset])
        key_env = selected.get("upstream_key_env") or ""
        if not selected.get("upstream_key") and key_env:
            selected["upstream_key"] = os.environ.get(key_env, "")
        selected.setdefault("label", preset)
        cfg["upstream_base"] = selected.get("upstream_base", "")
        cfg["upstream_key"] = selected.get("upstream_key", "")
        cfg["upstream_model"] = selected.get("upstream_model", "")
    proxy = cfg.get("proxy", {})
    cfg.setdefault("host", proxy.get("host", "127.0.0.1"))
    cfg.setdefault("port", proxy.get("port", 17890))
    cfg.setdefault("timeout", proxy.get("request_timeout_seconds", 120))
    return cfg


def upstream_headers(api_key: str) -> dict[str, str]:
    headers = {"Content-Type": "application/json; charset=utf-8", "Accept": "text/event-stream, application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def forward(url: str, api_key: str, payload: dict[str, Any] | None, timeout: int) -> urllib.request.urlopen:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=upstream_headers(api_key), method="POST" if data else "GET")
    return urllib.request.urlopen(req, timeout=timeout)


class Handler(BaseHTTPRequestHandler):
    server_version = "ShenkongOpenAIProxy/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write("[proxy] %s - %s\n" % (self.address_string(), fmt % args))

    def _send_json(self, status: int, obj: dict[str, Any]) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0].rstrip("/")
        if path in ("/health", ""):
            self._send_json(200, {
                "status": "ok",
                "service": "shenkong-openai-compatible-proxy",
                "upstream_base": CONFIG.get("upstream_base", ""),
                "upstream_model": CONFIG.get("upstream_model", ""),
                "has_api_key": bool(CONFIG.get("upstream_key")),
            })
            return
        if path == "/v1/models":
            base = CONFIG.get("upstream_base", "").rstrip("/")
            model = CONFIG.get("upstream_model") or "default"
            try:
                with forward(base + "/models", CONFIG.get("upstream_key", ""), None, int(CONFIG.get("timeout", 120))) as resp:
                    raw = resp.read()
                    self.send_response(resp.status)
                    self.send_header("Content-Type", resp.headers.get("Content-Type", "application/json"))
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                return
            except (urllib.error.URLError, OSError) as exc:
                # Graceful offline fallback so desktop pets that probe /v1/models still work.
                self._send_json(200, {
                    "object": "list",
                    "data": [{"id": model, "object": "model", "owned_by": "shenkong-proxy"}],
                    "_upstream_error": str(exc),
                })
                return
        self._send_json(404, {"error": {"message": f"Unknown endpoint: {path}", "type": "invalid_request_error"}})

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0].rstrip("/")
        if path != "/v1/chat/completions":
            self._send_json(404, {"error": {"message": f"Unknown endpoint: {path}", "type": "invalid_request_error"}})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        except (ValueError, UnicodeDecodeError) as exc:
            self._send_json(400, {"error": {"message": f"Invalid JSON body: {exc}", "type": "invalid_request_error"}})
            return

        upstream_model = CONFIG.get("upstream_model")
        if upstream_model and CONFIG.get("force_model", True):
            payload["model"] = upstream_model
        elif "model" not in payload and upstream_model:
            payload["model"] = upstream_model

        base = CONFIG.get("upstream_base", "").rstrip("/")
        if not base:
            self._send_json(500, {"error": {"message": "upstream_base is not configured", "type": "server_error"}})
            return
        url = base + "/chat/completions"

        try:
            with forward(url, CONFIG.get("upstream_key", ""), payload, int(CONFIG.get("timeout", 120))) as resp:
                ctype = resp.headers.get("Content-Type", "application/json")
                self.send_response(resp.status)
                self.send_header("Content-Type", ctype)
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Access-Control-Allow-Origin", "*")
                if "text/event-stream" in ctype:
                    self.send_header("X-Accel-Buffering", "no")
                    self.end_headers()
                    while True:
                        chunk = resp.readline()
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        self.wfile.flush()
                else:
                    body = resp.read()
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            self._send_json(exc.code, {"error": {"message": detail[:1000], "type": "upstream_http_error"}})
        except (urllib.error.URLError, OSError) as exc:
            self._send_json(502, {"error": {"message": f"Upstream unreachable: {exc}", "type": "upstream_error"}})


def main() -> int:
    parser = argparse.ArgumentParser(description="Local OpenAI-compatible proxy for Shenkong- desktop pet")
    parser.add_argument("--config", default=None, help="Path to local.json (see configs/providers.example.json)")
    parser.add_argument("--preset", default=None, help="Provider key in config, e.g. doubao_ark / openai_gpt / workbuddy")
    parser.add_argument("--upstream-base", default=None, help="Upstream OpenAI-compatible base URL")
    parser.add_argument("--upstream-key", default=None, help="Upstream API key (prefer env var or local.json)")
    parser.add_argument("--upstream-model", default=None, help="Model / endpoint ID to force")
    parser.add_argument("--keep-client-model", action="store_true", help="Do not override client's model field")
    parser.add_argument("--host", default=None, help="Bind host (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="Bind port (default 17890)")
    parser.add_argument("--timeout", type=int, default=None, help="Upstream timeout in seconds")
    args = parser.parse_args()

    global CONFIG
    CONFIG = load_config(Path(args.config) if args.config else None, args.preset)
    for key in ("upstream_base", "upstream_key", "upstream_model", "host", "port", "timeout"):
        val = getattr(args, key)
        if val is not None:
            CONFIG[key] = val
    CONFIG["force_model"] = not args.keep_client_model
    if not CONFIG.get("upstream_base"):
        parser.error("Missing --upstream-base (or configure it in --config)")

    host = str(CONFIG["host"])
    port = int(CONFIG["port"])
    print(f"[proxy] listening on http://{host}:{port}/v1 -> {CONFIG['upstream_base']}", flush=True)
    try:
        ThreadingHTTPServer((host, port), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\n[proxy] stopped", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
