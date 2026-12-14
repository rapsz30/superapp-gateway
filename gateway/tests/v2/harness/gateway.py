"""Klien gateway: registrasi/login mendapat JWT, kirim permintaan, ukur latensi.

Endpoint dan payload diambil dari gateway/tests/perf/common.js (register/login) dan nginx.conf.
Token tidak pernah dicetak atau disimpan.
"""
from __future__ import annotations

import json
import random
import re
import time
import urllib.error
import urllib.request

GATEWAY = "http://127.0.0.1:8080"
_SECRET_PATTERNS = [
    (re.compile(r"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]*"), "<jwt>"),
    (re.compile(r"(?i)bearer\s+[A-Za-z0-9_\-\.]+"), "Bearer <redacted>"),
    (re.compile(r"sk-[A-Za-z0-9_\-]{10,}"), "<api-key>"),
    (re.compile(r"gsk_[A-Za-z0-9]{10,}"), "<api-key>"),
]


def mask(text: str, limit: int = 2000) -> str:
    for pat, repl in _SECRET_PATTERNS:
        text = pat.sub(repl, text)
    return text if len(text) <= limit else text[:limit] + "...<dipotong>"


class Response:
    def __init__(self, status: int, body: str, latency_ms: float, error: str | None):
        self.status = status          # 0 = tidak ada respons HTTP (jaringan/timeout)
        self.body = body
        self.latency_ms = latency_ms
        self.error = error

    def json(self):
        return json.loads(self.body)


class GatewayClient:
    def __init__(self, base: str = GATEWAY, timeout: float = 120.0):
        self.base = base
        self.timeout = timeout
        self._token: str | None = None
        self._email: str | None = None
        self._password = "Uji12345!"
        self.token_obtained_at: float = 0.0
        self.token_ttl: float = 3600.0
        self.login_events: list[dict] = []

    def request(self, method: str, path: str, payload=None, auth: bool = True) -> Response:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if auth and self._token:
            req.add_header("Authorization", f"Bearer {self._token}")
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                body = r.read().decode("utf-8", errors="replace")
                return Response(r.status, body, (time.perf_counter() - t0) * 1000, None)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            return Response(e.code, body, (time.perf_counter() - t0) * 1000, None)
        except Exception as e:  # noqa: BLE001  (timeout, koneksi ditolak, dll.)
            return Response(0, "", (time.perf_counter() - t0) * 1000, f"{type(e).__name__}: {mask(str(e), 300)}")

    def register_and_login(self) -> None:
        """Akun uji baru (payload sama dengan perf/common.js), lalu login. Gagal -> RuntimeError."""
        rnd = random.randint(10_000_000, 99_999_999)
        self._email = f"uji-contract-{int(time.time())}-{rnd}@example.com"
        reg = self.request("POST", "/api/micro-cred/auth/register", {
            "email": self._email, "password": self._password, "full_name": "Mahasiswa Uji Kontrak",
            "nim": str(rnd), "faculty": "Fakultas Teknologi Industri", "study_program": "Informatika",
        }, auth=False)
        if reg.status != 201:
            raise RuntimeError(f"registrasi gagal: HTTP {reg.status} {mask(reg.body, 200)} {reg.error or ''}")
        self._login()

    def _login(self) -> None:
        r = self.request("POST", "/api/micro-cred/auth/login",
                         {"email": self._email, "password": self._password}, auth=False)
        if r.status != 200:
            raise RuntimeError(f"login gagal: HTTP {r.status} {mask(r.body, 200)} {r.error or ''}")
        tokens = r.json()["tokens"]
        self._token = tokens["access_token"]
        self.token_ttl = float(tokens.get("expires_in") or 3600)
        self.token_obtained_at = time.time()
        self.login_events.append({"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "latency_ms": round(r.latency_ms, 1)})

    def ensure_fresh_token(self, margin: float = 300.0) -> bool:
        """Login ulang terjadwal sebelum token kedaluwarsa (bukan retry permintaan). True bila refresh terjadi."""
        if time.time() - self.token_obtained_at >= self.token_ttl - margin:
            self._login()
            return True
        return False
