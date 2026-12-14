"""Generate the 5 synthetic KHS profiles and structured Panduan course catalog."""

from __future__ import annotations

import json
import pathlib
import unicodedata

REPO_ROOT = pathlib.Path(__file__).resolve().parents[4]
FIXTURES_DIR = REPO_ROOT / "gateway" / "tests" / "v2" / "fixtures"
OUT_DIR = REPO_ROOT / "gateway" / "tests" / "v2" / "matkul-contract-v2"

BOBOT = {
    "A": 4.0,
    "A-": 3.75,
    "A/B": 3.5,
    "B+": 3.25,
    "B": 3.0,
    "B-": 2.75,
    "B/C": 2.5,
    "C+": 2.25,
    "C": 2.0,
    "C-": 1.75,
    "C/D": 1.5,
    "D+": 1.25,
    "D": 1.0,
    "E": 0.0,
    "F": 0.0,
}

A_BAND = {"A", "A-", "A/B"}
C_BAND = {"B/C", "C+", "C", "C-"}
D_BAND = {"D", "D+", "C/D"}
EF_BAND = {"E", "F"}

# Exact 20 courses from docs/khs-panduan/KHS Fiktif Semester 4 (1).pdf
COURSES = [
    ("SIF101", "Pemikiran Desain", 4),
    ("SIF102", "Fundamen Matematika", 6),
    ("SIF103", "Fundamen Informatika", 3),
    ("SIF104", "Logika Pemrograman", 3),
    ("UNI600", "Pendidikan Agama Islam", 2),
    ("UNI603", "Pendidikan Pancasila", 2),
    ("SIF201", "Matematika Lanjut", 6),
    ("SIF202", "Fundamen Pengembangan Aplikasi", 6),
    ("SIF203", "Algoritme dan Struktur Data", 5),
    ("SIF204", "Rekayasa Perangkat Lunak", 3),
    ("SIF301", "Sistem dan Jaringan Komputer", 6),
    ("SIF302", "Pengembangan Aplikasi Berbasis Web", 6),
    ("SIF303", "Manajemen Pengembangan Teknologi Informasi", 6),
    ("UNI604", "Pendidikan Kewarganegaraan", 2),
    ("FTI000", "Student Soft Skill Development", 0),
    ("UNI606", "Bahasa Inggris Teknologi informasi", 3),
    ("SIF401", "Pengembangan Sistem Informasi", 6),
    ("SIF402", "Sistem Cerdas dan Pendukung Keputusan", 4),
    ("SIF403", "Fundamen Sains Data", 4),
    ("SIF404", "Grafika dan Multimedia", 3),
]

PROFILE_SPECS = [
    {
        "profile_id": "khs_sintetis_sem4_kuat",
        "category": "kuat",
        "nim": "24523901",
        "nama": "Responden Sintetis Kuat",
        "grades": [
            "A", "A-", "A", "A-", "A", "A", "A/B", "A-", "B+", "A",
            "A-", "A", "A/B", "A", "A", "A-", "A", "B+", "B+", "B",
        ],
    },
    {
        "profile_id": "khs_sintetis_sem4_rata_rata",
        "category": "rata-rata",
        "nim": "24523902",
        "nama": "Responden Sintetis Rata-Rata",
        "grades": [
            "A-", "B", "B+", "B", "A", "A-", "C+", "B+", "C", "B",
            "B+", "A/B", "B", "B+", "B", "B-", "B", "B-", "B/C", "B-",
        ],
    },
    {
        "profile_id": "khs_sintetis_sem4_ada_d",
        "category": "ada nilai D",
        "nim": "24523903",
        "nama": "Responden Sintetis Ada D",
        "grades": [
            "B+", "B", "B+", "B-", "A-", "B", "C+", "B", "D", "B+",
            "B", "B-", "C", "B", "A-", "B-", "B/C", "D+", "B/C", "C+",
        ],
    },
    {
        "profile_id": "khs_sintetis_sem4_ada_e",
        "category": "ada nilai E",
        "nim": "24523904",
        "nama": "Responden Sintetis Ada E",
        "grades": [
            "B+", "B", "B+", "B-", "A-", "B", "C+", "B", "E", "B+",
            "B", "B-", "C", "B", "A-", "B-", "B/C", "E", "B/C", "C+",
        ],
    },
    {
        "profile_id": "khs_sintetis_sem4_banyak_c",
        "category": "banyak nilai C",
        "nim": "24523905",
        "nama": "Responden Sintetis Banyak C",
        "grades": [
            "B", "C+", "B", "C", "A-", "B+", "C-", "B/C", "C", "B",
            "B-", "B+", "C+", "B", "A-", "B-", "C", "B/C", "C+", "B-",
        ],
    },
]

# Complete structured course list from Panduan Key-in Ganjil 26-27 (Tabel 1-12 + KKN)
PANDUAN_TABLES = [
    {"tabel": "Tabel 1", "kelompok": "Mata Kuliah Paket Semester 1", "nama": "Pendidikan Agama Islam", "sks": 2, "aliases": []},
    {"tabel": "Tabel 1", "kelompok": "Mata Kuliah Paket Semester 1", "nama": "Pendidikan Pancasila", "sks": 2, "aliases": []},
    {"tabel": "Tabel 1", "kelompok": "Mata Kuliah Paket Semester 1", "nama": "Pemikiran Desain", "sks": 4, "aliases": []},
    {"tabel": "Tabel 1", "kelompok": "Mata Kuliah Paket Semester 1", "nama": "Fundamen Matematika", "sks": 6, "aliases": []},
    {"tabel": "Tabel 1", "kelompok": "Mata Kuliah Paket Semester 1", "nama": "Fundamen Informatika", "sks": 3, "aliases": []},
    {"tabel": "Tabel 1", "kelompok": "Mata Kuliah Paket Semester 1", "nama": "Logika Pemrograman", "sks": 3, "aliases": []},
    {"tabel": "Tabel 2", "kelompok": "Mata Kuliah Paket Semester 3", "nama": "Sistem dan Jaringan Komputer (SJK)", "sks": 6, "aliases": ["Sistem dan Jaringan Komputer", "SJK"]},
    {"tabel": "Tabel 2", "kelompok": "Mata Kuliah Paket Semester 3", "nama": "Pengembangan Aplikasi Berbasis Web (PABW)", "sks": 6, "aliases": ["Pengembangan Aplikasi Berbasis Web", "PABW"]},
    {"tabel": "Tabel 2", "kelompok": "Mata Kuliah Paket Semester 3", "nama": "Manajemen Pengembangan TI (MPTI)", "sks": 6, "aliases": ["Manajemen Pengembangan TI", "Manajemen Pengembangan Teknologi Informasi", "MPTI"]},
    {"tabel": "Tabel 3", "kelompok": "Mata Kuliah MKWU Semester 3", "nama": "Pendidikan Kewarganegaraan", "sks": 2, "aliases": []},
    {"tabel": "Tabel 4", "kelompok": "Mata Kuliah Tambahan Semester 3", "nama": "Fundamen Sains Data (FSD)", "sks": 4, "aliases": ["Fundamen Sains Data", "FSD"]},
    {"tabel": "Tabel 6", "kelompok": "Mata Kuliah Paket Semester 5", "nama": "Pengembangan Aplikasi Bergerak", "sks": 4, "aliases": []},
    {"tabel": "Tabel 6", "kelompok": "Mata Kuliah Paket Semester 5", "nama": "Pengembangan Aplikasi Informatika Medis", "sks": 4, "aliases": []},
    {"tabel": "Tabel 6", "kelompok": "Mata Kuliah Paket Semester 5", "nama": "Pengembangan Gim", "sks": 4, "aliases": []},
    {"tabel": "Tabel 7", "kelompok": "Mata Kuliah Key-in Mandiri Semester 5", "nama": "Islam Ulil Albab", "sks": 3, "aliases": ["Islam UA"]},
    {"tabel": "Tabel 7", "kelompok": "Mata Kuliah Key-in Mandiri Semester 5", "nama": "Bahasa Arab Al-Qur’an", "sks": 2, "aliases": ["Bahasa Arab Al-Qur'an", "Bahasa Arab Al Quran", "Bahasa Arab Al-Quran"]},
    {"tabel": "Tabel 7", "kelompok": "Mata Kuliah Key-in Mandiri Semester 5", "nama": "Bahasa Indonesia untuk Komunikasi Ilmiah", "sks": 3, "aliases": ["Bahasa Indonesia Komunikasi Ilmiah", "BIKI"]},
    {"tabel": "Tabel 8", "kelompok": "Mata Kuliah Tambahan Semester 5", "nama": "Islam Rahmatan lil 'Alamin", "sks": 3, "aliases": ["Islam Rahmatan lil ’Alamin", "Islam Rahmatan lil Alamin", "Islam Rahmatan Lil'Alamin", "Islam RLA"]},
    {"tabel": "Tabel 8", "kelompok": "Mata Kuliah Tambahan Semester 5", "nama": "MK Pilihan", "sks": 3, "aliases": ["Mata Kuliah Pilihan"], "is_slot_placeholder": True},
    {"tabel": "Tabel 10", "kelompok": "Mata Kuliah Pilihan", "nama": "Arsitektur Perangkat Lunak", "sks": 3, "aliases": []},
    {"tabel": "Tabel 10", "kelompok": "Mata Kuliah Pilihan", "nama": "Big Data", "sks": 3, "aliases": []},
    {"tabel": "Tabel 10", "kelompok": "Mata Kuliah Pilihan", "nama": "Deep Learning", "sks": 3, "aliases": []},
    {"tabel": "Tabel 10", "kelompok": "Mata Kuliah Pilihan", "nama": "Forensika Digital", "sks": 3, "aliases": []},
    {"tabel": "Tabel 10", "kelompok": "Mata Kuliah Pilihan", "nama": "Gim Serius", "sks": 3, "aliases": []},
    {"tabel": "Tabel 10", "kelompok": "Mata Kuliah Pilihan", "nama": "Intelijen Bisnis", "sks": 3, "aliases": []},
    {"tabel": "Tabel 10", "kelompok": "Mata Kuliah Pilihan", "nama": "Internet of Things", "sks": 3, "aliases": ["IoT"]},
    {"tabel": "Tabel 10", "kelompok": "Mata Kuliah Pilihan", "nama": "Keamanan Siber dan Informasi", "sks": 3, "aliases": []},
    {"tabel": "Tabel 10", "kelompok": "Mata Kuliah Pilihan", "nama": "Manajemen Teknologi Informasi", "sks": 3, "aliases": []},
    {"tabel": "Tabel 10", "kelompok": "Mata Kuliah Pilihan", "nama": "Teknologi Blockchain", "sks": 3, "aliases": []},
    {"tabel": "Tabel 11", "kelompok": "Penjaluran Awal — Jalur Skripsi", "nama": "Metodologi Penelitian", "sks": 3, "aliases": []},
    {"tabel": "Tabel 11", "kelompok": "Penjaluran Awal — Jalur Skripsi", "nama": "Kajian Pustaka", "sks": 3, "aliases": []},
    {"tabel": "Tabel 11", "kelompok": "Penjaluran Awal — Jalur Skripsi", "nama": "Penelitian", "sks": 4, "aliases": []},
    {"tabel": "Tabel 11", "kelompok": "Penjaluran Awal — Jalur Pengabdian", "nama": "Metode Pengabdian Masyarakat", "sks": 3, "aliases": []},
    {"tabel": "Tabel 11", "kelompok": "Penjaluran Awal — Jalur Pengabdian", "nama": "Kajian Situasi", "sks": 3, "aliases": []},
    {"tabel": "Tabel 11", "kelompok": "Penjaluran Awal — Jalur Pengabdian", "nama": "Pengabdian Masyarakat", "sks": 4, "aliases": []},
    {"tabel": "Tabel 11", "kelompok": "Penjaluran Awal — Jalur Kewirausahaan", "nama": "Metode Perintisan Bisnis", "sks": 3, "aliases": []},
    {"tabel": "Tabel 11", "kelompok": "Penjaluran Awal — Jalur Kewirausahaan", "nama": "Kajian Peluang Bisnis", "sks": 3, "aliases": []},
    {"tabel": "Tabel 11", "kelompok": "Penjaluran Awal — Jalur Kewirausahaan", "nama": "Perintisan Bisnis", "sks": 4, "aliases": []},
    {"tabel": "Tabel 11", "kelompok": "Penjaluran Awal — Jalur Magang", "nama": "Manajemen Diri", "sks": 3, "aliases": []},
    {"tabel": "Tabel 11", "kelompok": "Penjaluran Awal — Jalur Magang", "nama": "Magang", "sks": 4, "aliases": []},
    {"tabel": "Tabel 11", "kelompok": "Penjaluran Awal — Jalur Magang", "nama": "Diseminasi Hasil Magang", "sks": 3, "aliases": []},
    {"tabel": "Tabel 12", "kelompok": "Penjaluran Akhir", "nama": "Tugas Akhir", "sks": 8, "aliases": []},
    {"tabel": "Tabel 12", "kelompok": "Penjaluran Akhir", "nama": "Karya Ilmiah", "sks": 5, "aliases": []},
    {"tabel": "Poin 10 (hal. 6)", "kelompok": "Ketentuan Tambahan", "nama": "Kuliah Kerja Nyata", "sks": 2, "aliases": ["KKN"]},
]


def classify_profile(grades: list[str]) -> str:
    n = len(grades)
    n_a = sum(1 for g in grades if g in A_BAND)
    n_c = sum(1 for g in grades if g in C_BAND)
    has_d = any(g in D_BAND for g in grades)
    has_ef = any(g in EF_BAND for g in grades)
    if (has_d and has_ef) or (n_a >= 3 and (has_d or has_ef)):
        return "campuran"
    if has_ef:
        return "ada nilai E"
    if has_d:
        return "ada nilai D"
    if (n_c / n) >= 0.30:
        return "banyak nilai C"
    if (n_c / n) < 0.20 and (n_a / n) >= 0.60:
        return "kuat"
    return "rata-rata"


def main() -> None:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    profiles = []
    for spec in PROFILE_SPECS:
        nilai = []
        tot_sks = 0
        tot_mutu = 0.0
        for (kode, nama, sks), g in zip(COURSES, spec["grades"]):
            nilai.append({"kode": kode, "nama": nama, "sks": sks, "nilai": g, "semester": ""})
            tot_sks += sks
            tot_mutu += sks * BOBOT[g]
        ipk = round(tot_mutu / tot_sks, 2)
        detected = classify_profile(spec["grades"])
        assert detected == spec["category"], f"{spec['profile_id']}: {detected} != {spec['category']}"
        profiles.append({
            "profile_id": spec["profile_id"],
            "source_file": "sintetis-berbasis-khs-fiktif-sem4",
            "category": spec["category"],
            "mahasiswa": {
                "nama": spec["nama"],
                "nim": spec["nim"],
                "fakultas": "Teknologi Industri",
                "prodi": "Informatika",
                "dpa": "Dosen Pembimbing Akademik",
                "sksKumulatif": tot_sks,
                "ipk": ipk,
                "status": "Aktif",
            },
            "ringkasan": {"total_sks": tot_sks, "total_mk": len(nilai), "ipk": ipk},
            "nilai": nilai,
        })
        print(
            f"{spec['profile_id']}: category={detected} sks={tot_sks} mk={len(nilai)} ipk={ipk:.2f} "
            f"A={sum(g in A_BAND for g in spec['grades'])} "
            f"C={sum(g in C_BAND for g in spec['grades'])} "
            f"D={sum(g in D_BAND for g in spec['grades'])} "
            f"EF={sum(g in EF_BAND for g in spec['grades'])}"
        )

    syn_out = {
        "description": "Lima profil KHS sintetis sesuai skema request /rekomendasi menggunakan 20 mata kuliah realistis dari KHS Fiktif Semester 4.",
        "source_course_catalog": "docs/khs-panduan/KHS Fiktif Semester 4 (1).pdf",
        "profiles": profiles,
    }
    syn_path = FIXTURES_DIR / "matkul-synthetic-profiles.json"
    syn_path.write_text(json.dumps(syn_out, indent=2, ensure_ascii=False), encoding="utf-8")

    # Verify every canonical Panduan course name exists in scratch/panduan-normalized.txt if available
    scratch_panduan = pathlib.Path(
        r"C:\Users\Rafi\.gemini\antigravity\brain\5e15cad8-f676-4bc5-9de7-bf48806ee108\scratch\panduan-normalized.txt"
    )
    if scratch_panduan.exists():
        norm_text = unicodedata.normalize("NFKC", scratch_panduan.read_text(encoding="utf-8")).lower()
        norm_text = " ".join(norm_text.split())
        missing = []
        for entry in PANDUAN_TABLES:
            cand = unicodedata.normalize("NFKC", entry["nama"]).lower().replace("’", "'")
            if cand not in norm_text.replace("’", "'"):
                missing.append(entry["nama"])
        assert not missing, f"Course names not found verbatim in panduan-normalized.txt: {missing}"
        print(f"Verified all {len(PANDUAN_TABLES)} Panduan entries present in panduan-normalized.txt")

    panduan_out = {
        "source_document": "docs/khs-panduan/Panduan Key-in Ganjil 26-27.docx (1).pdf",
        "note": "Panduan tidak mencantumkan kode mata kuliah (tabel hanya berisi nomor, nama mata kuliah, dan SKS). Tabel 5 & Tabel 9 adalah ringkasan total SKS atau ketentuan, sehingga daftar mata kuliah bersumber dari Tabel 1, 2, 3, 4, 6, 7, 8, 10, 11, 12, dan Poin 10 (KKN).",
        "total_entries": len(PANDUAN_TABLES),
        "courses": PANDUAN_TABLES,
    }
    panduan_path = OUT_DIR / "panduan-courses.json"
    panduan_path.write_text(json.dumps(panduan_out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {syn_path} and {panduan_path}")


if __name__ == "__main__":
    main()
