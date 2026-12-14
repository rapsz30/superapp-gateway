"""Mock OpenAI-compatible LLM server for simultaneous fault-injection testing."""
from __future__ import annotations

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

LOCK = threading.Lock()
STATE = {
    "mode": os.getenv("MOCK_INITIAL_MODE", "ok"),
    "delay_sec": float(os.getenv("MOCK_TIMEOUT_SEC", "130")),
}


def _pick_ok_content(messages: list[dict]) -> str:
    joined = " ".join(str(m.get("content", "")) for m in messages).lower()
    if "rekomendasi_semester_depan" in joined or "evaluasi_nilai" in joined or "panduan akademik" in joined:
        return json.dumps({
            "ringkasan": "Mock ringkasan pemulihan layanan matkul.",
            "evaluasi_nilai": [],
            "rekomendasi_semester_depan": [],
        })
    if "rubric dimensions" in joined or "essay evaluator" in joined:
        return json.dumps({
            "scores": {"relevance": 80, "depth": 80, "clarity": 80, "completeness": 80, "technical": 80},
            "total_score": 80,
            "explanation": "Mock recovery essay evaluation.",
        })
    return json.dumps({
        "rekomendasi": [
            {
                "judul": "Mock Judul Pemulihan Sistem Berbasis AI",
                "deskripsi": "Deskripsi mock untuk verifikasi pemulihan layanan judul.",
                "keywords": ["machine learning"],
            }
        ]
    })


class MockLLMHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args) -> None:
        return

    def _send(self, code: int, body: bytes, content_type: str = "application/json") -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            with LOCK:
                payload = json.dumps({"status": "ok", **STATE}).encode("utf-8")
            self._send(200, payload)
            return
        if parsed.path == "/_control":
            qs = parse_qs(parsed.query)
            with LOCK:
                if "mode" in qs and qs["mode"]:
                    STATE["mode"] = qs["mode"][0]
                if "delay_sec" in qs and qs["delay_sec"]:
                    STATE["delay_sec"] = float(qs["delay_sec"][0])
                payload = json.dumps({"ok": True, **STATE}).encode("utf-8")
            self._send(200, payload)
            return
        self._send(404, b'{"error":"not found"}')

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or "0")
        raw_req = self.rfile.read(length) if length > 0 else b""
        parsed = urlparse(self.path)

        if parsed.path == "/_control":
            try:
                cfg = json.loads(raw_req.decode("utf-8") or "{}")
            except Exception:
                cfg = {}
            with LOCK:
                if "mode" in cfg:
                    STATE["mode"] = str(cfg["mode"])
                if "delay_sec" in cfg:
                    STATE["delay_sec"] = float(cfg["delay_sec"])
                payload = json.dumps({"ok": True, **STATE}).encode("utf-8")
            self._send(200, payload)
            return

        if not parsed.path.endswith("/chat/completions"):
            self._send(404, b'{"error":{"message":"unknown endpoint"}}')
            return

        with LOCK:
            mode = STATE["mode"]
            delay_sec = STATE["delay_sec"]

        if mode == "timeout":
            time.sleep(delay_sec)
            self._send(504, b'{"error":{"message":"mock upstream timeout"}}')
            return

        if mode == "http_429":
            self._send(
                429,
                json.dumps({"error": {"message": "Mock rate limit exceeded (fault test)", "type": "rate_limit_error"}}).encode("utf-8"),
            )
            return

        if mode == "http_500":
            self._send(
                500,
                json.dumps({"error": {"message": "Mock internal server error (fault test)", "type": "server_error"}}).encode("utf-8"),
            )
            return

        if mode == "invalid_json":
            self._send(200, b"NOT_VALID_JSON{{{", content_type="application/json")
            return

        if mode == "empty":
            self._send(200, b"", content_type="application/json")
            return

        # Default: ok
        try:
            req_json = json.loads(raw_req.decode("utf-8") or "{}")
        except Exception:
            req_json = {}
        messages = req_json.get("messages") or []
        model = str(req_json.get("model") or "mock-llm")
        content = _pick_ok_content(messages)
        resp = {
            "id": "chatcmpl-mock-001",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
        }
        self._send(200, json.dumps(resp).encode("utf-8"))


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), MockLLMHandler)
    print(f"mock-llm listening on 0.0.0.0:{port}", flush=True)
    server.serve_forever()
