import assert from "node:assert/strict";
import test from "node:test";
import { memuatDaftarMatkul } from "../src/lib/panduan.ts";

test("panduan berisi daftar mata kuliah berkode diterima", () => {
  const teks = Array.from({ length: 10 }, (_, i) => `SIF${101 + i}Mata kuliah ${i} 3`).join("\n");
  assert.equal(memuatDaftarMatkul(teks), true);
});

test("petunjuk key-in dan kode berulang ditolak", () => {
  assert.equal(memuatDaftarMatkul("Panduan Key-In Semester Ganjil TA 2026/2027. Keranjang bukan key-in."), false);
  assert.equal(memuatDaftarMatkul("SIF101 SIF 101 SIF-101 ".repeat(20)), false);
  assert.equal(memuatDaftarMatkul(""), false);
});
