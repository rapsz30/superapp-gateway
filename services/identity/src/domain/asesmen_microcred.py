"""Kirim asesmen Micro-Credential yang selesai ke AlurKerja, yang mengirim email ke dosen pembimbing akademik.

Dikirim dari antrean di latar belakang, sehingga AlurKerja yang sedang tersendat hanya menunda pemberitahuan.
"""

from __future__ import annotations

import logging
import threading

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.core.config import get_settings
from src.db import get_sessionmaker
from src.integrations import alurkerja
from src.integrations.alurkerja import AlurKerjaGalat
from src.models import Akun, AsesmenMicrocred, Bimbingan, KeanggotaanProdi, Orang, Prodi

log = logging.getLogger("identity.asesmen_microcred")

MAKS_PERCOBAAN = 100
MAKS_PER_PUTARAN = 20


def _klien():
    kunci = get_settings().alurkerja_process_key_microcred
    return alurkerja.dapatkan_klien(kunci) if kunci else None


def _variabel(db: Session, a: AsesmenMicrocred) -> dict | str:
    """Variabel proses, atau alasan asesmen ini tidak perlu diberitahukan."""
    email_dpa = db.scalar(
        select(Akun.email)
        .join(Bimbingan, Bimbingan.dosen_id == Akun.orang_id)
        .where(Bimbingan.mahasiswa_id == a.mahasiswa_id, Bimbingan.selesai.is_(None))
    )
    if not email_dpa:
        return "Mahasiswa belum memiliki dosen pembimbing akademik yang punya akun."
    mhs = db.get(Orang, a.mahasiswa_id)
    prodi = db.scalar(
        select(Prodi.nama)
        .join(KeanggotaanProdi, KeanggotaanProdi.prodi_id == Prodi.id)
        .where(KeanggotaanProdi.orang_id == a.mahasiswa_id, KeanggotaanProdi.selesai.is_(None))
    )
    return {
        "nama_mahasiswa": mhs.nama_lengkap if mhs else "",
        "id_asesmen": a.id_asesmen,
        "dosen_pa": email_dpa.strip().lower(),
        "nim_mahasiswa": (mhs.nim if mhs else None) or "",
        "prodi": prodi or "",
        "jalur": a.jalur,
        "skor_total": round(float(a.skor_total), 1),
    }


def kirim_antrean(db: Session) -> int:
    """Kirim asesmen yang masih antre. Mengembalikan jumlah yang terkirim."""
    klien = _klien()
    if klien is None:
        return 0
    terkirim = 0
    ids = db.scalars(
        select(AsesmenMicrocred.id)
        .where(AsesmenMicrocred.status == "antre", AsesmenMicrocred.percobaan < MAKS_PERCOBAAN)
        .order_by(AsesmenMicrocred.dibuat)
        .limit(MAKS_PER_PUTARAN)
    ).all()
    for pid in ids:
        # Kunci baris agar dua proses identity tidak mengirim asesmen yang sama.
        a = db.scalar(
            select(AsesmenMicrocred)
            .where(AsesmenMicrocred.id == pid, AsesmenMicrocred.status == "antre")
            .with_for_update(skip_locked=True)
        )
        if a is None:
            continue
        variabel = _variabel(db, a)
        if isinstance(variabel, str):
            a.status, a.keterangan = "dilewati", variabel
            db.commit()
            continue
        a.percobaan += 1
        try:
            # Permintaan sebelumnya bisa saja berhasil walau jawabannya tidak sampai (AlurKerja lambat).
            instans = klien.cari_instans(a.id_asesmen) or klien.mulai(business_key=a.id_asesmen, variabel=variabel)
        except AlurKerjaGalat as exc:
            a.keterangan = str(exc)[:300]
            db.commit()
            log.warning("Asesmen %s belum terkirim ke AlurKerja: %s", a.id_asesmen, exc)
            break  # AlurKerja sedang bermasalah; sisanya dicoba pada putaran berikutnya
        a.status, a.alurkerja_instance_id, a.keterangan = "terkirim", instans, None
        db.commit()
        terkirim += 1
    return terkirim


def _putaran(jeda: float, berhenti: threading.Event) -> None:
    while not berhenti.wait(jeda):
        try:
            with get_sessionmaker()() as db:
                kirim_antrean(db)
        except Exception:  # putaran berikutnya tetap berjalan
            log.exception("Putaran pengiriman asesmen Micro-Credential gagal.")


def mulai_latar() -> threading.Event | None:
    """Jalankan pengiriman berkala. None bila proses AlurKerja-nya belum dikonfigurasi."""
    if _klien() is None:
        return None
    berhenti = threading.Event()
    jeda = max(10, get_settings().microcred_kirim_detik)
    threading.Thread(target=_putaran, args=(jeda, berhenti), daemon=True, name="asesmen-microcred").start()
    log.info("Pemberitahuan asesmen Micro-Credential aktif tiap %s detik.", jeda)
    return berhenti
