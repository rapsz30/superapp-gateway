"""Pilihan profil (huruf) harus benar-benar menyaring kursus."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from src.domain.preferences import duration_matches, normalize_preferences
from src.domain.services.rag import RAGService


def test_answer_letters_become_search_values():
    got = normalize_preferences({"content-duration": "B", "payment-preference": ["a"], "x": "C"})
    assert got == {"content-duration": "medium", "payment-preference": "paid", "x": "C"}
    assert normalize_preferences({"content-duration": "D", "payment-preference": "free"}) == {
        "content-duration": "any",
        "payment-preference": "free",
    }
    assert normalize_preferences({"content-duration": "entah"}) == {"content-duration": "any"}


@pytest.mark.parametrize(
    ("preference", "inside", "outside"),
    [("short", [0.5, 1.9], [2, 30]), ("medium", [2, 6], [1.5, 6.5]), ("long", [6.5, 60], [2, 6])],
)
def test_duration_follows_option_text(preference, inside, outside):
    assert all(duration_matches(preference, hours) for hours in inside)
    assert not any(duration_matches(preference, hours) for hours in outside)


def test_keyword_does_not_match_inside_another_word():
    service = RAGService(MagicMock())
    assert not service._keyword_in_text("java", "the complete javascript course")
    assert not service._keyword_in_text("api", "rapid prototyping")
    assert service._keyword_in_text("java", "java programming for beginners")
    assert service._keyword_in_text("api", "designing rest apis")
    assert service._keyword_in_text("node", "learn nodejs and node.js")
    assert service._keyword_in_text("c++", "modern c++ basics")
    assert service._keyword_in_text("data visualization", "data visualization with tableau")


@pytest.mark.parametrize("role", ["backend-engineer", "data-analyst"])
@pytest.mark.parametrize("duration", ["A", "B", "C", "D"])
@pytest.mark.parametrize("payment", ["A", "B", "C"])
def test_every_choice_finds_foundation_courses_in_the_catalog(role, duration, payment):
    """Setiap kombinasi jawaban menghasilkan kursus dasar, tanpa daftar cadangan."""
    service = RAGService(MagicMock())
    signals = normalize_preferences({"content-duration": duration, "payment-preference": payment})
    policy = {"force_foundation": True, "foundation_priority": True, "difficulty_pref": "beginner"}
    query = service._build_query(role, signals, foundation_first=True)
    matches = service._retrieve_courses(query, role, 5, [], signals, readiness_policy=policy)

    assert len(matches) == 5
    wanted = signals["content-duration"]
    assert all(duration_matches(wanted, m.metadata["duration_hours"]) for m in matches)
