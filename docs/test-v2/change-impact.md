# Analisis Dampak Perubahan V1 (Paper) ke V2 (Skripsi)

- **Repository**: `superapp-gateway`
- **HEAD saat analisis (`git rev-parse HEAD`)**: `d4a75507a458e03dead881e24e321cdbb07601e8` (`d4a7550`, branch `main`)
- **Waktu analisis**: `2026-12-12T15:15:00+07:00`
- **Cakupan tugas**: Hanya membaca riwayat `git` dan berkas ter-track di repo; tidak menjalankan container, tidak memanggil LLM, dan tidak membaca berkas `.env`.

---

## 1. Penentuan Commit Referensi V1 (Pengujian Paper) dan Usulan Tag

Hasil pemeriksaan `git log` terhadap tiga kandidat commit:

| Commit | Tanggal & Jam | Pesan Commit | Peran dalam Rangkaian Uji V1 |
|---|---|---|---|
| `b82ee0ff909821ebacc3f15122730b8a3fc0c141` (`b82ee0f`) | `2026-10-28 06:04:47 +0700` | `Performance & load testing` | Awal penambahan skrip uji performa (`gateway/tests/perf/*`) dan `docs/performance-results.md`. Masih diikuti oleh `410d7fc` (fault testing), `b82a575` (smoke test), `4f500f3` & `5b17a2b` (CI/CD), `7c78b8b` (direct-access baseline), `0a295dc`, dan `38782e8`. |
| `0a295dcf102fe62ed2681bd98395015454c2f335` (`0a295dc`) | `2026-10-30 07:28:32 +0700` | `retesting baseline` | Uji ulang baseline tahap tengah (`docs/baseline-comparison-results.md`, `docs/baseline-comparison-tables.md`, `gateway/tests/baseline/*`). Masih diikuti oleh `38782e8` (`memperbaiki test`) dan `26a284a`. |
| `26a284af1ec4f51144cf101f194b516da4e4426a` (`26a284a`) | `2026-10-30 17:03:11 +0700` | `retesting baseline` | **Commit terakhir dari rangkaian uji V1**. Menambahkan `docs/baseline-final-summary.md`, memperbarui `docs/baseline-comparison-tables.md`, `gateway/tests/baseline/run-baseline.ps1`, `gateway/tests/perf/run-perf.ps1`, `gateway/tests/perf/s2-saturation.js`, dan arsip hasil `gateway/tests/perf/out-backup-20261030/*`. Commit berikutnya (`f6f5140`, `2026-11-23`) memulai penambahan `frontend/`. |

**Kesimpulan & Usulan Tag (belum dibuat di git):**

- Commit terakhir rangkaian uji paper adalah **`26a284af1ec4f51144cf101f194b516da4e4426a`** (`26a284a`).
- Usulan tag V1: **`eval-v1-paper`** -> `26a284af1ec4f51144cf101f194b516da4e4426a` (`26a284a`)
- Usulan tag V2: **`eval-v2-skripsi`** -> `d4a75507a458e03dead881e24e321cdbb07601e8` (`d4a7550`, `HEAD` saat ini)

---

## 2. Analisis Dampak Perubahan Antara V1 (`26a284a`) dan HEAD (`d4a7550`)

Berdasarkan `git diff --stat 26a284a..HEAD` dan `git diff --numstat 26a284a..HEAD`, total perubahan antara V1 dan `HEAD` adalah **69 berkas berubah, `+8208 / -197` baris** (termasuk berkas biner dan UTF-16).

### Status Eksplisit Komponen Inti Gateway

- **`gateway/nginx/nginx.conf`**: **TIDAK BERUBAH** sejak V1 (`git diff 26a284a HEAD -- gateway/nginx/nginx.conf` kosong; working tree juga bersih). Commit terakhir yang menyentuhnya: **`ba3c0813788c0467a8fa3e9a37a8a9309203644d`** (`ba3c081`, `2026-10-27 14:38:42 +0700`, `auth jwt`).
- **`gateway/auth/app.py`**: **TIDAK BERUBAH** sejak V1 (`git diff 26a284a HEAD -- gateway/auth/app.py` kosong; working tree juga bersih). Commit terakhir yang menyentuhnya: **`ba3c0813788c0467a8fa3e9a37a8a9309203644d`** (`ba3c081`, `2026-10-27 14:38:42 +0700`, `auth jwt`).

### Ringkasan per Kelompok

| Kelompok | Jumlah Berkas | Status Berubah | Ringkasan Dampak |
|---|---:|---|---|
| `gateway/nginx` | 1 | Berubah | Penambahan `gateway/nginx/Dockerfile`; `nginx.conf` tetap identik dengan V1 (`ba3c081`). |
| `gateway/auth` | 0 | Tidak berubah | Tidak ada berkas yang berubah; `app.py` tetap identik dengan V1 (`ba3c081`). |
| `services/judul` | 3 | Berubah | Migrasi penyedia LLM dari Groq (`openai/gpt-oss-20b`) ke client OpenAI-kompatibel (`gpt-6-luna`) beserta `openai>=1.50.0` di `requirements.txt` (`d4a7550`). |
| `services/matkul` | 2 | Berubah | Penambahan `OPENAI_BASE_URL`, peralihan default model `gpt-4o-mini` -> `gpt-6-luna`, penyesuaian `max_completion_tokens`, `response_format`, penanganan `temperature`, dan parsing JSON (`d4a7550`). |
| `services/microcred` | 5 | Berubah | Perubahan error message Resend testing mode (`cb9ab01`), terjemahan bahasa Indonesia pada ringkasan hasil asesmen (`0a23397` + unit test), dan peralihan default model `gpt-4o-mini` -> `gpt-6-luna` + `max_completion_tokens` (`d4a7550`). |
| `frontend` | 56 | Berubah (Baru) | Penambahan aplikasi frontend Next.js SuperApp lengkap beserta `Dockerfile`, `pnpm-lock.yaml`, dan aset statis (`f6f5140`..`d4a7550`). |
| `docs` | 0 | Tidak berubah (net) | Tidak ada selisih net pada `26a284a..HEAD` (`docs/deploy-vercel.md` ditambah di `9a8c258` lalu dihapus di `0a23397`). Di working tree lokal saat ini terdapat berkas baru belum ter-commit `docs/test-v2/RULES.md`. |
| `lainnya` | 2 | Berubah | Perbaikan pola `.gitignore` (`67a0880`) dan penambahan `vercel.json` (`7f1407e`). |

### Tabel Rinci Berkas Berubah (`git diff --stat 26a284a..HEAD`)

| Kelompok | Berkas | Status | Perubahan (`+ / -`) | Commit Terakhir dalam Rentang | Dampak Utama |
|---|---|---|---:|---|---|
| `gateway/nginx` | `gateway/nginx/nginx.conf` | Tidak berubah | `0 / 0` | *(sebelum V1: `ba3c081`)* | Routing, `auth_request /_auth`, CORS, dan timeout identik dengan V1. |
| `gateway/nginx` | `gateway/nginx/Dockerfile` | Added | `+7 / -0` | `d4a7550` | Menambah Dockerfile mandiri berbasis `nginx:alpine` (belum dirujuk oleh `docker-compose.yml`). |
| `gateway/auth` | `gateway/auth/app.py` | Tidak berubah | `0 / 0` | *(sebelum V1: `ba3c081`)* | Logika verifikasi JWT HS256 & aturan RBAC `admin` identik dengan V1. |
| `services/judul` | `services/judul/config/settings.py` | Modified | `+13 / -10` | `d4a7550` | Mengganti `GROQ_API_KEY`/`GROQ_MODEL` menjadi `OPENAI_API_KEY`/`OPENAI_BASE_URL`/`OPENAI_MODEL` (default `gpt-6-luna`) dan `get_openai_client()`. |
| `services/judul` | `services/judul/requirements.txt` | Modified | *(biner UTF-16, 2826 -> 2858 byte)* | `d4a7550` | Menambah baris `openai>=1.50.0` (di bawah `groq==0.29.0`). |
| `services/judul` | `services/judul/services/ai_service.py` | Modified | `+14 / -12` | `d4a7550` | Mengganti `_call_groq_api` menjadi `_call_openai_api`; menghapus argumen `temperature` untuk model `gpt-6`/`gpt-5`/`o1`/`o3`/`o4`. |
| `services/matkul` | `services/matkul/app/api/rekomendasi/route.ts` | Modified | `+43 / -9` | `d4a7550` | Menambah `OPENAI_BASE_URL`, mengganti default `gpt-4o-mini` -> `gpt-6-luna`, `max_tokens: 1500` -> `max_completion_tokens: 16000`, `response_format: json_object`, kondisional `temperature`, strip markdown fence di `safeJson`, dan error log parse. |
| `services/matkul` | `services/matkul/src/lib/openai.ts` | Modified | `+11 / -4` | `d4a7550` | Menambah `OPENAI_BASE_URL`, mengganti default `gpt-4o-mini` -> `gpt-6-luna`, `max_tokens: 4000` -> `max_completion_tokens: 16000`, `response_format: json_object`, kondisional `temperature`. |
| `services/microcred` | `services/microcred/src/core/config.py` | Modified | `+1 / -1` | `d4a7550` | Mengganti default `openai_model` dari `"gpt-4o-mini"` menjadi `"gpt-6-luna"`. |
| `services/microcred` | `services/microcred/src/domain/services/summary_email.py` | Modified | `+5 / -0` | `cb9ab01` | Menangkap error 403 Resend `"testing emails"` dan memberi pesan `SummaryEmailSendError` yang lebih spesifik. |
| `services/microcred` | `services/microcred/src/domain/services/summary_formatter.py` | Modified | `+145 / -146` | `0a23397` | Menerjemahkan teks markdown ringkasan asesmen dari bahasa Inggris ke bahasa Indonesia (`pts` -> `poin`, `Rincian Skor`, `Rincian ambang batas`, dll.). |
| `services/microcred` | `services/microcred/src/libs/gpt_client.py` | Modified | `+10 / -3` | `d4a7550` | Untuk model `gpt-6`/`gpt-5`/`o1`/`o3`/`o4`, menghilangkan `temperature` dan memakai `max_completion_tokens: max(max_tokens, 4096)` sebagai pengganti `max_tokens`. |
| `services/microcred` | `services/microcred/tests/unit/test_fusion_service.py` | Modified | `+10 / -10` | `0a23397` | Memperbarui asersi unit test ringkasan agar sesuai keluaran berbahasa Indonesia. |
| `frontend` | `frontend/.env.example` | Added | `+3 / -0` | `b1c9c05`..`d4a7550` | Contoh env frontend. |
| `frontend` | `frontend/.gitignore` | Added | `+28 / -0` | `f6f5140`..`d4a7550` | Aturan ignore Next.js/Node frontend. |
| `frontend` | `frontend/Dockerfile` | Added | `+24 / -0` | `d4a7550` | Build container frontend (`node:22-bookworm-slim`, `pnpm@12.8.1`). |
| `frontend` | `frontend/app/beranda/page.tsx` | Added | `+301 / -0` | `f6f5140`..`d4a7550` | Halaman beranda SuperApp. |
| `frontend` | `frontend/app/globals.css` | Added | `+607 / -0` | `f6f5140`..`0a23397` | Styling global aplikasi frontend. |
| `frontend` | `frontend/app/layout.tsx` | Added | `+17 / -0` | `f6f5140`..`d4a7550` | Root layout Next.js frontend. |
| `frontend` | `frontend/app/login/page.tsx` | Added | `+11 / -0` | `f6f5140`..`d4a7550` | Halaman login. |
| `frontend` | `frontend/app/page.tsx` | Added | `+5 / -0` | `f6f5140`..`d4a7550` | Entry root page frontend. |
| `frontend` | `frontend/components.json` | Added | `+21 / -0` | `f6f5140` | Konfigurasi komponen UI. |
| `frontend` | `frontend/components/account-settings-view.tsx` | Added | `+214 / -0` | `f6f5140`..`d4a7550` | Komponen pengaturan akun. |
| `frontend` | `frontend/components/app-content.tsx` | Added | `+9 / -0` | `f6f5140`..`d4a7550` | Wrapper konten aplikasi. |
| `frontend` | `frontend/components/assessment-results.tsx` | Added | `+356 / -0` | `f6f5140`..`0a23397` | Tampilan hasil asesmen Micro-cred & card analisis AI. |
| `frontend` | `frontend/components/course-recommendation.tsx` | Added | `+207 / -0` | `f6f5140`..`d4a7550` | Tampilan rekomendasi matkul. |
| `frontend` | `frontend/components/language-provider.tsx` | Added | `+85 / -0` | `f6f5140`..`d4a7550` | Provider bahasa UI. |
| `frontend` | `frontend/components/login-view.tsx` | Added | `+143 / -0` | `f6f5140`..`d4a7550` | Komponen form login/register. |
| `frontend` | `frontend/components/microcred/analysis-cards.tsx` | Added | `+178 / -0` | `0a23397` | Card analisis AI Micro-cred. |
| `frontend` | `frontend/components/microcred/assessment-processing.tsx` | Added | `+267 / -0` | `9e74532`..`d422510` | Polling/status pemrosesan asesmen Micro-cred. |
| `frontend` | `frontend/components/microcred/assessment-score-summary.tsx` | Added | `+103 / -0` | `9e74532`..`d422510` | Ringkasan skor asesmen Micro-cred. |
| `frontend` | `frontend/components/microcred/course-feedback.tsx` | Added | `+183 / -0` | `9e74532`..`d422510` | Feedback kursus Micro-cred. |
| `frontend` | `frontend/components/microcred/micro-credential-recommendation.tsx` | Added | `+492 / -0` | `9e74532`..`d422510` | Antarmuka rekomendasi Micro-cred terbaru. |
| `frontend` | `frontend/components/microcred/profile-question-fields.tsx` | Added | `+219 / -0` | `9e74532`..`d422510` | Form pertanyaan profil Micro-cred. |
| `frontend` | `frontend/components/profile-view.tsx` | Added | `+87 / -0` | `f6f5140`..`d4a7550` | Tampilan profil pengguna. |
| `frontend` | `frontend/components/ui/button.tsx` | Added | `+58 / -0` | `f6f5140` | Komponen tombol UI. |
| `frontend` | `frontend/lib/utils.ts` | Added | `+6 / -0` | `f6f5140` | Helper utilitas frontend. |
| `frontend` | `frontend/next.config.mjs` | Added | `+23 / -0` | `f6f5140`..`d4a7550` | Konfigurasi Next.js frontend. |
| `frontend` | `frontend/package.json` | Added | `+33 / -0` | `f6f5140`..`b1c9c05` | Manifest dependensi frontend. |
| `frontend` | `frontend/pnpm-lock.yaml` | Added | `+3519 / -0` | `f6f5140`..`3d7954a` | Lockfile pnpm frontend. |
| `frontend` | `frontend/pnpm-workspace.yaml` | Added | `+5 / -0` | `f6f5140` | Konfigurasi workspace pnpm frontend. |
| `frontend` | `frontend/postcss.config.mjs` | Added | `+8 / -0` | `f6f5140` | Konfigurasi PostCSS frontend. |
| `frontend` | `frontend/public/*` (18 berkas aset gambar/ikon) | Added | *(14 biner + 4 SVG: `+128 / -0`)* | `f6f5140` | Aset statis (`apple-icon.png`, `icon-dark-32x32.png`, `icon-light-32x32.png`, `icon.svg`, `images/beranda-books.png`, `images/beranda-document.png`, `images/beranda-medal.png`, `images/course-card.png`, `images/credential-card.png`, `images/hero-student.png`, `images/student-gateway-login-asset.svg`, `images/thesis-card.png`, `images/thesis-thinking.png`, `placeholder-logo.png`, `placeholder-logo.svg`, `placeholder-user.jpg`, `placeholder.jpg`, `placeholder.svg`). |
| `frontend` | `frontend/src/hooks/use-current-user.ts` | Added | `+37 / -0` | `6e8f14a`..`d422510` | Hook user aktif dari auth. |
| `frontend` | `frontend/src/lib/academic-targets.ts` | Added | `+13 / -0` | `6e8f14a`..`d422510` | Konstanta target akademik. |
| `frontend` | `frontend/src/lib/api.ts` | Added | `+101 / -0` | `6e8f14a`..`d422510` | Klien HTTP frontend ke gateway. |
| `frontend` | `frontend/src/services/auth-service.ts` | Added | `+59 / -0` | `6e8f14a`..`d422510` | Pemanggil endpoint auth gateway. |
| `frontend` | `frontend/src/services/judul-service.ts` | Added | `+30 / -0` | `6e8f14a`..`d422510` | Pemanggil endpoint judul gateway. |
| `frontend` | `frontend/src/services/khs-services.ts` | Added | `+93 / -0` | `f6f5140`..`d422510` | Pemanggil endpoint matkul/KHS gateway. |
| `frontend` | `frontend/src/services/microcred-service.ts` | Added | `+129 / -0` | `6e8f14a`..`d422510` | Pemanggil endpoint microcred gateway. |
| `frontend` | `frontend/src/types/khs.ts` | Added | `+79 / -0` | `f6f5140`..`d422510` | Tipe TypeScript data KHS. |
| `frontend` | `frontend/tsconfig.json` | Added | `+33 / -0` | `f6f5140` | Konfigurasi TypeScript frontend. |
| `docs` | *(tidak ada selisih net pada `26a284a..HEAD`)* | — | `0 / 0` | — | `docs/deploy-vercel.md` ditambah di `9a8c258` (+55) lalu dihapus di `0a23397` (-55). |
| `lainnya` | `.gitignore` | Modified | `+2 / -2` | `67a0880` | Memisahkan baris `*.log` dan `struktur_proyek*.txt` yang sebelumnya menyatu (`*.logstruktur_proyek*.txt`). |
| `lainnya` | `vercel.json` | Added | `+33 / -0` | `7f1407e` | Konfigurasi multi-service/rewrite Vercel (di luar stack Docker Compose lokal). |

> Catatan rincian 18 berkas di `frontend/public/`: `apple-icon.png`, `icon-dark-32x32.png`, `icon-light-32x32.png`, `icon.svg`, `images/beranda-books.png`, `images/beranda-document.png`, `images/beranda-medal.png`, `images/course-card.png`, `images/credential-card.png`, `images/hero-student.png`, `images/student-gateway-login-asset.svg`, `images/thesis-card.png`, `images/thesis-thinking.png`, `placeholder-logo.png`, `placeholder-logo.svg`, `placeholder-user.jpg`, `placeholder.jpg`, `placeholder.svg` (38 berkas non-`public` + 18 berkas `public` = **56 berkas** di kelompok `frontend`).

---

## 3. Pemeriksaan `docker-compose.yml`, `docker-compose.override.yml`, dan `Dockerfile` NGINX sejak V1

| Berkas | Berubah sejak V1 (`26a284a`)? | Commit Terakhir | Isi / Kondisi Terkait NGINX saat `HEAD` |
|---|---|---|---|
| `docker-compose.yml` | **Tidak berubah** | `ba3c081` (`2026-10-27 14:38:42 +0700`) | Service `nginx` tetap memakai `image: nginx:1.27-alpine` dan bind-mount `./gateway/nginx/nginx.conf:/etc/nginx/nginx.conf:ro`. Tidak memakai `build: ./gateway/nginx`. |
| `docker-compose.override.yml` | **Tidak berubah** | `ba3c081` (`2026-10-27 14:38:42 +0700`) | Hanya mengekspos port debug `microcred-api` (8000), `judul-api` (8001), `matkul` (3000), `auth-verifier` (8100), dan `pocketbase` (8090) pada `127.0.0.1`. |
| `gateway/nginx/Dockerfile` | **Berubah (baru ditambahkan)** | `d4a7550` (`2026-12-11 17:53:47 +0700`) | Berisi `FROM nginx:alpine`, `COPY nginx.conf /etc/nginx/nginx.conf`, `EXPOSE 80`, `CMD ["nginx", "-g", "daemon off;"]`. Hasil `git grep` menunjukkan berkas ini belum dirujuk oleh `docker-compose.yml` maupun skrip lain di repo. |

### Penjelasan Perbedaan Cara Build Image NGINX Dibanding Saat Uji Paper (V1)

1. **Saat uji paper (V1, `26a284a`)**: `gateway/nginx/Dockerfile` belum ada. Docker Compose tidak mem-build image NGINX sendiri, melainkan menarik langsung image upstream `nginx:1.27-alpine` dan menyuntikkan konfigurasi dari host melalui bind-mount `./gateway/nginx/nginx.conf:/etc/nginx/nginx.conf:ro`.
2. **Saat ini (`HEAD`, `d4a7550`) melalui `docker-compose.yml`**: Cara menjalankan/build pada `docker-compose.yml` **belum berubah** — karena `docker-compose.yml` tidak diedit untuk menggunakan `gateway/nginx/Dockerfile`, menjalankan `docker compose up` / `docker compose build` tetap memakai `image: nginx:1.27-alpine` + bind-mount `nginx.conf` persis seperti saat uji paper.
3. **Jika image dibangun langsung memakai `gateway/nginx/Dockerfile`** (misalnya di luar `docker-compose.yml` atau melalui compose override baru):
   - Image dibangun lokal (`docker build`) bukan memakai image upstream langsung.
   - Tag base image berubah dari versi terpin **`nginx:1.27-alpine`** (pada `docker-compose.yml`) menjadi tag mengambang **`nginx:alpine`** (pada `gateway/nginx/Dockerfile`), sehingga versi NGINX dan Alpine yang terpasang dapat bergeser mengikuti tag `:alpine` terbaru saat build.
   - `nginx.conf` di-bake ke dalam image (`COPY nginx.conf /etc/nginx/nginx.conf`) alih-alih di-bind-mount `:ro`, sehingga pembaruan konfigurasi memerlukan rebuild image.

---

## 4. Daftar Modifikasi Terhadap Sistem Asal

Sumber: `docs/baseline/*.patch` (perubahan lokal terhadap sistem asal `judul-ta` `294e094`, `matkul` `23e3a54`, `microcred` `6eba075`, yang sudah terintegrasi ke baseline awal di commit `99c9a62`) dan `git log` dari `99c9a62` sampai `HEAD` (`d4a7550`) pada jalur utama `main`.

| Modifikasi | Berkas | Commit | Alasan (dari pesan commit) | Dampak ke Antarmuka Eksternal Service |
|---|---|---|---|---|
| Mengubah `GROQ_MODEL` default dari `llama-3.1-8b-instant` menjadi `openai/gpt-oss-20b`. | `services/judul/config/settings.py` *(via `docs/baseline/judul-ta-local-changes.patch`)* | `99c9a62` | tidak tertulis | Kontrak HTTP `judul` tetap sama; keluaran rekomendasi judul bergantung pada model `openai/gpt-oss-20b`. |
| Mengubah `API_BASE_URL` frontend bawaan `judul` dari URL placeholder Railway ke `http://localhost:8000` (kemudian ke `8001` di `a96fcaf`). | `services/judul/frontend/assets/js/app.js` *(via `docs/baseline/judul-ta-local-changes.patch`)* | `99c9a62` | tidak tertulis | Tidak mengubah API backend `judul`; hanya mengarahkan frontend statis internal ke port lokal. |
| Memperbaiki format string error HTTP 500 pada `get_recommendations` (`detail=f"Terjadi kesalahan internal : {e}"`). | `services/judul/main.py` *(via `docs/baseline/judul-ta-local-changes.patch`)* | `99c9a62` | tidak tertulis | Payload error 500 `POST /recommendations` kini menyertakan teks pengecualian aktual `e` alih-alih string literal `"{e}"`. |
| Mengubah `worker.py` agar menjalankan RQ worker secara sinkron di main thread (`main()` bukan `asyncio.run` + `asyncio.to_thread`). | `services/microcred/src/workers/worker.py` *(via `docs/baseline/microcred-local-changes.patch`)* | `99c9a62` | tidak tertulis | Tidak mengubah kontrak API HTTP `microcred-api`; memengaruhi reliabilitas eksekusi job async pada worker. |
| Menambah `console.log` teks mentah KHS dan hasil ekstraksi AI pada upload KHS. | `services/matkul/app/api/khs/upload/route.ts` *(via `docs/baseline/matkul-local-changes.patch`)* | `99c9a62` | tidak tertulis | Tidak mengubah kontrak respons HTTP `/api/khs/upload`; menambah keluaran log stdout container. |
| Mengubah pesan error PDF kosong di extract panduan (`", perlu OCR"` dihapus) dan merapikan komentar di `rekomendasi/route.ts`. | `services/matkul/app/api/panduan/extract-upload/route.ts`, `services/matkul/app/api/rekomendasi/route.ts` *(via `docs/baseline/matkul-local-changes.patch`)* | `99c9a62` | tidak tertulis | Teks pesan `error` HTTP 400 pada `POST /api/panduan/extract-upload` sedikit berubah; skema JSON tetap sama. |
| Menaikkan `max_tokens` ekstraksi KHS dari `2000` menjadi `4000` pada `extractKhsFromText`. | `services/matkul/src/lib/openai.ts` *(via `docs/baseline/matkul-local-changes.patch`)* | `99c9a62` | tidak tertulis | Mengurangi risiko respons JSON ekstraksi KHS terpotong pada `POST /api/khs/upload`; skema respons tetap. |
| Menghapus `extractPanduanTextFromPBFile` & impor `PocketBase` dari helper ekstraksi panduan; menyesuaikan UI lokal `matkul` (nilai manual, halaman responsif, kartu kegiatan, `robots.txt` / `noindex`). | `services/matkul/src/lib/panduan-extract.ts`, `services/matkul/app/khs/*`, `services/matkul/app/layout.tsx`, `services/matkul/public/robots.txt`, `services/matkul/src/components/*` *(via `docs/baseline/matkul-local-changes.patch`)* | `99c9a62` | tidak tertulis | Tidak mengubah kontrak endpoint API `matkul` yang diproksi NGINX (`/api/matkul-recommender/*` -> `/api/*`); mengubah UI internal `matkul` dan memutus helper download panduan langsung dari PocketBase. |
| Membungkus ketiga service + PocketBase dalam container Docker Compose, menambah `Dockerfile` & `.dockerignore`, serta merapikan log `JUMLAH ROW` pada `upload/route.ts`. | `docker-compose.yml`, `infra/pocketbase/Dockerfile`, `services/judul/Dockerfile`, `services/judul/.dockerignore`, `services/matkul/Dockerfile`, `services/matkul/.dockerignore`, `services/microcred/.dockerignore`, `services/matkul/app/api/khs/upload/route.ts` | `bf3b4b0` | `docker compose stack for all three services` | Mengatur environment runtime container (seperti `PDFTOTEXT_PATH=/usr/bin/pdftotext` & `NEXT_PUBLIC_POCKETBASE_URL` di `matkul`); format respons endpoint tetap. |
| Menambah NGINX reverse proxy di `127.0.0.1:8080`, menghapus ekspos port host langsung dari backend di compose utama, dan me-rename compose bawaan Micro-cred menjadi `docker-compose.standalone.yml`. | `gateway/nginx/nginx.conf`, `docker-compose.yml`, `services/microcred/docker-compose.standalone.yml` | `a41de0e` | `add NGINX` | Menambahkan prefix gateway `/api/matkul-recommender/*`, `/api/judul-recommender/*`, `/api/micro-cred/*`, `/healthz`, batas `client_max_body_size`, dan menyatukan kebijakan CORS di NGINX (CORS upstream disembunyikan). |
| Memindahkan port `judul-api` dari `8000` ke `8001`, menambah `docker-compose.override.yml` untuk port debug, dan memperbarui `API_BASE_URL` JS internal `judul` ke `8001`. | `docker-compose.yml`, `docker-compose.override.yml`, `services/judul/frontend/assets/js/app.js` | `a96fcaf` | `memperbaiki crash antar port microcred dan judul` | Menghilangkan bentrok port `8000` antara `microcred-api` dan `judul-api` pada akses langsung/internal; URL lewat gateway (`8080`) tetap. |
| Menambah kolom identitas mahasiswa (`nim`, `faculty`, `study_program`) pada tabel `users` (migrasi Alembic `202610240001`), menjadikannya field wajib pada `RegisterRequest`, menyertakannya di `UserResponse`, serta mengecek duplikasi email/NIM. Juga menghapus 1 baris komentar di `infra/pocketbase/Dockerfile`. | `services/microcred/alembic/versions/202610240001_add_student_identity_to_users.py`, `services/microcred/src/infrastructure/db/models.py`, `services/microcred/src/api/schemas/auth.py`, `services/microcred/src/api/routes/auth.py`, `services/microcred/src/domain/services/auth_service.py`, `services/microcred/tests/*`, `infra/pocketbase/Dockerfile` | `3a8e827` | `merevisi tabel user` | **Breaking change** pada `POST /auth/register`: `full_name`, `nim`, `faculty`, `study_program` kini wajib (permintaan tanpa field tersebut mendapat `422`, NIM duplikat mendapat `409`). `UserResponse` pada register/login/`GET /auth/me` kini menyertakan `nim`, `faculty`, `study_program`. |
| Menambah service `auth-verifier` (JWT HS256 + RBAC role `admin` untuk tulis `/tracks` & `/questions`), mengaktifkan `auth_request /_auth` pada `nginx.conf`, dan membedakan error duplikasi NIM lewat nama constraint `ix_users_nim`. | `gateway/auth/*`, `gateway/nginx/nginx.conf`, `docker-compose.yml`, `docker-compose.override.yml`, `services/microcred/src/domain/services/auth_service.py`, `services/microcred/tests/unit/test_auth_service.py` | `ba3c081` | `auth jwt` | Seluruh endpoint di balik gateway (kecuali `/healthz`, `/api/micro-cred/auth/register`, `/api/micro-cred/auth/login`, `/api/micro-cred/health`, dan `OPTIONS`) kini **wajib token JWT valid** (`401`/`403` jika tidak lolos) dan menerima header injeksi `X-User-Id`, `X-User-Roles`, `X-User-Email`. Perbaikan `auth_service.py` mencegah email yang mengandung `"nim"` salah dilaporkan sebagai NIM duplikat. |
| Memperjelas dokumentasi aturan deteksi NIM duplikat oleh `ix_users_nim`. | `docs/baseline/README.md` | `9a92358` | `fix(microcred): detect duplicate NIM by constraint name` | Tidak ada dampak ke kode atau antarmuka service (hanya dokumentasi). |
| Menangkap error HTTP 403 Resend mode testing pada pengiriman email ringkasan Micro-cred. | `services/microcred/src/domain/services/summary_email.py` | `cb9ab01` | `perbaiki resend api` | Pesan kegagalan email saat Resend berada di testing mode menjadi lebih spesifik; endpoint & status error tetap. |
| Menerjemahkan teks markdown ringkasan asesmen Micro-cred ke bahasa Indonesia (`poin`, `Rincian Skor`, dll.). | `services/microcred/src/domain/services/summary_formatter.py`, `services/microcred/tests/unit/test_fusion_service.py` | `0a23397` | `memperbaiki tampilan hasil analisis micro cred (menambahkan card analisis AI) & translate hasil rekomendasi` | Struktur field JSON tetap, namun nilai string `summary` pada respons status/hasil asesmen Micro-cred berubah dari bahasa Inggris ke bahasa Indonesia. |
| Menyamakan model AI seluruh service ke `gpt-6-luna` via OpenAI-compatible API, menambah `OPENAI_BASE_URL`, menghapus `temperature` untuk model reasoning/fixed-temp, menaikkan `max_completion_tokens`, memperbaiki `safeJson` di `matkul`, serta menambah `gateway/nginx/Dockerfile`. | `gateway/nginx/Dockerfile`, `services/judul/config/settings.py`, `services/judul/requirements.txt`, `services/judul/services/ai_service.py`, `services/matkul/app/api/rekomendasi/route.ts`, `services/matkul/src/lib/openai.ts`, `services/microcred/src/core/config.py`, `services/microcred/src/libs/gpt_client.py` | `d4a7550` | `memperbaiki bug dan menyamakan model ai service` | Mengubah dependensi eksternal & kontrak perilaku AI ketiga service (`judul` tidak lagi memakai `GROQ_API_KEY`/`GROQ_MODEL`, melainkan `OPENAI_API_KEY`/`OPENAI_BASE_URL`/`OPENAI_MODEL` default `gpt-6-luna`; `matkul` & `microcred` beralih default dari `gpt-4o-mini` ke `gpt-6-luna`). Pada `matkul`, `safeJson` lebih toleran terhadap markdown fence dan gagal eksplisit jika respons AI kosong. |

---

## 5. Daftar Commit yang Mengubah Penyedia atau Model LLM (`Groq`, `GPT-4o-mini`, `GPT-6-Luna`)

### A. Pada Branch Utama (`main` — Jalur Baseline ke `HEAD`)

1. **Integrasi Patch Lokal Baseline — `99c9a623ff08c4ee464ddb402eba83f82362a622` (`99c9a62`, `2026-10-15 13:58:43 +0700`, `chore: import legacy services as baseline`)**
   - **`services/judul/config/settings.py`** *(tercatat di `docs/baseline/judul-ta-local-changes.patch`)*: Mengubah model penyedia **Groq** dari `llama-3.1-8b-instant` menjadi `openai/gpt-oss-20b`.
   - **`services/matkul/src/lib/openai.ts`** *(tercatat di `docs/baseline/matkul-local-changes.patch`)*: Mempertahankan default model OpenAI **`gpt-4o-mini`** (`process.env.OPENAI_MODEL || "gpt-4o-mini"`) dengan kenaikan `max_tokens` dari `2000` ke `4000`.
   - **Berkas baseline lain yang membawa konfigurasi LLM awal**: `services/matkul/app/api/rekomendasi/route.ts` (default `gpt-4o-mini`), `services/microcred/src/core/config.py` (default `gpt-4o-mini`), `services/judul/services/ai_service.py` (Groq client).

2. **Penyeragaman Model V2 — `d4a75507a458e03dead881e24e321cdbb07601e8` (`d4a7550`, `2026-12-11 17:53:47 +0700`, `memperbaiki bug dan menyamakan model ai service`)**
   - **`services/judul/config/settings.py`**: Mengganti penyedia **Groq** (`from groq import Groq`, `GROQ_API_KEY`, `GROQ_MODEL = "openai/gpt-oss-20b"`) ke client **OpenAI-kompatibel** (`from openai import OpenAI`, `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL` default **`gpt-6-luna`**).
   - **`services/judul/services/ai_service.py`**: Mengganti `_call_groq_api` menjadi `_call_openai_api` dan melewati parameter `temperature` untuk model `gpt-6`, `gpt-5`, `o1`, `o3`, `o4`.
   - **`services/judul/requirements.txt`**: Menambah paket `openai>=1.50.0`.
   - **`services/matkul/app/api/rekomendasi/route.ts`**: Menambah `OPENAI_BASE_URL`, mengganti default model dari **`gpt-4o-mini`** menjadi **`gpt-6-luna`**, memakai `max_completion_tokens: 16000`, `response_format: { type: "json_object" }`, serta mengkondisikan `temperature`.
   - **`services/matkul/src/lib/openai.ts`**: Menambah `OPENAI_BASE_URL`, mengganti default model dari **`gpt-4o-mini`** menjadi **`gpt-6-luna`**, memakai `max_completion_tokens: 16000`, `response_format: { type: "json_object" }`, serta mengkondisikan `temperature`.
   - **`services/microcred/src/core/config.py`**: Mengganti default `openai_model` dari **`gpt-4o-mini`** menjadi **`gpt-6-luna`**.
   - **`services/microcred/src/libs/gpt_client.py`**: Mengirim `max_completion_tokens: max(max_tokens, 4096)` tanpa `temperature` untuk model `gpt-6`, `gpt-5`, `o1`, `o3`, `o4`.

### B. Catatan Branch Remote Terpisah (`origin/feat/hackathon-superapp-gateway`, Tidak Di-merge ke `main`)

Sebagai catatan kelengkapan riwayat `git log --all`, pada branch remote terpisah `origin/feat/hackathon-superapp-gateway` (yang tidak di-merge ke `HEAD`) terdapat beberapa commit yang juga menyentuh penyedia/model LLM:
- **`73ec2bc`** (`2026-11-27 18:16:45 +0700`, `feat: update environment configurations and enhance deployment scripts`): Mengganti Groq -> OpenAI dan default model ke `gpt-6-luna` di `services/judul/config/settings.py`, `services/judul/services/ai_service.py`, `services/matkul/app/api/rekomendasi/route.ts`, `services/matkul/src/lib/openai.ts` (serta berkas `.env` / konfigurasi deploy pada branch tersebut).
- **`bf7aef8`** (`2026-11-27 22:17:23 +0700`) dan **`67f9429`** (`2026-11-27 22:55:47 +0700`): Penyesuaian parameter model dan pencatatan penggunaan token AI pada `services/judul/*`, `services/matkul/*`, dan `services/microcred/src/libs/gpt_client.py` di branch tersebut.

Branch `main` (`HEAD` = `d4a7550`) tidak memuat commit-commit dari `origin/feat/hackathon-superapp-gateway` tersebut dan menerapkan migrasi ke **`gpt-6-luna`** secara langsung melalui commit **`d4a7550`**.
