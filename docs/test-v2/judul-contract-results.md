# Hasil Uji Kontrak `judul` via Gateway (`judul-contract`)

## Metadata Eksekusi

- **Commit Hash (`git rev-parse HEAD`)**: `d4a75507a458e03dead881e24e321cdbb07601e8` (`d4a7550`, branch `main`)
- **Waktu Eksekusi**: `2026-12-14T08:57:14+07:00` s.d. `2026-12-14T09:16:00+07:00`
- **Model LLM Terkonfigurasi**: `judul=gpt-6-luna; matkul=gpt-6-luna; microcred=gpt-6-luna`
  - Penggunaan token: tidak tersedia di respons endpoint `judul` (`token_usage_note: "endpoint judul tidak mengembalikan penggunaan token; tidak tersedia"`).
- **Versi Image Container** (sesuai [run-meta.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/judul-contract/run-meta.json)):
  - `auth-verifier`: `superapp-auth-verifier` (`sha256:7135ee11ad5671593065a7dadca0f68919c1a393ae6fbe86bb70747266d064aa`)
  - `db`: `postgres:15.5` (`sha256:15b7f8dd3b75bc8f86ba8e875e92e560c03fd6314fe0a4d1315e169421aace01`)
  - `judul-api`: `superapp-judul-api` (`sha256:5efbc51683accf5e2d5e32b659a565f8f734bcba5d153853cd2ca30f9437dbb1`)
  - `matkul`: `superapp-matkul` (`sha256:8cefca6ff9c8621231f666faab0f7f20637cb5f1c303fad7bb65d8c41b326de7`)
  - `microcred-api`: `superapp-microcred-api` (`sha256:1717b3e3f2d62fa8b86f2bab1b2522dbc98888e8034fd36ed8cbdb952a1e3b76`)
  - `microcred-worker`: `superapp-microcred-worker` (`sha256:ed4a18fea1456518c2d073cbac9dc3c4306994b7c3caf2750b18243224911cd2`)
  - `nginx`: `nginx:1.27-alpine` (`sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10`)
  - `pocketbase`: `superapp-pocketbase` (`sha256:e62ff2c5bf89b3fac9718264ef11148dfb7576b8e83b14f68e955c1961f3de32`)
  - `redis`: `redis:7.2` (`sha256:0637954999d01b7c9ce9167db2da50656e2590d3b884f1c600c5f63bb6e6773c`)
- **Skrip & Data Mentah**:
  - Harness: [gateway/tests/v2/harness/](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/harness/) (`gateway.py`, `meta.py`, `results_io.py`, `safety.py`, `stats.py`, `judul_contract_run.py`, `judul_contract_summarize.py`)
  - Fixture: [judul-profiles.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/fixtures/judul-profiles.json)
  - Data mentah & agregat: [gateway/tests/v2/judul-contract/](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/judul-contract/) (`50` berkas `trial-*.json`, [trials.csv](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/judul-contract/trials.csv), [summary.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/judul-contract/summary.json), [run-meta.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/judul-contract/run-meta.json))

---

## 1. Spesifikasi Endpoint dan Skema Kontrak (`judul`)

Ditemukan dari [main.py](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/main.py), [schemas.py](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/models/schemas.py), [nginx.conf](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/nginx/nginx.conf), dan [judul-service.ts](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/frontend/src/services/judul-service.ts):

- **Endpoint Gateway**: `POST http://127.0.0.1:8080/api/judul-recommender/get-recommendations` (wajib header `Authorization: Bearer <JWT>`; diproksi NGINX ke `http://judul-api:8001/get-recommendations`, `proxy_read_timeout` `60 detik`).
- **Skema Request (`UserInput`)**:
  ```json
  { "interests": "<string>" }
  ```
- **Skema Respons (`RecommendationResponse`)**:
  - `rekomendasi`: `List[Recommendation]`
  - Tiap item `Recommendation`:
    - `judul`: `str`
    - `deskripsi`: `str`
    - `metodologi`: `str`
    - `keywords`: `List[str]` (default `[]`)
    - `referensi`: `List[Reference]` (default `[]`), tiap item `{ "sitasi": str, "link": str }`
- **Protokol Eksekusi**: 10 profil x 5 ulangan = **50 panggilan berurutan** (tanpa paralelisme), jeda `2,0 detik` antar permintaan, tanpa retry diam-diam, dengan pemantauan `AbortMonitor` (berhenti bila error rate `> 30%` pada 10 percobaan beruntun atau muncul error kuota).

---

## 2. Ringkasan Metrik Keseluruhan (`n = 50`)

Sumber: [summary.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/judul-contract/summary.json)

| Metrik | Nilai (`k / n` atau Estimasi) | Interval Kepercayaan 95% | Metode CI |
|---|---:|---|---|
| **Success rate** (HTTP `200` & skema valid) | **100,00%** (`50 / 50`) | `[92,87%, 100,00%]` (`[0,9287, 1,0000]`) | Wilson 95% |
| **Proporsi tepat 3 judul** | **100,00%** (`50 / 50`) | `[92,87%, 100,00%]` (`[0,9287, 1,0000]`) | Wilson 95% |
| **Proporsi HTTP `5xx`** | **0,00%** (`0 / 50`) | `[0,00%, 7,13%]` (`[0,0000, 0,0713]`) | Wilson 95% |
| **HTTP `200` memiliki `referensi`** | **100,00%** (`50 / 50`) | `[92,87%, 100,00%]` (`[0,9287, 1,0000]`) | Wilson 95% |
| **HTTP `200` seluruh referensinya fallback** | **100,00%** (`50 / 50`) | `[92,87%, 100,00%]` (`[0,9287, 1,0000]`) | Wilson 95% |
| **Latensi `p50` (semua HTTP / HTTP `200`)** | **19.289,9 milidetik** (`19,29 detik`) | `[18.366,2 milidetik; 20.520,0 milidetik]` *(rank 18–33, cakupan `96,72%`)* | Bebas distribusi (statistik terurut) |
| **Latensi `p95` (semua HTTP / HTTP `200`)** | **26.603,3 milidetik** (`26,60 detik`) | Batas bawah **`25.243,7 milidetik`** *(rank 44)*; batas atas **terbuka (`None`)** | Bebas distribusi (statistik terurut) |

> **Catatan CI `p95` pada `n = 50`**: Untuk `q = 0,95` dan `n = 50`, peluang seluruh 50 pengamatan berada di bawah `p95` adalah $0,95^{50} \approx 0,0769 > 0,025$, sehingga batas atas dua-sisi bebas distribusi pada tingkat kepercayaan 95% tidak tersedia (terbuka di atas nilai maksimum teramati `28.754,1 milidetik`).  
> **Catatan Referensi**: Pada seluruh `50 / 50` percobaan, setiap rekomendasi memuat 2 entri `referensi` (`6` per respons) yang valid secara skema `{sitasi, link}`, namun seluruhnya (`100%`) merupakan tautan pencarian fallback (`_get_fallback_references` ke Google Scholar dan Semantic Scholar) dan bukan hasil paper langsung dari Semantic Scholar API.

---

## 3. Rincian per Profil (`5` Ulangan per Profil)

Sumber: [trials.csv](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/judul-contract/trials.csv)

| Profil | Ulangan | HTTP `200` & Skema Valid | Tepat 3 Judul | Jumlah Referensi (Fallback) | Latensi Min (milidetik) | Latensi Median (milidetik) | Latensi Maks (milidetik) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `p01-cv` | 5 | 5 / 5 | 5 / 5 | 6 (6 fallback) di semua run | 18.635,4 | 21.341,4 | 28.754,1 |
| `p02-security` | 5 | 5 / 5 | 5 / 5 | 6 (6 fallback) di semua run | 17.607,2 | 18.383,9 | 23.285,9 |
| `p03-web` | 5 | 5 / 5 | 5 / 5 | 6 (6 fallback) di semua run | 16.990,3 | 17.839,0 | 19.188,3 |
| `p04-iot` | 5 | 5 / 5 | 5 / 5 | 6 (6 fallback) di semua run | 17.583,6 | 18.389,9 | 20.322,6 |
| `p05-nlp` | 5 | 5 / 5 | 5 / 5 | 6 (6 fallback) di semua run | 17.767,6 | 18.008,4 | 28.002,8 |
| `p06-data` | 5 | 5 / 5 | 5 / 5 | 6 (6 fallback) di semua run | 16.137,7 | 17.123,4 | 26.573,4 |
| `p07-mobile` | 5 | 5 / 5 | 5 / 5 | 6 (6 fallback) di semua run | 16.517,5 | 17.634,1 | 21.279,7 |
| `p08-game` | 5 | 5 / 5 | 5 / 5 | 6 (6 fallback) di semua run | 18.481,6 | 18.881,4 | 25.036,3 |
| `p09-recsys` | 5 | 5 / 5 | 5 / 5 | 6 (6 fallback) di semua run | 18.119,7 | 25.243,7 | 26.627,7 |
| `p10-short` | 5 | 5 / 5 | 5 / 5 | 6 (6 fallback) di semua run | 20.091,2 | 22.813,3 | 24.966,3 |
