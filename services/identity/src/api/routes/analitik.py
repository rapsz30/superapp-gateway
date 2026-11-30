"""Dashboard kaprodi: cerminan dashboard Analytics AlurKerja (susunan dan angka diambil saat diminta).

Tiap tab halaman Analitik membaca satu dashboard di Studio.
"""

from __future__ import annotations

import logging
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter
from sqlalchemy import func, select

from src.api.deps import DB, Saya
from src.api.errors import dilarang, galat
from src.core.config import get_settings
from src.integrations import laporan
from src.integrations.laporan import LaporanGalat
from src.models import Prodi

router = APIRouter(tags=["analitik"])
log = logging.getLogger("identity.analitik")

MAKS_BARIS = 200
# Hanya pengaturan tampilan yang diteruskan. SQL pertanyaan tidak pernah dikirim ke browser.
KONFIGURASI = ("title", "header", "value_column", "x_axis", "y_axis", "colors", "legend")
# Pertanyaan yang bisa disaring memuat parameter ini; nilai SEMUA berarti tanpa saringan (khusus superadmin).
PARAMETER_PRODI = "{{prodi}}"
SEMUA = "*"


def _cakupan_prodi(db: DB, saya: Saya, diminta: uuid.UUID | None) -> tuple[Prodi | None, list[Prodi]]:
    """Prodi yang ditampilkan (None = semua) dan pilihannya, ditentukan dari hak akses akun, bukan dari browser."""
    kueri = select(Prodi).order_by(Prodi.nama)
    if not saya.superadmin:
        kueri = kueri.where(Prodi.id.in_(saya.cakupan.kaprodi_ids))
    pilihan = list(db.scalars(kueri))
    if diminta is None:
        terpilih = None if saya.superadmin else next(iter(pilihan), None)
    else:
        terpilih = next((p for p in pilihan if p.id == diminta), None)
        if terpilih is None:
            raise dilarang("Anda tidak mengelola program studi tersebut.")
    if terpilih is None:
        if not saya.superadmin:
            raise dilarang("Dashboard hanya untuk kaprodi.")
        return None, pilihan
    # Data proses di AlurKerja hanya menyimpan nama prodi, jadi nama kembar tidak bisa dipisahkan.
    kembar = db.scalar(select(func.count()).select_from(Prodi).where(Prodi.nama == terpilih.nama))
    if kembar > 1 or terpilih.nama == SEMUA:
        raise galat(409, f"Analitik {terpilih.nama} belum dapat dipisahkan karena nama prodinya tidak unik.")
    return terpilih, pilihan


def _kartu(
    klien: laporan.LaporanKlien, butir: dict[str, Any], pertanyaan: dict[Any, dict], prodi: str
) -> dict[str, Any]:
    q = pertanyaan.get(butir.get("question_id"))
    kartu: dict[str, Any] = {
        "id": str(butir.get("i") or butir.get("question_id")),
        "x": butir.get("x") or 0,
        "y": butir.get("y") or 0,
        "w": butir.get("w") or 6,
        "h": butir.get("h") or 4,
        "judul": (q or {}).get("title") or "",
        "jenis": (q or {}).get("visualization_type") or butir.get("type") or "",
        "konfigurasi": {k: v for k, v in ((q or {}).get("chart_config") or {}).items() if k in KONFIGURASI},
        "baris": [],
        "galat": None,
    }
    if q is None:
        kartu["galat"] = "Jenis kartu ini belum didukung di web. Buka di AlurKerja."
        return kartu
    bisa_disaring = PARAMETER_PRODI in str(q.get("query") or "")
    if prodi != SEMUA and not bisa_disaring:
        # Tutup rapat: pertanyaan tanpa saringan tidak boleh memperlihatkan data prodi lain.
        kartu["galat"] = "Kartu ini belum mendukung tampilan per program studi."
        return kartu
    try:
        kartu["baris"] = klien.hasil(q["id"], prodi if bisa_disaring else None)[:MAKS_BARIS]
    except LaporanGalat as exc:
        log.warning("Kartu analitik %s gagal: %s", q.get("id"), exc)
        kartu["galat"] = "Data kartu ini belum dapat dimuat."
    return kartu


@router.get("/analitik/dashboard")
def dashboard(
    saya: Saya,
    db: DB,
    tab: Literal["ringkasan", "matkul", "judul"] = "ringkasan",
    prodi_id: uuid.UUID | None = None,
) -> dict:
    """Rekap tanpa identitas mahasiswa, untuk kaprodi dan superadmin.

    Bila ALURKERJA_ANALITIK_PER_PRODI aktif, kaprodi hanya melihat prodinya; selain itu rekap seluruh prodi.
    """
    if not (saya.superadmin or saya.cakupan.kaprodi_ids):
        raise dilarang("Dashboard hanya untuk kaprodi.")
    per_prodi = get_settings().alurkerja_analitik_per_prodi
    terpilih, pilihan = _cakupan_prodi(db, saya, prodi_id) if per_prodi else (None, [])
    saringan = terpilih.nama if terpilih else SEMUA
    klien = laporan.dapatkan_laporan()
    dashboard_id = getattr(get_settings(), f"alurkerja_dashboard_{tab}")
    if klien is None or not dashboard_id:
        raise galat(503, "Dashboard AlurKerja belum dikonfigurasi.")
    try:
        d = klien.dashboard(dashboard_id)
    except LaporanGalat as exc:
        log.error("Dashboard AlurKerja gagal dimuat: %s", exc)
        raise galat(502, "Dashboard belum dapat dimuat dari AlurKerja. Coba lagi beberapa saat lagi.") from None

    pertanyaan = {q["id"]: q for q in d.get("questions") or []}
    butir = sorted(d.get("dashboard_items") or [], key=lambda b: (b.get("y") or 0, b.get("x") or 0))
    with ThreadPoolExecutor(max_workers=4) as pool:
        kartu = list(pool.map(lambda b: _kartu(klien, b, pertanyaan, saringan), butir))
    return {
        "judul": d.get("name") or "Dashboard",
        "deskripsi": d.get("description") or "",
        "diambil_pada": datetime.now(UTC).isoformat(),
        "kartu": kartu,
        "prodi": {"id": str(terpilih.id), "nama": terpilih.nama} if terpilih else None,
        "pilihan_prodi": [{"id": str(p.id), "nama": p.nama} for p in pilihan],
        "boleh_semua": per_prodi and saya.superadmin,
    }
