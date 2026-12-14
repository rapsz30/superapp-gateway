"""Aturan 6 RULES.md: hentikan uji bila error rate > 30% pada 10 percobaan berturut-turut atau muncul error kuota."""
from __future__ import annotations

from collections import deque

QUOTA_MARKERS = ("insufficient_quota", "quota", "billing", "exceeded your current", "rate_limit", "rate limit")


class AbortMonitor:
    def __init__(self, window: int = 10, max_error_rate: float = 0.30):
        self.window = window
        self.max_error_rate = max_error_rate
        self.recent: deque[bool] = deque(maxlen=window)

    def check(self, is_error: bool, status: int, body: str) -> str | None:
        """Kembalikan alasan berhenti, atau None. Error = tidak ada respons HTTP atau status != 200."""
        low = (body or "").lower()
        if status == 429 or any(m in low for m in QUOTA_MARKERS):
            return f"error kuota/rate limit terdeteksi (HTTP {status})"
        self.recent.append(is_error)
        if len(self.recent) == self.window:
            rate = sum(self.recent) / self.window
            if rate > self.max_error_rate:
                return f"error rate {rate:.0%} > {self.max_error_rate:.0%} pada {self.window} percobaan berturut-turut"
        return None
