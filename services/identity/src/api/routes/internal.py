"""Endpoint internal untuk gateway. Tidak boleh terjangkau dari luar.

Dilindungi dua lapis: NGINX menjawab 404 untuk /api/identity/internal/*, dan setiap
permintaan wajib membawa X-Internal-Token yang sama dengan INTERNAL_TOKEN.
"""

from __future__ import annotations

import hmac
import uuid

from fastapi import APIRouter, Header
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from src.api.deps import DB
from src.api.errors import tidak_ditemukan
from src.core.config import get_settings
from src.domain.panduan_berlaku import panduan_berlaku
from src.domain.prodi_terbuka import adalah_prodi_terbuka
from src.models import Akun, AsesmenMicrocred, KeanggotaanProdi, Orang, Pengajuan, Prodi

router = APIRouter(prefix="/internal", tags=["internal"], include_in_schema=False)


@router.get("/akun/{akun_id}/versi-token")
def versi_token(akun_id: uuid.UUID, db: DB, x_internal_token: str = Header("")) -> dict:
    """Dipakai verifier gateway untuk mematikan token akun yang ditangguhkan atau berganti sandi."""
    rahasia = get_settings().internal_token
    # Tanpa INTERNAL_TOKEN endpoint dianggap tidak ada. compare_digest mencegah tebakan lewat waktu respons.
    if not rahasia or not hmac.compare_digest(x_internal_token.encode(), rahasia.encode()):
        raise tidak_ditemukan("Halaman")
    akun = db.get(Akun, akun_id)
    if akun is None:
        raise tidak_ditemukan("Akun")
    return {"versi_token": akun.versi_token, "status": akun.status}


def _periksa_token(token: str) -> None:
    rahasia = get_settings().internal_token
    if not rahasia or not hmac.compare_digest(token.encode(), rahasia.encode()):
        raise tidak_ditemukan("Halaman")


@router.get("/pengajuan/{pengajuan_id}/konteks")
def konteks_pengajuan(pengajuan_id: uuid.UUID, db: DB, x_internal_token: str = Header("")) -> dict:
    """Dipakai layanan matkul saat langkah ekstraksi: prodi, NIM akun, dan panduan AKTIF prodi itu.

    Versi panduan yang dikembalikan di sini adalah versi yang dipakai untuk seluruh proses (matkul
    menyimpannya bersama KHS), sehingga dicatat pada pengajuan.
    """
    _periksa_token(x_internal_token)
    p = db.get(Pengajuan, pengajuan_id)
    if p is None:
        raise tidak_ditemukan("Pengajuan")
    prodi = db.get(Prodi, p.prodi_id)
    mhs = db.get(Orang, p.mahasiswa_id)
    panduan = panduan_berlaku(db, p.prodi_id, p.mahasiswa_id)
    if prodi is None or panduan is None or not panduan.teks:
        raise tidak_ditemukan("Panduan aktif")
    if p.status == "diajukan" and (p.panduan_id != panduan.id):
        p.panduan_id, p.panduan_versi = panduan.id, panduan.versi
        db.commit()
    return {
        "mahasiswa": {"nim": mhs.nim if mhs else None},
        "prodi": {
            "id": str(prodi.id),
            "kode": prodi.kode,
            "nama": prodi.nama,
            "maks_sks_semester": prodi.maks_sks_semester,
            "terbuka": adalah_prodi_terbuka(db, prodi.id),
        },
        "panduan": {
            "id": str(panduan.id),
            "versi": panduan.versi,
            "teks": panduan.teks,
            "pribadi": panduan.pemilik_id is not None,
        },
    }


class AsesmenSelesaiIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id_asesmen: str = Field(min_length=1, max_length=64)
    akun_id: uuid.UUID
    jalur: str = Field(min_length=1, max_length=128)
    skor_total: float = Field(ge=0, le=100)


@router.post("/microcred/asesmen", status_code=202)
def asesmen_selesai(body: AsesmenSelesaiIn, db: DB, x_internal_token: str = Header("")) -> dict:
    """Dipanggil Micro-cred setelah asesmen selesai. Aman diulang: satu asesmen dicatat sekali."""
    _periksa_token(x_internal_token)
    akun = db.get(Akun, body.akun_id)
    mahasiswa = akun is not None and db.scalar(
        select(KeanggotaanProdi.id).where(
            KeanggotaanProdi.orang_id == akun.orang_id, KeanggotaanProdi.selesai.is_(None)
        )
    )
    if not mahasiswa:  # mis. admin yang mencoba asesmen
        return {"dicatat": False}
    db.execute(
        insert(AsesmenMicrocred)
        .values(id_asesmen=body.id_asesmen, mahasiswa_id=akun.orang_id, jalur=body.jalur, skor_total=body.skor_total)
        .on_conflict_do_nothing(index_elements=["id_asesmen"])
    )
    db.commit()
    return {"dicatat": True}
