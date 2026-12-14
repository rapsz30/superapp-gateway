# Catatan Alur `services/matkul` (Langkah 0)

Dokumen ini disusun hanya berdasarkan pembacaan kode aplikasi dan berkas PDF pada `docs/khs-panduan/` tanpa mengubah kode aplikasi maupun membuat PDF baru.

## 1. Daftar Berkas di `docs/khs-panduan/`

| Nama Berkas | Ukuran (byte) | Jumlah Halaman | Panjang Teks (`pdf-parse`) | Jenis |
|---|---:|---:|---:|---|
| `KHS Fiktif Semester 4 (1).pdf` | 40.598 | 1 | 1.373 karakter | KHS mahasiswa |
| `Panduan Key-in Ganjil 26-27.docx (1).pdf` | 278.494 | 7 | 15.606 karakter | Panduan akademik |

Catatan: Hanya terdapat **1 berkas KHS** dan **1 berkas panduan** di `docs/khs-panduan/`.

## 2. Lokasi Penguraian PDF (Klien vs Backend)

Penguraian PDF dilakukan **di endpoint backend** (`services/matkul`, runtime `nodejs`), bukan di klien frontend ([khs-services.ts](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/frontend/src/services/khs-services.ts#L46-L93)):

1. **PDF KHS (`POST /api/matkul-recommender/khs/upload`)** -> [khs/upload/route.ts](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/matkul/app/api/khs/upload/route.ts#L83-L144)
   - Klien mengirim `FormData` dengan field `file`.
   - Backend membaca buffer PDF menggunakan `pdf-parse/lib/pdf-parse.js`, lalu memanggil `extractKhsFromText(text)` ([openai.ts](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/matkul/src/lib/openai.ts#L43-L130)) yang mengirim teks mentah ke LLM (`OPENAI_MODEL || "gpt-6-luna"`) untuk menyusun JSON terstruktur `mahasiswa` dan `nilai[]`.
2. **PDF Panduan Akademik (`POST /api/matkul-recommender/panduan/extract-upload`)** -> [panduan/extract-upload/route.ts](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/matkul/app/api/panduan/extract-upload/route.ts#L8-L45)
   - Klien mengirim `FormData` dengan field `file_pdf` (maksimal `15 megabyte`, tipe `application/pdf`; di NGINX `client_max_body_size 16m`, timeout `120 detik` sesuai [nginx.conf](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/nginx/nginx.conf#L206-L214)).
   - Backend memanggil `extractTextFromPdfBuffer(buf)` ([panduan-extract.ts](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/matkul/src/lib/panduan-extract.ts#L12-L21)) menggunakan `pdf-parse/lib/pdf-parse.js` dan `normalizeText(...)`, lalu memotong hasil maksimal `120.000` karakter. **Tanpa panggilan LLM.**
3. **Rekomendasi (`POST /api/matkul-recommender/rekomendasi`)** -> [rekomendasi/route.ts](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/matkul/app/api/rekomendasi/route.ts#L92-L278)
   - Klien mengirim JSON `{ khs, panduan_text }` (hasil terstruktur KHS + teks panduan), bukan file PDF biner.

**Reproduksibilitas di harness**: Dapat direproduksi penuh tanpa mengubah kode aplikasi, karena:
- `services/matkul/node_modules/pdf-parse/lib/pdf-parse.js` tersedia secara lokal untuk mengekstrak teks mentah KHS dan panduan dengan pustaka yang identik, dan
- Endpoint `/api/matkul-recommender/panduan/extract-upload` serta `/api/matkul-recommender/khs/upload` dapat dipanggil langsung melalui NGINX gateway jika diperlukan.

## 3. Skema Request dan Respons Persis

### A. `POST /api/matkul-recommender/panduan/extract-upload`
- **Request**: `multipart/form-data` dengan field `file_pdf` (file PDF, maks 15 megabyte).
- **Respons `200`**:
  ```json
  {
    "ok": true,
    "text": "string (maks 120.000 karakter)",
    "extracted_chars": 15606
  }
  ```
- **Error**: `400` (`{ "error": string }`) jika file kosong/bukan PDF/>15 megabyte/hasil scan; `500` (`{ "error": string }`).

### B. `POST /api/matkul-recommender/khs/upload`
- **Request**: `multipart/form-data` dengan field `file` (file PDF).
- **Respons `200`**:
  ```json
  {
    "ok": true,
    "preview": {
      "mahasiswa": {
        "nama": "string | null",
        "nim": "string | null",
        "fakultas": "string | null",
        "prodi": "string | null",
        "dpa": "string | null",
        "sksKumulatif": "number | null",
        "ipk": "number | null",
        "status": "string | null",
        "semester": "string | number | null"
      },
      "nilai": [
        { "kode": "string", "nama": "string", "sks": "number | undefined", "nilai": "string", "semester": "string | number" }
      ],
      "_debugTextSample": "string (2000 char)"
    },
    "warning": "string (opsional jika nilai kosong)"
  }
  ```

### C. `POST /api/matkul-recommender/rekomendasi`
- **Request (`application/json`)**:
  ```json
  {
    "panduan_text": "string (wajib, non-empty)",
    "khs": {
      "mahasiswa": {
        "nama": "string",
        "nim": "string",
        "fakultas": "string",
        "prodi": "string",
        "semester": "string | number (opsional)"
      },
      "nilai": [
        {
          "kode": "string",
          "nama": "string",
          "sks": "number",
          "nilai": "string",
          "semester": "string | number"
        }
      ],
      "ringkasan": {
        "total_sks": "number (opsional)",
        "total_mk": "number (opsional)",
        "ipk": "number | null (opsional)"
      }
    }
  }
  ```
- **Respons `200`**:
  ```json
  {
    "semester_target": 5,
    "ringkasan": "string",
    "evaluasi_nilai": [
      {
        "kode": "string",
        "nama": "string",
        "nilai": "string",
        "mutu": "string",
        "status_lulus": "Lulus | Lulus (bersyarat) | Tidak Lulus",
        "lulus": true,
        "saran": "string"
      }
    ],
    "rekomendasi_semester_depan": [
      {
        "kode": "string",
        "nama": "string",
        "sks": "number | null",
        "alasan": "string",
        "jenis": "ulang | baru"
      }
    ]
  }
  ```
- **Error**: `400` (`{ "error": string }`), `500` (`{ "error": string }`).

## 4. Perhitungan dan Penyaringan di `rekomendasi/route.ts`

Berdasarkan [route.ts](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/matkul/app/api/rekomendasi/route.ts#L107-L268) dan [uii-grade.ts](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/matkul/src/lib/uii-grade.ts#L26-L43):

1. **Evaluasi Input (`evaluatedRows`)**:
   - Setiap baris `khs.nilai` dinormalisasi (`normalizeNilai`, default `"F"` jika kosong/tidak dikenal), lalu dihitung `mutu = getMutu(nilaiSafe)` dan `status_lulus = getStatusLulus(nilaiSafe)`.
   - `getStatusLulus` mengembalikan:
     - `"Tidak Lulus"` untuk `E`, `F`;
     - `"Lulus (bersyarat)"` untuk `D`, `D+`, `C/D`;
     - `"Lulus"` untuk nilai lainnya (`A` sampai `C-`).
   - `lulus = status_lulus.toLowerCase().startsWith("lulus")` (sehingga `"Lulus (bersyarat)"` juga memiliki `lulus = true`).
2. **`repeatRows` dan `repeatKodes`**:
   - `repeatRows = evaluatedRows.filter((r) => r.status_lulus !== "Lulus")` — mencakup mata kuliah `"Tidak Lulus"` dan `"Lulus (bersyarat)"`.
   - `repeatKodes = new Set(repeatRekom.map((r) => r.kode.toUpperCase()))`.
3. **`passedKodes`**:
   - `passedKodes` berisi `r.kode.toUpperCase().trim()` untuk semua baris dengan `r.lulus === true` (termasuk `"Lulus"` dan `"Lulus (bersyarat)"`, meski `"Lulus (bersyarat)"` juga ada di `repeatKodes`).
4. **`evaluasi_nilai` (`autoEval`)**:
   - Dibangun deterministik dari `repeatRows`: hanya mata kuliah yang perlu perhatian (`status_lulus !== "Lulus"`). Field `saran` diambil dari output LLM (`parsed.evaluasi_nilai`) berdasarkan pencocokan `kode` (case-insensitive), dengan fallback teks default jika LLM tidak memberi saran.
5. **`repeatRekom` dan `rekomendasi_semester_depan`**:
   - `repeatRekom` dibangun deterministik dari `repeatRows` dengan `jenis: "ulang"`.
   - `newRekom` diambil dari `parsed.rekomendasi_semester_depan` (keluaran LLM) dengan `jenis: "baru"`, lalu **disaring secara deterministik**:
     ```ts
     .filter((x) => {
       const k = x.kode.toUpperCase();
       return k && !passedKodes.has(k) && !repeatKodes.has(k);
     })
     ```
     Artinya, filter backend membuang item dengan `kode` kosong, `kode` yang ada di `passedKodes`, dan `kode` yang ada di `repeatKodes`.
   - Hasil akhir: `rekomendasi_semester_depan = [...repeatRekom, ...newRekom]`.
