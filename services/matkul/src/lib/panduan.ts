// Panduan akademik memuat daftar mata kuliah berkode. Aturannya sama dengan layanan identity (src/domain/pdf_teks.py);
// pemeriksaan di sini menangkap panduan yang sudah terunggah sebelum identity memeriksanya.
export const MIN_KODE_MK = 10;
const POLA_KODE_MK = /(?<![A-Za-z])[A-Z]{2,5}[ -]?[0-9]{3,8}(?![0-9])/g;

export const PESAN_BUKAN_PANDUAN =
  "Panduan yang dipakai sepertinya bukan panduan akademik yang memuat daftar mata kuliah berkode. " +
  "Ganti dengan Buku Panduan/Pedoman Akademik, Buku Pedoman Pendidikan, Buku Kurikulum, atau Katalog Program Studi " +
  "Anda (untuk panduan prodi, hubungi kaprodi).";

export const PESAN_REKOMENDASI_KOSONG =
  "Tidak ada mata kuliah yang bisa direkomendasikan, sehingga rencana ini tidak dapat diajukan. Pastikan panduan " +
  "akademik memuat daftar mata kuliah semester tujuan Anda, lalu coba lagi. Bila semua mata kuliah sudah Anda tempuh, " +
  "konsultasikan dengan dosen pembimbing akademik.";

/** True bila teks memuat cukup banyak kode mata kuliah yang berbeda. */
export function memuatDaftarMatkul(teks: string): boolean {
  const kode = new Set((String(teks ?? "").match(POLA_KODE_MK) ?? []).map((k) => k.replace(/[ -]/g, "")));
  return kode.size >= MIN_KODE_MK;
}
