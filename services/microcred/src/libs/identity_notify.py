"""Beri tahu identity bahwa asesmen selesai, agar dosen pembimbing akademik mendapat email."""

from __future__ import annotations

import asyncio

import httpx
import structlog
from src.core.config import get_settings

logger = structlog.get_logger(__name__)

RETRY_DELAYS = (0.0, 5.0, 20.0)


async def notify_assessment_completed(
    *,
    assessment_id: str,
    owner_id: str,
    track: str,
    percentage: float,
    transport: httpx.AsyncBaseTransport | None = None,
) -> bool:
    """Tidak pernah melempar galat: hasil mahasiswa tidak boleh gagal karena pemberitahuan."""
    settings = get_settings()
    if not (settings.identity_url and settings.internal_token):
        return False
    url = settings.identity_url.rstrip("/") + "/internal/microcred/asesmen"
    body = {
        "id_asesmen": assessment_id,
        "akun_id": owner_id,
        "jalur": track,
        "skor_total": max(0.0, min(100.0, float(percentage))),
    }
    error = ""
    for delay in RETRY_DELAYS:
        await asyncio.sleep(delay)
        try:
            async with httpx.AsyncClient(timeout=10.0, transport=transport) as client:
                response = await client.post(
                    url, json=body, headers={"X-Internal-Token": settings.internal_token}
                )
            if response.status_code < 300:
                return True
            error = f"HTTP {response.status_code}"
            if response.status_code < 500:
                break  # permintaan ditolak; mengulang tidak mengubah hasil
        except httpx.HTTPError as exc:
            error = type(exc).__name__
    await logger.awarning("identity_notify_failed", assessment_id=assessment_id, error=error)
    return False
