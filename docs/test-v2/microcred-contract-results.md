# Hasil Uji Kontrak `services/microcred` (V2)

Dokumen ini merangkum hasil pengujian kontrak *end-to-end* layanan `microcred` melalui NGINX gateway (`http://127.0.0.1:8080`) menggunakan LLM nyata (`gpt-6-luna`) sesuai aturan pada [RULES.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/RULES.md).

## 1. Metadata Pengujian

- **Commit Hash**: `d4a75507a458e03dead881e24e321cdbb07601e8`
- **Waktu Mulai**: `2026-12-14T09:25:37+07:00` (`2026-12-14T02:25:37Z`)
- **Waktu Selesai**: `2026-12-14T09:33:43+07:00` (`2026-12-14T02:33:43Z`)
- **Model LLM**: `gpt-6-luna` (`judul`, `matkul`, `microcred`)
- **Versi Image Kontainer** (sesuai [run-meta.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/microcred-contract/run-meta.json)):
  - `auth-verifier`: `superapp-auth-verifier` (`sha256:7135ee11ad5671593065a7dadca0f68919c1a393ae6fbe86bb70747266d064aa`)
  - `db`: `postgres:15.5` (`sha256:15b7f8dd3b75bc8f86ba8e875e92e560c03fd6314fe0a4d1315e169421aace01`)
  - `judul-api`: `superapp-judul-api` (`sha256:5efbc51683accf5e2d5e32b659a565f8f734bcba5d153853cd2ca30f9437dbb1`)
  - `matkul`: `superapp-matkul` (`sha256:8cefca6ff9c8621231f666faab0f7f20637cb5f1c303fad7bb65d8c41b326de7`)
  - `microcred-api`: `superapp-microcred-api` (`sha256:1717b3e3f2d62fa8b86f2bab1b2522dbc98888e8034fd36ed8cbdb952a1e3b76`)
  - `microcred-worker`: `superapp-microcred-worker` (`sha256:ed4a18fea1456518c2d073cbac9dc3c4306994b7c3caf2750b18243224911cd2`)
  - `nginx`: `nginx:1.27-alpine` (`sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10`)
  - `pocketbase`: `superapp-pocketbase` (`sha256:e62ff2c5bf89b3fac9718264ef11148dfb7576b8e83b14f68e955c1961f3de32`)
  - `redis`: `redis:7.2` (`sha256:0637954999d01b7c9ce9167db2da50656e2590d3b884f1c600c5f63bb6e6773c`)
- **Skrip & Fixture**:
  - Runner: [microcred_contract_run.py](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/harness/microcred_contract_run.py)
  - Summarizer: [microcred_contract_summarize.py](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/harness/microcred_contract_summarize.py)
  - Fixture pola jawaban: [microcred-patterns.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/fixtures/microcred-patterns.json)
- **Data Mentah & Audit Log**:
  - 30 berkas JSON per siklus (`trial-c01-good.json` s.d. `trial-c30-short.json`) di [gateway/tests/v2/microcred-contract/](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/microcred-contract/)
  - Tabel agregat: [trials.csv](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/microcred-contract/trials.csv)
  - Ringkasan statistik: [summary.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/microcred-contract/summary.json)
  - Audit silang log kontainer: [log-audit.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/microcred-contract/log-audit.json)

## 2. Protokol Pengujian

Setiap siklus menjalankan alur penuh melalui gateway (`http://127.0.0.1:8080`):
1. Registrasi/login akun mahasiswa untuk memperoleh JWT.
2. `POST /api/microcred/assessments/start` (`track_slug: "backend-engineer"`).
3. `POST /api/microcred/assessments/{id}/submit` dengan 10 jawaban (3 pilihan ganda teori, 3 esai, 4 profil).
4. Polling `GET /api/microcred/assessments/{id}/status` hingga `status == "completed"` (batas 120 detik).
5. `GET /api/microcred/assessments/{id}/result` untuk mengambil `summary`, `score_breakdown`, `recommendations`, `rag_traces`, dan `degraded`.
6. Jeda `2,0` detik antar siklus, total **30 siklus berurutan** tanpa paralelisme, merotasi 4 pola jawaban: `good` (8 kali), `short` (8 kali), `empty` (7 kali), `irrelevant` (7 kali).

## 3. Ringkasan Hasil Keseluruhan ($N = 30$)

### 3.1 Proporsi Kontrak (Interval Kepercayaan Wilson 95%)

| Metrik | Jumlah ($k/n$) | Proporsi (%) | Interval Wilson 95% (%) |
|---|---:|---:|---:|
| Siklus selesai (`status == "completed"`) | 30 / 30 | 100,00% | [88,65%, 100,00%] |
| Rekomendasi 5–10 kursus | 29 / 30 | 96,67% | [83,33%, 99,41%] |
| Flag `degraded == true` | 27 / 30 | 90,00% | [74,38%, 96,54%] |
| `summary` memuat seluruh 4 penanda heading frontend | 30 / 30 | 100,00% | [88,65%, 100,00%] |
| Skoring esai gagal / fallback (dari `score_breakdown` + log `microcred-api`) | 0 / 30 | 0,00% | [0,00%, 11,35%] |
| **Skoring esai gagal tetapi `degraded == false`** | **0 / 30** | **0,00%** | **[0,00%, 11,35%]** |

Catatan:
- Satu siklus (`c09`, pola `good`) hanya mengembalikan `1` rekomendasi (`recs_5_to_10 = False`), namun tetap `completed` dengan `degraded = False`.
- Keempat penanda heading frontend (`Theory|Teori`, `Essay Quality|Kualitas Esai`, `Profile Alignment|Kesesuaian Profil`, `Readiness Assessment|Penilaian Kesiapan` sesuai [analysis-cards.tsx](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/frontend/components/microcred/analysis-cards.tsx)) ditemukan pada seluruh 30 siklus (versi bahasa Indonesia).

### 3.2 Latensi & Waktu Penyelesaian ($N = 30$)

| Metrik | Median / p50 | Interval 95% p50 | p95 | Interval 95% p95 |
|---|---:|---:|---:|---:|
| Waktu `submit` hingga `completed` (sisi klien) | 13,40 detik | [13,00 detik; 13,87 detik] | 19,77 detik | [14,19 detik; *terbuka*] |
| `processing_duration_ms` (dilaporkan server) | 21,0 milidetik | [21,0 milidetik; 24,0 milidetik] | 50,45 milidetik | [28,0 milidetik; *terbuka*] |

*(Nilai `processing_duration_ms` dari server hanya mengukur tahap akhir/fusion sebelum `completed_at`, sedangkan waktu end-to-end klien mencakup seluruh pipeline GPT + RAG + Fusion.)*

## 4. Hasil per Pola Jawaban

| Pola | $n$ | Selesai | Rekomendasi 5–10 | `degraded=true` | 4 Heading | Rentang Skor Esai (poin) | p50 Waktu Selesai (detik) | p95 Waktu Selesai (detik) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `good` | 8 | 8/8 | 7/8 [52,91%, 97,76%] | 5/8 [30,57%, 86,32%] | 8/8 | 271,10 – 276,15 | 13,50 | 24,18 |
| `short` | 8 | 8/8 | 8/8 [67,56%, 100,00%] | 8/8 [67,56%, 100,00%] | 8/8 | 116,50 – 133,50 | 13,89 | 14,36 |
| `empty` | 7 | 7/7 | 7/7 [64,57%, 100,00%] | 7/7 [64,57%, 100,00%] | 7/7 | 0,00 – 0,00 | 5,36 | 6,35 |
| `irrelevant` | 7 | 7/7 | 7/7 [64,57%, 100,00%] | 7/7 [64,57%, 100,00%] | 7/7 | 44,25 – 52,50 | 13,52 | 14,12 |

## 5. Analisis Khusus: `degraded=true`, Skoring Esai, dan Fallback

1. **Audit silang log `microcred-api` (30/30 `assessment_id` cocok)**:
   - Selama eksekusi otomatis runner, pemanggilan `docker compose logs --since` mengembalikan 0 baris, sehingga dilakukan pengambilan log pasca-uji (`docker compose logs --tail 1000 microcred-api`) yang berhasil mencocokkan **seluruh 30 `assessment_id`** (lihat [log-audit.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/microcred-contract/log-audit.json)).
   - Event `essay_scoring_completed` tercatat **30 kali** (1 per siklus), seluruhnya dengan `failed_count = 0`, `fallback_count = 0`, `hard_failed_count = 0`, dan `parse_error_count = 0`.
   - Pada siklus 1 (`good`, `07bcd5e5-4e63-4711-ba91-7f2c7302869e`), tercatat 2 warning `gpt_request_error` (`attempt: 1` *Server disconnected without sending a response* dan `attempt: 2` *Name or service not known*), yang kemudian berhasil pada percobaan ke-3 sehingga tidak memicu fallback.
   - Skor esai pada `score_breakdown.essay.score` mencerminkan pemisahan kualitas oleh LLM secara konsisten: `good` (`271,10–276,15` poin), `short` (`116,50–133,50` poin), `irrelevant` (`44,25–52,50` poin), dan `empty` (`0,00` poin).

2. **Temuan `essay_failed_and_not_degraded`**:
   - **0 dari 30 siklus** mengalami kegagalan/fallback skoring esai. Dengan demikian, pada pengujian V2 dengan `gpt-6-luna` ini tidak ditemukan siklus di mana skoring esai gagal namun `degraded=false`.

3. **Mengapa `degraded=true` muncul pada 27/30 siklus?**
   - Seluruh 27 siklus dengan `degraded=true` berkorespondensi 1-ke-1 dengan `rag_traces.degraded == true` dan event log `rag_fallback_activated` (`reason: "no_matches"`, 27/30 siklus).
   - Pada pola `short`, `empty`, dan `irrelevant` (skor teori `0,0` poin / level *foundation*), seluruh 22 siklus memicu `rag_fallback_activated` (`22/22`). Pada pola `good` (skor teori `200,0` poin), 5 dari 8 siklus juga memicu `rag_fallback_activated` karena filter/kueri RAG awal tidak menemukan kecocokan sebelum fallback diaktifkan.

## 6. Observasi `microcred-worker` vs `microcred-api`

Dari pemeriksaan log kontainer `microcred-worker` (`docker compose logs --tail 100 microcred-worker`, 20 baris):
- `microcred-worker` hanya mencatat bootstrap awal pada `01:50:18` (`worker_bootstrap`, `Listening on default, high...`) serta pembersihan registri rutin pada `01:50:18` dan `02:17:18`.
- **Tidak ada satu pun job yang dieksekusi oleh `microcred-worker`** selama 30 siklus pengujian (`02:25:37Z`–`02:33:43Z`).
- Seluruh rangkaian pipeline (`essay_scoring_completed`, `rag_retrieval_success`/`rag_fallback_activated`, `fusion_completed`) dieksekusi langsung di dalam proses `microcred-api` melalui FastAPI `BackgroundTasks` (konfigurasi `AUTO_PROCESS_JOBS=true`).

## 7. Ringkasan Data per Siklus

| Siklus | Pola | `assessment_id` | Status | Waktu (detik) | Rekomendasi | `degraded` | `rag_degraded` | Skor Esai (poin) | 4 Heading |
|---:|---|---|---|---:|---:|---|---|---:|---|
| 1 | `good` | `07bcd5e5-4e63-4711-ba91-7f2c7302869e` | completed | 25,438 | 5 | False | False | 271,10 | True |
| 2 | `short` | `6d7c0300-d55e-4017-aa09-a8d5d5d01df3` | completed | 14,455 | 10 | True | True | 125,75 | True |
| 3 | `empty` | `f68717d3-7afd-47a7-b5b6-b3bc7b80dccd` | completed | 5,338 | 10 | True | True | 0,00 | True |
| 4 | `irrelevant` | `a74df4f6-661d-41cb-9bfb-0409d435bef0` | completed | 13,656 | 5 | True | True | 44,25 | True |
| 5 | `good` | `3cd26255-dce8-4f90-a40b-5958d19e9bfe` | completed | 13,450 | 7 | True | True | 273,50 | True |
| 6 | `short` | `2aca20a8-86c3-41e3-8f37-d4102db7df64` | completed | 13,042 | 10 | True | True | 121,50 | True |
| 7 | `empty` | `24453af7-5bfe-4df5-9d0d-725a66c551e8` | completed | 5,123 | 10 | True | True | 0,00 | True |
| 8 | `irrelevant` | `d6a9c7bf-c64c-46b4-9683-a56fb57d99f1` | completed | 13,522 | 10 | True | True | 52,50 | True |
| 9 | `good` | `e2eb3ae6-7c97-48fa-bde2-20556086cb4e` | completed | 21,844 | 1 | False | False | 275,45 | True |
| 10 | `short` | `056bde22-cae5-4413-80a3-e6114aafd0d6` | completed | 13,869 | 7 | True | True | 130,50 | True |
| 11 | `empty` | `09203905-8fa7-4aab-864c-dd5e788d39e9` | completed | 5,358 | 10 | True | True | 0,00 | True |
| 12 | `irrelevant` | `fec86c71-3d9a-49f5-8641-b0b8ea3d7ae7` | completed | 12,278 | 8 | True | True | 47,75 | True |
| 13 | `good` | `12c1cdcb-5ef3-44e1-8733-54a794d51785` | completed | 13,532 | 10 | True | True | 275,05 | True |
| 14 | `short` | `2cb44ce6-aaa6-4b2f-9d91-be2491c6cd26` | completed | 13,325 | 10 | True | True | 116,50 | True |
| 15 | `empty` | `0d69b4f7-1b3b-44f9-91ad-d9c7512de0a6` | completed | 5,893 | 10 | True | True | 0,00 | True |
| 16 | `irrelevant` | `a9504d73-40d6-4cee-82d0-d63e410a3ffb` | completed | 12,849 | 10 | True | True | 48,25 | True |
| 17 | `good` | `322d5e8f-d352-40dd-b00e-fe5920736088` | completed | 13,028 | 6 | True | True | 276,15 | True |
| 18 | `short` | `1eb9ff75-d28e-447f-941b-6cd1307bff41` | completed | 14,102 | 7 | True | True | 133,50 | True |
| 19 | `empty` | `9c229bdf-0eb3-4ff4-a839-1389bbf9930b` | completed | 5,578 | 6 | True | True | 0,00 | True |
| 20 | `irrelevant` | `59a81660-bf4e-407f-b544-6f4a4a682a17` | completed | 14,156 | 10 | True | True | 48,00 | True |
| 21 | `good` | `1ca2bd5c-9028-48b2-a432-81ac46cfb203` | completed | 12,996 | 5 | False | False | 275,95 | True |
| 22 | `short` | `50eb4684-7f3d-4bab-8a70-945cb04695b0` | completed | 14,186 | 10 | True | True | 121,25 | True |
| 23 | `empty` | `605495fe-a95c-4491-95ce-160c203f5f6c` | completed | 5,359 | 8 | True | True | 0,00 | True |
| 24 | `irrelevant` | `28d1084b-2187-4b87-af92-9f55a923b9f1` | completed | 14,027 | 10 | True | True | 46,50 | True |
| 25 | `good` | `0bc88a63-ea37-495e-bc1b-8bbf9c29ed6c` | completed | 13,460 | 10 | True | True | 275,15 | True |
| 26 | `short` | `9f77bab2-2f41-4184-baaf-617dfe4716e4` | completed | 13,032 | 8 | True | True | 120,25 | True |
| 27 | `empty` | `4a4c6d83-783f-4257-9103-7508fa527390` | completed | 6,544 | 10 | True | True | 0,00 | True |
| 28 | `irrelevant` | `a6d01a0f-bf40-4343-bd13-9a694f0e9be0` | completed | 13,345 | 6 | True | True | 47,00 | True |
| 29 | `good` | `2615cf3c-f4a8-4945-bde6-2357728dff2f` | completed | 17,234 | 10 | True | True | 272,70 | True |
| 30 | `short` | `4f2421d4-c8da-4f3d-8d4f-3410c08e498b` | completed | 13,906 | 10 | True | True | 129,25 | True |
