"""Pemberitahuan email lewat BPMN: variabel proses, proses yang tertahan di langkah email, dan asesmen Micro-Credential."""

import httpx
import pytest
from sqlalchemy import select

from src.domain import asesmen_microcred
from src.integrations import alurkerja
from src.integrations.alurkerja import AlurKerjaKlien
from src.models import Akun, AsesmenMicrocred
from tests import test_judul, test_pengajuan
from tests.conftest import INTERNAL_TOKEN
from tests.test_hak_akses import siapkan_dunia

# Fixture dari berkas uji lain; nama modulnya dipisah agar kedua tiruan Camunda tidak bertabrakan.
matkul_palsu = test_pengajuan.matkul_palsu
siap = test_pengajuan.siap
dunia = test_judul.dunia


# ---------------------------------------------------------------- rencana studi
@pytest.fixture
def camunda_matkul(monkeypatch):
    c = test_pengajuan.Camunda()
    klien = AlurKerjaKlien(
        "https://alurkerja.test", "svc", "p", "perencanaan-studi-superapp", tenant_id="tenant-1",
        http=httpx.Client(transport=httpx.MockTransport(c.handler)),
    )
    monkeypatch.setattr(alurkerja, "dapatkan_klien", lambda: klien)
    return c


def test_email_mahasiswa_dikirim_saat_proses_rencana_dimulai(client, siap, camunda_matkul):
    assert test_pengajuan.ajukan(client, siap).status_code == 201
    v = camunda_matkul.proses["inst-1"]["vars"]
    assert v["email_mahasiswa"] == "mhs@k.ac.id" and v["nama_mahasiswa"] == "Mahasiswa Satu"


@pytest.mark.parametrize("aktif", [[], ["Task_KirimRencana"]])
def test_rencana_disetujui_walau_email_belum_terkirim(client, siap, camunda_matkul, aktif):
    pid = test_pengajuan.ajukan(client, siap).json()["id"]
    camunda_matkul.worker_ekstraksi("inst-1")
    camunda_matkul.worker_rekomendasi("inst-1")
    proses = camunda_matkul.proses["inst-1"]
    proses["vars"].update(keputusan="setuju", catatan_dosen="Bagus")
    proses.update(aktif=aktif, insiden="SMTP gagal")  # proses masih ACTIVE di langkah email

    d = test_pengajuan.ambil(client, siap, pid)
    assert d["status"] == "disetujui" and d["tahap"] == "selesai"
    assert d["catatan_dpa"] == "Bagus" and d["pesan_galat"] is None


def test_insiden_email_tidak_dianggap_galat_pengajuan():
    def handler(req):
        path = req.url.path.removeprefix("/engine-rest")
        if path.startswith("/history/process-instance/"):
            return httpx.Response(200, json={"state": "ACTIVE"})
        if path == "/incident":
            return httpx.Response(200, json=insiden)
        return httpx.Response(200, json=[])

    klien = AlurKerjaKlien("https://a.test", "u", "p", "x", http=httpx.Client(transport=httpx.MockTransport(handler)))
    for aktivitas in ("Notif_Tinjau_Mulai", "Task_KirimRencana", "Boundary_2Hari"):
        insiden = [{"activityId": aktivitas, "incidentMessage": "SMTP"}]
        assert klien.snapshot("i").galat is None, aktivitas
    insiden = [{"activityId": "Notif_Tinjau_Mulai", "incidentMessage": "SMTP"},
               {"activityId": "Task_Rekom", "incidentMessage": "AI gagal"}]
    assert klien.snapshot("i").galat == "AI gagal"


# ---------------------------------------------------------------- judul
@pytest.fixture
def camunda_judul(monkeypatch):
    c = test_judul.Camunda()
    monkeypatch.setattr(alurkerja, "dapatkan_klien", lambda kunci="": AlurKerjaKlien(
        "https://alurkerja.test", "svc", "p", kunci or "x", tenant_id="t1",
        http=httpx.Client(transport=httpx.MockTransport(c.handler)),
    ))
    return c


def test_judul_membawa_email_dan_disetujui_saat_email_berjalan(client, dunia, camunda_judul):
    assert test_judul.tunjuk(client, dunia).status_code == 200
    pid = test_judul.ajukan(client, dunia).json()["id"]
    proses = camunda_judul.proses["j-1"]
    assert proses["vars"]["email_mahasiswa"] == "mhs@k.ac.id" and proses["vars"]["nama_mahasiswa"] == "Mahasiswa Satu"
    proses["vars"]["keputusan"] = "setuju"
    proses["aktif"] = "Notif_JudulDisetujui"

    d = client.get(f"/pengajuan-judul/{pid}", headers=dunia["h_mhs"]).json()
    assert d["status"] == "disetujui" and d["tahap"] == "selesai"


# ---------------------------------------------------------------- asesmen Micro-Credential
class AlurKerjaPalsu:
    def __init__(self):
        self.mulai_dipanggil, self.ada, self.mati = [], {}, False

    def cari_instans(self, kunci):
        if self.mati:
            raise alurkerja.AlurKerjaGalat("mati")
        return self.ada.get(kunci)

    def mulai(self, *, business_key, variabel):
        self.mulai_dipanggil.append(variabel)
        return f"m-{len(self.mulai_dipanggil)}"


@pytest.fixture
def mikro(client, db, admin, kampus, monkeypatch):
    d = siapkan_dunia(client, db, admin, kampus)
    d["klien"] = AlurKerjaPalsu()
    monkeypatch.setattr(asesmen_microcred, "_klien", lambda: d["klien"])
    return d


def akun(db, email):
    return str(db.scalar(select(Akun.id).where(Akun.email == email)))


def lapor(client, db, email="mhs@k.ac.id", id_asesmen="a-1", token=INTERNAL_TOKEN):
    return client.post(
        "/internal/microcred/asesmen",
        json={"id_asesmen": id_asesmen, "akun_id": akun(db, email), "jalur": "Data Analyst", "skor_total": 65.94},
        headers={"X-Internal-Token": token},
    )


def baris(db):
    db.expire_all()
    return db.scalars(select(AsesmenMicrocred)).all()


def test_asesmen_butuh_token_dan_dicatat_sekali(client, db, mikro):
    assert lapor(client, db, token="salah").status_code == 404
    assert lapor(client, db).json() == {"dicatat": True}
    assert lapor(client, db).status_code == 202
    assert len(baris(db)) == 1


def test_asesmen_bukan_mahasiswa_tidak_dicatat(client, db, mikro):
    assert lapor(client, db, email="dosen@k.ac.id").json() == {"dicatat": False}
    assert baris(db) == []


def test_asesmen_dikirim_ke_dosen_pa(client, db, mikro):
    lapor(client, db)
    assert asesmen_microcred.kirim_antrean(db) == 1
    [v] = mikro["klien"].mulai_dipanggil
    assert v["dosen_pa"] == "dosen@k.ac.id" and v["nim_mahasiswa"] == "20110001"
    assert v["jalur"] == "Data Analyst" and v["skor_total"] == 65.9 and v["prodi"] == "Informatika"
    assert v["nama_mahasiswa"] == "Mahasiswa Satu"
    [a] = baris(db)
    assert a.status == "terkirim" and a.alurkerja_instance_id == "m-1"
    assert asesmen_microcred.kirim_antrean(db) == 0  # tidak dikirim dua kali


def test_asesmen_menunggu_saat_alurkerja_mati_dan_tidak_menggandakan(client, db, mikro):
    lapor(client, db)
    mikro["klien"].mati = True
    assert asesmen_microcred.kirim_antrean(db) == 0
    [a] = baris(db)
    assert a.status == "antre" and a.percobaan == 1 and a.keterangan == "mati"

    # Proses ternyata sudah terbuat pada percobaan sebelumnya.
    mikro["klien"].mati, mikro["klien"].ada = False, {"a-1": "m-lama"}
    assert asesmen_microcred.kirim_antrean(db) == 1
    assert mikro["klien"].mulai_dipanggil == [] and baris(db)[0].alurkerja_instance_id == "m-lama"


def test_asesmen_tanpa_dosen_pa_dilewati(client, db, mikro):
    lapor(client, db, email="mhs2@k.ac.id")
    assert asesmen_microcred.kirim_antrean(db) == 0
    [a] = baris(db)
    assert a.status == "dilewati" and mikro["klien"].mulai_dipanggil == []


def test_tanpa_kunci_proses_asesmen_tetap_antre(client, db, mikro, monkeypatch):
    monkeypatch.setattr(asesmen_microcred, "_klien", lambda: None)
    lapor(client, db)
    assert asesmen_microcred.kirim_antrean(db) == 0 and baris(db)[0].status == "antre"
