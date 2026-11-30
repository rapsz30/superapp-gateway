import assert from "node:assert/strict";
import test from "node:test";
import { bangunRingkasanAkademik } from "../src/lib/proses/ringkasan.ts";
import { semesterDipilih } from "../src/lib/proses/recommend.ts";

const mk = (kode, semester) => ({ kode, nama: kode, sks: 3, nilai: "A", semester });

test("tahun akademik tidak dibaca sebagai nomor semester", () => {
  const r = bangunRingkasanAkademik({
    mahasiswa: { ipk: 4 },
    nilai: [mk("A1", "Semester 2"), mk("A2", 1), mk("A3", "2024/2025 Ganjil"), mk("A4", null)],
  });
  assert.deepEqual(r.per_semester.map((s) => [s.semester, s.mk.length]), [[1, 1], [2, 1], [0, 2]]);
});

test("semester tujuan isian mahasiswa hanya diterima pada rentang 1 sampai 14", () => {
  assert.deepEqual([5, "6", 14].map(semesterDipilih), [5, 6, 14]);
  for (const salah of [0, 15, 2.5, "", null, undefined, "lima"]) assert.equal(semesterDipilih(salah), null);
});

