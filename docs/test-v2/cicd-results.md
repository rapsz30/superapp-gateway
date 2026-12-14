# Laporan Pengujian Pipeline CI/CD (`cicd`)

Dokumen ini merangkum analisis trigger dan target workflow CI/CD, riwayat eksekusi GitHub Actions melalui `gh` CLI (Bagian A), status permintaan cold start (Bagian B), serta simulasi cacat sengaja pada branch sementara `test/cicd-defect-1` (Bagian C), sesuai protokol [RULES.md](./RULES.md).

---

## 1. Metadata Pengujian

| Atribut | Nilai Tercatat |
|---|---|
| Commit hash dasar (`git rev-parse HEAD`) | `b0ccd415c1443c21e504c1ac28e958838c0f1713` |
| Tanggal dan jam tercatat (`recorded_at`) | `2026-12-14T14:55:56+07:00` |
| Model LLM dikonfigurasi (`judul` / `matkul` / `microcred`) | `gpt-6-luna` *(tidak dipanggil oleh pipeline CI/CD)* |
| Image `auth-verifier` | `superapp-auth-verifier` (`sha256:7135ee11ad5671593065a7dadca0f68919c1a393ae6fbe86bb70747266d064aa`) |
| Image `db` | `postgres:15.5` (`sha256:15b7f8dd3b75bc8f86ba8e875e92e560c03fd6314fe0a4d1315e169421aace01`) |
| Image `judul-api` | `superapp-judul-api` (`sha256:5efbc51683accf5e2d5e32b659a565f8f734bcba5d153853cd2ca30f9437dbb1`) |
| Image `matkul` | `superapp-matkul` (`sha256:8cefca6ff9c8621231f666faab0f7f20637cb5f1c303fad7bb65d8c41b326de7`) |
| Image `microcred-api` | `superapp-microcred-api` (`sha256:1717b3e3f2d62fa8b86f2bab1b2522dbc98888e8034fd36ed8cbdb952a1e3b76`) |
| Image `microcred-worker` | `superapp-microcred-worker` (`sha256:ed4a18fea1456518c2d073cbac9dc3c4306994b7c3caf2750b18243224911cd2`) |
| Image `nginx` | `nginx:1.27-alpine` (`sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10`) |
| Image `pocketbase` | `superapp-pocketbase` (`sha256:e62ff2c5bf89b3fac9718264ef11148dfb7576b8e83b14f68e955c1961f3de32`) |
| Image `redis` | `redis:7.2` (`sha256:0637954999d01b7c9ce9167db2da50656e2590d3b884f1c600c5f63bb6e6773c`) |
| Berkas data mentah & log | [gateway/tests/v2/cicd/](../../gateway/tests/v2/cicd/) ([run-meta.json](../../gateway/tests/v2/cicd/run-meta.json)) |

---

## 2. Trigger dan Target Deploy Tiap Workflow

| Workflow | Berkas | Pemicu (*Trigger*) | Target / Aksi Keluar | Risiko Branch Selain `main` / Server Nyata |
|---|---|---|---|---|
| **CI Utama** (`CI`) | [ci.yml](../../.github/workflows/ci.yml) | `push` (`main`), `pull_request` (`main`), `workflow_dispatch` | Validasi Compose/NGINX/YAML (`validate`), unit/integrasi `pytest` Micro-cred (`test-microcred`), build 6 image **tanpa push** (`build`: `push: false`, `load: false`), serta stack Compose lokal + [smoke.sh](../../gateway/ci/smoke.sh) (`smoke`). | **Tidak** melakukan push atau deploy ke mana pun. `push` ke branch non-`main` tidak memicu `CI` otomatis. |
| **CD** (`CD`) | [cd.yml](../../.github/workflows/cd.yml) | `push` tag `v*`, `workflow_dispatch` | Membangun dan mendorong (`push: true`) 6 image (`microcred-api`, `microcred-worker`, `judul-api`, `matkul`, `pocketbase`, `auth-verifier`) ke **GitHub Container Registry** (`ghcr.io/<owner>/superapp-<service>`). | **Tidak mengenai server nyata** (tanpa SSH/VM/K8s), **namun dapat terpicu dari branch selain `main`**: `workflow_dispatch` bisa dijalankan pada branch apa pun (`github.ref_name` pada baris 72) dan tag `v*` tidak dibatasi ke commit pada `main`. |
| **CI Micro-cred** (`CI`) | [services/microcred/.github/workflows/ci.yml](../../services/microcred/.github/workflows/ci.yml) | `push` (`main`), `pull_request` (semua branch) | `lint-and-test` (`ruff`, `pytest`, `export_openapi.py`) dan `integration-tests` (*placeholder*). | Tidak melakukan publish maupun deploy. |

---

## 3. Bagian A — Riwayat Pipeline (`gh` CLI)

Data diambil dari repositori `rapsz30/superapp-gateway` menggunakan `gh run list` dan `gh run view --json jobs` ([gh-runs-all.json](../../gateway/tests/v2/cicd/gh-runs-all.json), [gh-runs-detailed.json](../../gateway/tests/v2/cicd/gh-runs-detailed.json), [gh-runs-summary.csv](../../gateway/tests/v2/cicd/gh-runs-summary.csv), [gh-history-summary.json](../../gateway/tests/v2/cicd/gh-history-summary.json)):

### 3.1 Ringkasan Agregat

| Metrik | Nilai |
|---|---|
| Jumlah run total | **13** run (`CI`: 13 pada event `push` ke `main`; `CD`: **0** run) |
| Run sukses / gagal | **0** sukses / **13** gagal |
| Success rate | **0,00%** |
| Durasi total (`updatedAt - createdAt`) — Median | **203,0 detik** |
| Durasi total — Rentang (Min–Maks) | **134,0–308,0 detik** |

### 3.2 Ringkasan Per Job

| Nama Job | Jumlah | Sukses / Gagal | Median Durasi (detik) | Rentang Min–Maks (detik) | Langkah Gagal yang Teramati |
|---|---:|---:|---:|---:|---|
| `Validate Compose, NGINX & Workflows` | 13 | 13 / 0 | 11,0 | 7,0–30,0 | — |
| `Unit Tests (Micro-cred)` | 13 | 13 / 0 | 62,0 | 48,0–72,0 | — |
| `Build Service Images (microcred-api)` | 13 | 13 / 0 | 21,0 | 11,0–111,0 | — |
| `Build Service Images (microcred-worker)` | 13 | 13 / 0 | 21,0 | 16,0–108,0 | — |
| `Build Service Images (judul-api)` | 13 | 13 / 0 | 19,0 | 13,0–79,0 | — |
| `Build Service Images (matkul)` | 13 | 13 / 0 | 19,0 | 11,0–126,0 | — |
| `Build Service Images (pocketbase)` | 13 | 13 / 0 | 15,0 | 11,0–26,0 | — |
| `Build Service Images (auth-verifier)` | 13 | 13 / 0 | 18,0 | 11,0–37,0 | — |
| `Gateway Integration Smoke Test` | 13 | 0 / 13 | 135,0 | 95,0–204,0 | `Run gateway smoke test` (11 run); `Start stack in gateway-only mode` (2 run) |

### 3.3 Daftar Seluruh 13 Run & Penyebab Kegagalan

| Run ID | Waktu Mulai (UTC) | Commit | Kesimpulan | Durasi Total (detik) | Langkah Gagal pada Job `smoke` |
|---:|---|---|---|---:|---|
| `49232711950` | `2026-12-14T07:08:34Z` | `b0ccd41` | `failure` | 175,0 | `Start stack in gateway-only mode` |
| `48768030224` | `2026-12-11T10:54:00Z` | `d4a7550` | `failure` | 295,0 | `Start stack in gateway-only mode` |
| `47973673474` | `2026-12-08T02:47:37Z` | `0a23397` | `failure` | 203,0 | `Run gateway smoke test` |
| `47754886260` | `2026-12-07T05:15:10Z` | `9a8c258` | `failure` | 263,0 | `Run gateway smoke test` |
| `47751895368` | `2026-12-07T04:49:06Z` | `7f1407e` | `failure` | 308,0 | `Run gateway smoke test` |
| `45993604443` | `2026-11-27T11:49:31Z` | `cb9ab01` | `failure` | 228,0 | `Run gateway smoke test` |
| `45635182968` | `2026-11-25T14:32:31Z` | `20e7fa7` | `failure` | 298,0 | `Run gateway smoke test` |
| `41037908496` | `2026-10-30T10:03:26Z` | `26a284a` | `failure` | 159,0 | `Run gateway smoke test` |
| `40981105597` | `2026-10-30T00:39:59Z` | `38782e8` | `failure` | 134,0 | `Run gateway smoke test` |
| `40979999067` | `2026-10-30T00:29:26Z` | `0a295dc` | `failure` | 152,0 | `Run gateway smoke test` |
| `40978399389` | `2026-10-30T00:14:13Z` | `7c78b8b` | `failure` | 150,0 | `Run gateway smoke test` |
| `40817095554` | `2026-10-29T04:19:25Z` | `5b17a2b` | `failure` | 143,0 | `Run gateway smoke test` |
| `40816208426` | `2026-10-29T04:10:04Z` | `4f500f3` | `failure` | 254,0 | `Run gateway smoke test` |

**Analisis akar penyebab dari log pipeline & kontainer CI yang tersimpan**:
1. **Run terbaru (`49232711950` dan `48768030224`)**: Pada [ci-run-49232711950-failed.log](../../gateway/tests/v2/cicd/ci-run-49232711950-failed.log) dan artifak [compose-logs.txt](../../gateway/tests/v2/cicd/ci-run-49232711950-artifacts/compose-smoke-logs-49232711950/compose-logs.txt), kontainer `judul-api-1` langsung berhenti saat startup (`Restarting (1)`) dengan galat `Konfigurasi OpenAI Error : Missing credentials... OPENAI_API_KEY`. Penyebabnya adalah langkah `Create mock environment files` di [ci.yml](../../.github/workflows/ci.yml#L221-L223) masih hanya menuliskan `GROQ_API_KEY` ke `services/judul/.env` setelah layanan `judul` bermigrasi ke OpenAI SDK.
2. **Run sebelumnya (`47973673474`)**: Pada [ci-run-47973673474-failed.log](../../gateway/tests/v2/cicd/ci-run-47973673474-failed.log), `/healthz` (`200`) dan `/api/micro-cred/health` (`200`) lulus, namun `POST /api/micro-cred/auth/register` dan `POST /api/micro-cred/auth/login` pada [smoke.sh](../../gateway/ci/smoke.sh) mengembalikan HTTP `500` sehingga smoke test terhenti. *(Log 10 run lama lainnya tidak diunduh satu per satu; pola gagal pada job/step identik tercetak pada `gh-runs-detailed.json`.)*

---

## 4. Bagian B — Status Cold Start (`3× docker compose down -v`)

- **Status eksekusi**: **Dilewati** berdasarkan konfirmasi eksplisit pengguna untuk **tidak menjalankan `docker compose down -v`** agar volume data Docker yang ada tetap aman.
- **Data waktu cold start (`build`, waktu sehat seluruh container, waktu respons `/healthz` dan rute terproteksi)**: **Tidak diukur** (sesuai Aturan 4 pada [RULES.md](./RULES.md), tidak dibuat perkiraan angka).
- **Kondisi stack lokal saat pengujian**: Tercatat tanpa memodifikasi container pada [local-compose-ps.txt](../../gateway/tests/v2/cicd/local-compose-ps.txt) dan [local-compose-logs.txt](../../gateway/tests/v2/cicd/local-compose-logs.txt) — 9 container aktif (`auth-verifier`, `db`, `judul-api`, `matkul`, `microcred-api`, `nginx`, `pocketbase`, `redis` berstatus `healthy`; `microcred-worker` berstatus `Up`).

---

## 5. Bagian C — Uji Cacat Sengaja pada Branch Sementara (`test/cicd-defect-1`)

Sesuai pilihan konfirmasi pengguna, pengujian dilakukan **secara lokal** dengan mensimulasikan langkah-langkah job `validate` pada [ci.yml](../../.github/workflows/ci.yml#L53-L85) tanpa push ke GitHub, tanpa merge, dan tanpa memicu deploy ([run_defect1_local.py](../../gateway/tests/v2/cicd/run_defect1_local.py)).

- **Branch sementara & commit cacat**: `test/cicd-defect-1` (commit sementara `e17ad422dadaafed0550e1a6037a30351a296c8a`), lalu branch **dihapus (`git branch -D test/cicd-defect-1`)** setelah selesai.
- **Jenis cacat**: **Route NGINX salah** pada `gateway/nginx/nginx.conf` — menambahkan blok `location /api/cicd-defect-test/ { proxy_pass http://service_tidak_ada:9999/; }`.
- **Hasil eksekusi ([defect-1-result.json](../../gateway/tests/v2/cicd/defect-1-result.json), [defect-1-validate.log](../../gateway/tests/v2/cicd/defect-1-validate.log))**:
  - **Pipeline gagal?**: **Ya (`exit code 1`)**.
  - **Job dan langkah yang gagal**: Job `validate` (`Validate Compose, NGINX & Workflows`), pada langkah ke-3 **`Validate NGINX configuration (nginx -t)`**.
  - **Pesan galat kontainer `nginx:1.27-alpine`**:
    ```text
    2026/12/14 07:56:04 [emerg] 1#1: host not found in upstream "service_tidak_ada" in /etc/nginx/nginx.conf:236
    nginx: [emerg] host not found in upstream "service_tidak_ada" in /etc/nginx/nginx.conf:236
    nginx: configuration file /etc/nginx/nginx.conf test failed
    ```
  - **Waktu tiap langkah**:

| Urutan | Langkah (`validate`) | Kode Keluar | Status | Durasi (detik) |
|---:|---|---:|---|---:|
| 1 | `Validate Docker Compose (gateway-only mode)` | 0 | Lulus | 0,187 |
| 2 | `Validate Docker Compose (debug override mode)` | 0 | Lulus | 0,209 |
| 3 | **`Validate NGINX configuration (nginx -t)`** | **1** | **Gagal** | **5,211** |
| 4 | `Validate YAML syntax` *(dieksekusi skrip lokal)* | 0 | Lulus | 0,211 |
| — | Total langkah `validate` | — | **Gagal** | **5,818** |
| — | Total waktu dinding termasuk operasi Git branch | — | — | **6,202** |

*(Pada runner GitHub Actions sebenarnya, kegagalan pada langkah `nginx -t` langsung menghentikan job `validate` dan menyebabkan job `build` serta `smoke` yang bergantung `needs: validate` tidak dijalankan.)*
