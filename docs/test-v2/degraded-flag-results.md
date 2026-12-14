# Data Uji Flag `degraded` dengan RAG Lancar (`degraded-flag`)

Dokumen ini menyajikan angka hasil eksekusi pengujian flag `degraded` pada `services/microcred` melalui NGINX gateway (`http://127.0.0.1:8080`) menggunakan compose override [docker-compose.mock-llm.yml](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/fault/docker-compose.mock-llm.yml), sesuai [RULES.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/RULES.md) dan catatan mekanisme kode di [degraded-flag-notes.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/degraded-flag-notes.md).

## 1. Metadata Pengujian

- **Commit Hash**: `d4a75507a458e03dead881e24e321cdbb07601e8`
- **Waktu Mulai**: `2026-12-14T13:47:38+07:00`
- **Waktu Selesai**: `2026-12-14T13:56:23+07:00`
- **Model LLM (konfigurasi kontainer)**: `gpt-6-luna` (selama uji diarahkan ke `mock-llm:8000/v1`)
- **Versi Image Kontainer** (sesuai [summary.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/degraded-flag/summary.json)):
  - `auth-verifier`: `superapp-auth-verifier` (`sha256:7135ee11ad5671593065a7dadca0f68919c1a393ae6fbe86bb70747266d064aa`)
  - `db`: `postgres:15.5` (`sha256:15b7f8dd3b75bc8f86ba8e875e92e560c03fd6314fe0a4d1315e169421aace01`)
  - `judul-api`: `superapp-judul-api` (`sha256:5efbc51683accf5e2d5e32b659a565f8f734bcba5d153853cd2ca30f9437dbb1`)
  - `matkul`: `superapp-matkul` (`sha256:8cefca6ff9c8621231f666faab0f7f20637cb5f1c303fad7bb65d8c41b326de7`)
  - `microcred-api`: `superapp-microcred-api` (`sha256:1717b3e3f2d62fa8b86f2bab1b2522dbc98888e8034fd36ed8cbdb952a1e3b76`)
  - `microcred-worker`: `superapp-microcred-worker` (`sha256:ed4a18fea1456518c2d073cbac9dc3c4306994b7c3caf2750b18243224911cd2`)
  - `mock-llm`: `superapp-mock-llm` (`sha256:a9d34fdc4cdfb2187eac289db2a3b60be77e1f394941bfcd2b9e5a09a21a0cbd`)
  - `nginx`: `nginx:1.27-alpine` (`sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10`)
  - `pocketbase`: `superapp-pocketbase` (`sha256:e62ff2c5bf89b3fac9718264ef11148dfb7576b8e83b14f68e955c1961f3de32`)
  - `redis`: `redis:7.2` (`sha256:0637954999d01b7c9ce9167db2da50656e2590d3b884f1c600c5f63bb6e6773c`)
- **Skrip & Data Mentah**:
  - Runner: [run_degraded_flag.py](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/degraded-flag/run_degraded_flag.py)
  - Data mentah per run (`22` berkas `run-<skenario>-r*.json`), [runs.csv](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/degraded-flag/runs.csv), [summary.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/degraded-flag/summary.json).

## 2. Track, Pola Jawaban, & Baseline RAG

- **Track**: `backend-engineer`
- **Input deterministik pola `good`**:
  - Teori Q1–Q3: jawaban benar (`C`, `C`, `C`) $\rightarrow$ skor teori `300,0 / 300,0` poin (`100,0%`).
  - Esai Q4–Q6: pola `good` dari [microcred-patterns.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/fixtures/microcred-patterns.json).
  - Profil Q7–Q10 (disamakan dengan profil `c01`): `project_count=3`, konteks `['personal', 'kampus']`, target teknologi `['kubernetes', 'docker', 'gcp']`, durasi `Any duration` (`D`), pembayaran `Paid & Free` (`C`) $\rightarrow$ skor profil `340,0 / 400,0` poin (`85,0%`).
- **Hasil baseline `mock-llm` mode `ok` (`n = 2`)**:
  - Run 1 & Run 2: `status=completed`, `degraded=False`, `rag_traces.degraded=False`, `readiness_tier=advanced`, `essay_score=240,0` poin, `n_recommendations=5`.
  - Seluruh baseline menghasilkan `rag_traces.degraded = False` (`0/2` degraded).

## 3. Jumlah Kejadian Khusus: Skoring Esai Gagal tetapi `degraded=false` dan `rag_traces.degraded=false`

| Skenario | $n$ | Skoring Esai Gagal | `degraded=true` | `rag_traces.degraded=true` | Skoring Esai Gagal tetapi `degraded=false` & `rag_traces.degraded=false` |
|---|---:|---:|---:|---:|---:|
| `baseline_ok` | 2 | 0 / 2 | 0 / 2 | 0 / 2 | **0 / 2** |
| `http_429` | 5 | 5 / 5 (`failed_count=3`, `fallback_count=3`) | 5 / 5 [56,55%, 100,00%] | 0 / 5 [0,00%, 43,45%] | **0 / 5** [0,00%, 43,45%] |
| `http_500` | 5 | 5 / 5 (`failed_count=3`, `fallback_count=3`) | 5 / 5 [56,55%, 100,00%] | 0 / 5 [0,00%, 43,45%] | **0 / 5** [0,00%, 43,45%] |
| `unreachable` | 5 | 5 / 5 (`failed_count=3`, `fallback_count=3`) | 5 / 5 [56,55%, 100,00%] | 0 / 5 [0,00%, 43,45%] | **0 / 5** [0,00%, 43,45%] |
| `invalid_json` | 5 | 5 / 5 (`unexpected_error`, `essay=0,0` poin) | 5 / 5 [56,55%, 100,00%] | 0 / 5 [0,00%, 43,45%] | **0 / 5** [0,00%, 43,45%] |
| **Total Gangguan (`4 x 5`)** | **20** | **20 / 20** | **20 / 20** [83,89%, 100,00%] | **0 / 20** [0,00%, 16,11%] | **0 / 20** [0,00%, 16,11%] |

## 4. Data Mentah per Run (`N = 22`)

Sumber: [runs.csv](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/degraded-flag/runs.csv)

| Urutan | Skenario | Repetisi | `assessment_id` | Status | Waktu (detik) | `degraded` | `rag_traces.degraded` | Skor Esai (poin) | Log `microcred-api` (`failed_count` / `fallback_count` / Event) | Rekomendasi |
|---:|---|---:|---|---|---:|---|---|---:|---|---:|
| 1 | `baseline_ok` | 1 | `fb2a9d95-2af0-45a2-b70d-28e9ccdc17e2` | completed | 5,930 | False | False | 240,00 | `0` / `0` (`essay_scoring_completed`) | 5 |
| 2 | `baseline_ok` | 2 | `b029f695-fd1b-4849-a7bb-6ea4cf989d19` | completed | 5,111 | False | False | 240,00 | `0` / `0` (`essay_scoring_completed`) | 5 |
| 3 | `http_429` | 1 | `4dfcfede-9221-4efa-9b11-a3a5ab84a944` | completed | 15,378 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 4 | `http_429` | 2 | `8a92b430-4fd9-43e3-a706-8e24a66bedb0` | completed | 14,695 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 5 | `http_429` | 3 | `d282218c-5eb0-4ee6-8cb2-56612d94c60d` | completed | 14,224 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 6 | `http_429` | 4 | `0642fd5a-6783-487f-b644-040719c2a9fd` | completed | 14,102 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 7 | `http_429` | 5 | `097b3ad4-c93b-4435-b70c-4a4838b1681e` | completed | 13,840 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 8 | `http_500` | 1 | `dd846247-db26-4412-91be-d0f99fe34ac6` | completed | 14,250 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 9 | `http_500` | 2 | `52206066-3903-4eb4-86b8-960e527a62e1` | completed | 14,771 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 10 | `http_500` | 3 | `5941b915-a56c-4169-aa02-cba5236234a2` | completed | 14,856 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 11 | `http_500` | 4 | `01c8662c-fc53-4a8a-bbf5-d675919abfda` | completed | 14,207 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 12 | `http_500` | 5 | `1fa39060-c603-462e-abc7-3540bae85a07` | completed | 14,281 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 13 | `unreachable` | 1 | `671f0ade-d8b3-4532-8f53-82824380e1f6` | completed | 47,295 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 14 | `unreachable` | 2 | `5474b59f-862f-42ce-a013-9a68687a5936` | completed | 46,914 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 15 | `unreachable` | 3 | `8cac44c4-51b5-466d-847b-511e9eb9d2ef` | completed | 47,305 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 16 | `unreachable` | 4 | `4db22895-fad5-4111-8ba7-c27a71e12ce4` | completed | 48,194 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 17 | `unreachable` | 5 | `cf928d39-2dd4-433d-be59-bfebe2011eaf` | completed | 46,145 | True | False | 181,44 | `3` / `3` (`essay_scoring_completed`) | 5 |
| 18 | `invalid_json` | 1 | `841a061f-c8ea-46b0-8da7-a6cfdef179b5` | completed | 4,979 | True | False | 0,00 | `essay_scoring_completed` tidak ada; `essay_scoring_unexpected_error` + `pipeline_job_failed` (`fallback_count=0`) | 5 |
| 19 | `invalid_json` | 2 | `13229230-72db-47e8-973c-b430add68ada` | completed | 4,677 | True | False | 0,00 | `essay_scoring_completed` tidak ada; `essay_scoring_unexpected_error` + `pipeline_job_failed` (`fallback_count=0`) | 5 |
| 20 | `invalid_json` | 3 | `8dcdb9d1-c498-42ca-a785-f8c9ff713f04` | completed | 5,121 | True | False | 0,00 | `essay_scoring_completed` tidak ada; `essay_scoring_unexpected_error` + `pipeline_job_failed` (`fallback_count=0`) | 5 |
| 21 | `invalid_json` | 4 | `b74cf51b-43ef-4446-989a-1413d94ee2a0` | completed | 4,588 | True | False | 0,00 | `essay_scoring_completed` tidak ada; `essay_scoring_unexpected_error` + `pipeline_job_failed` (`fallback_count=0`) | 5 |
| 22 | `invalid_json` | 5 | `780e7632-debe-4c32-a327-516bd919a298` | completed | 4,866 | True | False | 0,00 | `essay_scoring_completed` tidak ada; `essay_scoring_unexpected_error` + `pipeline_job_failed` (`fallback_count=0`) | 5 |
