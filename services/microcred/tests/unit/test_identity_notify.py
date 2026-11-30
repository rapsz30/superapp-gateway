"""Pemberitahuan asesmen selesai ke identity."""

from __future__ import annotations

import json

import httpx
import pytest
from src.core.config import get_settings
from src.libs import identity_notify

KWARGS = {"assessment_id": "a-1", "owner_id": "akun-1", "track": "Data Analyst", "percentage": 65.9}


@pytest.fixture(autouse=True)
def _configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "identity_url", "http://identity")
    monkeypatch.setattr(get_settings(), "internal_token", "rahasia")
    monkeypatch.setattr(identity_notify, "RETRY_DELAYS", (0.0, 0.0, 0.0))


def transport(statuses: list[int], seen: list[httpx.Request]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(statuses[min(len(seen), len(statuses)) - 1], json={})

    return httpx.MockTransport(handler)


async def test_sends_summary_with_internal_token() -> None:
    seen: list[httpx.Request] = []
    assert await identity_notify.notify_assessment_completed(**KWARGS, transport=transport([202], seen))
    assert str(seen[0].url) == "http://identity/internal/microcred/asesmen"
    assert seen[0].headers["X-Internal-Token"] == "rahasia"
    assert json.loads(seen[0].content) == {
        "id_asesmen": "a-1", "akun_id": "akun-1", "jalur": "Data Analyst", "skor_total": 65.9,
    }


@pytest.mark.parametrize(("statuses", "calls", "ok"), [([503, 202], 2, True), ([500], 3, False), ([404], 1, False)])
async def test_retries_only_server_errors(statuses: list[int], calls: int, ok: bool) -> None:
    seen: list[httpx.Request] = []
    result = await identity_notify.notify_assessment_completed(**KWARGS, transport=transport(statuses, seen))
    assert result is ok and len(seen) == calls


async def test_disabled_without_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "internal_token", "")
    seen: list[httpx.Request] = []
    assert not await identity_notify.notify_assessment_completed(**KWARGS, transport=transport([202], seen))
    assert seen == []
