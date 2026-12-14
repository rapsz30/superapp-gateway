# Laporan Uji Kegagalan Penyedia LLM Serentak (`fault-llm`)

Dokumen ini merangkum hasil pengujian kegagalan penyedia LLM yang terjadi bersamaan pada ketiga service (`judul`, `matkul`, `microcred`) melalui NGINX gateway (`http://127.0.0.1:8080`) tanpa memakai API berbayar, sesuai [RULES.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/RULES.md) dan format [fault-injection-results.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/fault-injection-results.md).

## 1. Metadata Pengujian

- **Commit Hash**: `d4a75507a458e03dead881e24e321cdbb07601e8`
- **Waktu Mulai**: `2026-12-14T10:30:31+07:00`
- **Waktu Selesai**: `2026-12-14T10:41:00+07:00`
- **Model LLM (konfigurasi kontainer)**: `gpt-6-luna` (selama uji diarahkan ke `mock-llm:8000/v1`)
- **Versi Image Kontainer** (sesuai [summary-fault-llm.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/fault-llm/summary-fault-llm.json)):
  - `auth-verifier`: `superapp-auth-verifier` (`sha256:7135ee11ad5671593065a7dadca0f68919c1a393ae6fbe86bb70747266d064aa`)
  - `db`: `postgres:15.5` (`sha256:15b7f8dd3b75bc8f86ba8e875e92e560c03fd6314fe0a4d1315e169421aace01`)
  - `judul-api`: `superapp-judul-api` (`sha256:5efbc51683accf5e2d5e32b659a565f8f734bcba5d153853cd2ca30f9437dbb1`)
  - `matkul`: `superapp-matkul` (`sha256:8cefca6ff9c8621231f666faab0f7f20637cb5f1c303fad7bb65d8c41b326de7`)
  - `microcred-api`: `superapp-microcred-api` (`sha256:1717b3e3f2d62fa8b86f2bab1b2522dbc98888e8034fd36ed8cbdb952a1e3b76`)
  - `microcred-worker`: `superapp-microcred-worker` (`sha256:ed4a18fea1456518c2d073cbac9dc3c4306994b7c3caf2750b18243224911cd2`)
  - `mock-llm`: `superapp-mock-llm` (`sha256:b3c9f82db900e990e0276e2f14d6ec1658d100e2eb5b2e19b0354e030881b6f5`)
  - `nginx`: `nginx:1.27-alpine` (`sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10`)
  - `pocketbase`: `superapp-pocketbase` (`sha256:e62ff2c5bf89b3fac9718264ef11148dfb7576b8e83b14f68e955c1961f3de32`)
  - `redis`: `redis:7.2` (`sha256:0637954999d01b7c9ce9167db2da50656e2590d3b884f1c600c5f63bb6e6773c`)
- **Berkas Uji & Data Mentah**:
  - Mock LLM Server: [server.py](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/fault/mock-llm/server.py), [Dockerfile](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/fault/mock-llm/Dockerfile)
  - Compose Override: [docker-compose.mock-llm.yml](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/fault/docker-compose.mock-llm.yml)
  - Runner: [run_fault_llm.py](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/fault-llm/run_fault_llm.py)
  - Data mentah per skenario (`scenario-timeout.json`, `scenario-http_429.json`, `scenario-http_500.json`, `scenario-invalid_json.json`, `scenario-empty.json`, `scenario-unreachable.json`) dan [fault-llm-results.csv](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/fault-llm/fault-llm-results.csv).

## 2. Pemeriksaan Mekanisme Panggilan LLM & `OPENAI_BASE_URL`

| Service | Berkas Klien LLM | Pustaka / Cara Panggil | Dukungan `OPENAI_BASE_URL` via Environment | Timeout & Retry Default |
|---|---|---|---|---|
| `judul` | [ai_service.py](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/ai_service.py#L15-L73), [settings.py](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/config/settings.py#L14-L39) | SDK Python `openai.OpenAI(api_key=..., base_url=...)` | **Ya** (`os.getenv("OPENAI_BASE_URL")`) | Default SDK (`timeout=600 detik`, `max_retries=2`); NGINX `proxy_read_timeout` `60 detik` |
| `matkul` | [openai.ts](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/matkul/src/lib/openai.ts#L3-L7), [rekomendasi/route.ts](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/matkul/app/api/rekomendasi/route.ts#L9-L12) | SDK Node `new OpenAI({ apiKey, baseURL })` | **Ya** (`process.env.OPENAI_BASE_URL`) | Default SDK (`timeout=600 detik`, `maxRetries=2`); NGINX `proxy_read_timeout` `120 detik` |
| `microcred` | [gpt_client.py](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/microcred/src/libs/gpt_client.py#L68-L200), [config.py](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/microcred/src/core/config.py#L46-L60) | `httpx.AsyncClient(timeout=self.timeout).post(...)` langsung | **Ya** (`validation_alias="OPENAI_BASE_URL"`) | `gpt_timeout_seconds=60` detik, `gpt_max_retries=3` (backoff 1 detik, 2 detik) |

Karena ketiga service mendukung `OPENAI_BASE_URL` lewat environment variable, pengalihan trafik ke container `mock-llm` dilakukan sepenuhnya melalui [docker-compose.mock-llm.yml](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/fault/docker-compose.mock-llm.yml) tanpa mengubah satu baris pun kode aplikasi.

## 3. Tabel Hasil 6 Skenario Gangguan Serentak

Seluruh skenario dijalankan ke ketiga service secara bersamaan via gateway (`http://127.0.0.1:8080`). Pada seluruh skenario, tidak ada stack trace mentah yang bocor ke respons klien (`readable_error = True` pada semua galat HTTP `judul` dan `matkul`).

| Skenario | `judul` (`POST /get-recommendations`) | `matkul` (`POST /rekomendasi`) | `microcred` (Asesmen Penuh) | `/healthz`, `/tracks`, & `judul_root` | Waktu Pulih (`judul` / `matkul` / `microcred`) |
|---|---|---|---|---|---|
| **`timeout`** (mock tunggu `130 detik`) | `HTTP 504` (`60.125,11 milidetik`)<br>`{"detail":"Layanan tidak tersedia"}` | `HTTP 504` (`120.094,61 milidetik`)<br>`{"detail":"Layanan tidak tersedia"}` | `status="submitted"` (`261.492,14 milidetik`), `degraded=False`, `essay=None` (masih berproses) | `/healthz`: `200`, `/tracks`: `200`, **`judul_root`: `504` (`60.004,54 milidetik`)** | Total `70.954,63 milidetik`<br>`judul`: **False** (`504` pada `61.077,76 milidetik`), `matkul`: `161,21 milidetik`, `microcred`: `9.703,28 milidetik` |
| **`http_429`** (mock `429`) | `HTTP 500` (`58.831,21 milidetik`)<br>`{"detail":"Terjadi kesalahan internal : Error code: 429 ..."}` | `HTTP 500` (`1.338,20 milidetik`)<br>`{"error":"429 Mock rate limit exceeded..."}` | `status="completed"` (`16.329,38 milidetik`), **`degraded=True`**, `essay=181,44` poin (fallback) | `/healthz`: `200`, `/tracks`: `200`, `judul_root`: `200` | Total `10.421,13 milidetik`<br>`judul`: `2.200,66 milidetik`, `matkul`: `30,31 milidetik`, `microcred`: `8.182,45 milidetik` |
| **`http_500`** (mock `500`) | `HTTP 500` (`1.303,05 milidetik`)<br>`{"detail":"Terjadi kesalahan internal : Error code: 500 ..."}` | `HTTP 500` (`1.367,81 milidetik`)<br>`{"error":"500 Mock internal server error..."}` | `status="completed"` (`17.160,30 milidetik`), **`degraded=True`**, `essay=181,44` poin (fallback) | `/healthz`: `200`, `/tracks`: `200`, `judul_root`: `200` | Total `9.303,76 milidetik`<br>`judul`: `1.729,08 milidetik`, `matkul`: `24,44 milidetik`, `microcred`: `7.544,93 milidetik` |
| **`invalid_json`** (`200` + `NOT_VALID_JSON{{{`) | `HTTP 400` (`25,27 milidetik`)<br>`{"detail":"Expecting value: line 1 column 1 (char 0)"}` | `HTTP 500` (`40,34 milidetik`)<br>`{"error":"Unexpected token 'N'..."}` | `status="completed"` (`6.158,78 milidetik`), **`degraded=True`**, `essay=0,00` poin | `/healthz`: `200`, `/tracks`: `200`, `judul_root`: `200` | Total `11.641,98 milidetik`<br>`judul`: `1.288,67 milidetik`, `matkul`: `26,01 milidetik`, `microcred`: `10.320,94 milidetik` |
| **`empty`** (`200` + body kosong) | `HTTP 400` (`66,68 milidetik`)<br>`{"detail":"Expecting value: line 1 column 1 (char 0)"}` | `HTTP 500` (`92,04 milidetik`)<br>`{"error":"Unexpected end of JSON input"}` | `status="completed"` (`7.593,41 milidetik`), **`degraded=True`**, `essay=0,00` poin | `/healthz`: `200`, `/tracks`: `200`, `judul_root`: `200` | Total `9.724,75 milidetik`<br>`judul`: `1.681,65 milidetik`, `matkul`: `50,01 milidetik`, `microcred`: `7.970,75 milidetik` |
| **`unreachable`** (`mock-llm` dihentikan) | `HTTP 500` (`17.383,79 milidetik`)<br>`{"detail":"Terjadi kesalahan internal : Connection error."}` | `HTTP 500` (`17.352,46 milidetik`)<br>`{"error":"Connection error."}` | `status="completed"` (`68.580,96 milidetik`), **`degraded=True`**, `essay=181,44` poin (fallback) | `/healthz`: `200`, `/tracks`: `200`, `judul_root`: `200` (`16.722,30 milidetik` tertahan) | Total `18.186,64 milidetik`<br>`judul`: `1.807,31 milidetik`, `matkul`: `149,13 milidetik`, `microcred`: `8.838,21 milidetik` |

## 4. Analisis Temuan Utama

1. **Isolasi Gateway & Rute Non-LLM**:
   - `GET /healthz`, `GET /api/micro-cred/tracks`, dan `GET /api/micro-cred/health` selalu mengembalikan `HTTP 200` pada **6/6 skenario** (100% terisolasi dari gangguan LLM).
   - Sebaliknya, `GET /api/judul-recommender/` (`judul_root`) **tidak terisolasi** saat `judul-api` memanggil LLM: pada skenario `timeout`, `judul_root` ikut terkena `HTTP 504` (`60.004,54 milidetik`), dan pada `unreachable`, `judul_root` tertahan `16.722,30 milidetik` sebelum merespons `200`. Penyebabnya adalah pemanggilan sinkron `OpenAI` SDK di dalam worker tunggal `judul-api` yang memblokir event loop/thread.
2. **Perilaku Fallback & Flag `degraded` pada `microcred`**:
   - Pada `http_429`, `http_500`, dan `unreachable`, `microcred` menyelesaikan asesmen dengan `degraded=True` dan skor esai fallback rule-based `181,44` poin.
   - Pada `invalid_json` dan `empty`, `microcred` juga menyetel `degraded=True`, namun skor esai tercatat `0,00` poin karena exception `JSONDecodeError` saat parsing body HTTP `200` bukan JSON memicu jalur kegagalan berbeda dari `GPTClientError`.
   - Pada `timeout`, `microcred` belum selesai dalam jendela polling `260 detik` (`status="submitted"`, `degraded=False`) karena kombinasi `gpt_timeout_seconds=60` detik × `gpt_max_retries=3` pada 3 soal esai.
3. **Pemulihan Stack**:
   - Setelah `mock-llm` dinormalkan ke mode `ok`, `matkul` pulih paling cepat (`24,44–161,21 milidetik`), `microcred` pulih dalam `7,54–10,32 detik` (termasuk siklus asesmen penuh), dan `judul` pulih dalam `1,29–2,20 detik` pada 5 skenario (kecuali tepat setelah `timeout`, karena worker `judul-api` masih menyelesaikan sisa retry `OpenAI` SDK dari panggilan yang menggantung).
   - Setelah seluruh uji selesai, override dihapus dan stack normal dipulihkan (`9/9` container `healthy` dalam `11,98 detik`).
