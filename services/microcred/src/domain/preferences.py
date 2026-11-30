"""Pilihan durasi dan biaya kursus dari pertanyaan profil."""

from __future__ import annotations

# Jawaban tersimpan sebagai huruf pilihan (lihat opsi soal di reference_data.py).
_CHOICES = {
    "content-duration": {"a": "short", "b": "medium", "c": "long", "d": "any"},
    "payment-preference": {"a": "paid", "b": "free", "c": "any"},
}


def normalize_preferences(signals: dict) -> dict:
    """Ubah huruf pilihan menjadi nilai yang dipakai pencarian; jawaban tak dikenal menjadi "any"."""
    result = dict(signals)
    for key, choices in _CHOICES.items():
        if key not in result:
            continue
        value = result[key]
        if isinstance(value, list):
            value = value[0] if value else "any"
        text = str(value).strip().lower()
        result[key] = choices.get(text, text if text in choices.values() else "any")
    return result


def duration_matches(preference: str, hours: float) -> bool:
    """Batasnya sama dengan teks pilihan yang dilihat mahasiswa: <2 jam, 2-6 jam, >6 jam."""
    if preference == "short":
        return hours < 2
    if preference == "medium":
        return 2 <= hours <= 6
    if preference == "long":
        return hours > 6
    return True
