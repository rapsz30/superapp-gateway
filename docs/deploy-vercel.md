# Panduan Deploy ke Vercel

## Arsitektur yang aman
- **Vercel** hanya menjalankan `frontend/` (Next.js).
- **Backend** (NGINX gateway, auth, microcred, judul, matkul, Postgres, Redis, PocketBase) tetap jalan lewat `docker-compose.yml` di server/VPS dengan alamat publik HTTPS.
- Browser memanggil `/api/*` ke domain Vercel, lalu `next.config.mjs` meneruskannya ke `API_BASE_URL` (tanpa CORS).

Backend tidak cocok di Vercel serverless: butuh Postgres, Redis, volume, dan `auth_request` NGINX.

## Langkah
1. Siapkan backend di server publik. Pasang reverse proxy HTTPS (Caddy/Nginx/Cloudflare Tunnel) ke port gateway `8080`, misalnya `https://api.domain-anda.com`. Port saat ini hanya `127.0.0.1:8080`, jadi tidak terjangkau dari Vercel.
2. Di Vercel: **Add New Project** lalu pilih repo. Set **Root Directory = `frontend`**, Framework = Next.js, Install Command = `pnpm install`, Build Command = `pnpm build`.
3. Isi Environment Variables (tabel di bawah) untuk Production dan Preview.
4. Deploy, lalu uji login, rekomendasi judul, matkul, dan micro-credential.

## Environment Variables di Vercel (project frontend)
| Nama | Wajib | Contoh nilai | Keterangan |
|---|---|---|---|
| `API_BASE_URL` | Ya | `https://api.domain-anda.com` | URL publik gateway NGINX, tanpa `/` di akhir dan tanpa `/api`. Dibaca saat build (`next.config.mjs`), jadi **redeploy** bila diubah. Jika kosong, jatuh ke `http://127.0.0.1:8080` dan akan gagal di Vercel. |

Frontend tidak memakai `NEXT_PUBLIC_*`, jadi tidak ada variabel lain yang perlu diisi.

## Environment Variables backend (di server, bukan Vercel)
Diisi di berkas `.env` masing-masing service. **Jangan di-commit dan jangan dimasukkan ke Vercel.**

| Service | Variabel (nama) | Catatan |
|---|---|---|
| microcred | `JWT_SECRET`, `JWT_ALGORITHM`, `ACCESS_TOKEN_TTL_SECONDS` | Secret harus sama dengan yang dipakai auth/verifier. |
| microcred | `DATABASE_URL`, `REDIS_URL` | Ganti ke host internal compose/server, bukan localhost atau path Windows. |
| microcred | `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | LLM berbayar. |
| microcred | `RESEND_API_KEY`, `RESEND_FROM_EMAIL` | Verifikasi domain di resend.com/domains, lalu pakai `from` dari domain itu. Tanpa itu email hanya bisa dikirim ke pemilik akun. |
| judul | `GROQ_API_KEY`, `SEMANTIC_SCHOLAR_API_KEY` | |
| matkul | isi `.env.local` | Pastikan tidak ada path Windows. Compose sudah menimpa dengan `environment:`. |

Nama diturunkan dari kelas settings. Cocokkan dengan `.env` Anda, karena isinya sengaja tidak dibaca.

## Hal yang perlu diperhatikan
- `vercel.json` di root memakai mode `services` yang mencoba men-deploy backend ke Vercel dan me-rewrite semua ke frontend. Dengan Root Directory = `frontend`, berkas ini tidak dipakai. Jangan deploy dari root.
- Timeout: rewrite eksternal Vercel punya batas waktu. Panggilan LLM yang lebih dari 30 detik bisa terpotong. `proxyTimeout` di `next.config.mjs` hanya berlaku untuk server Next.js sendiri, bukan edge Vercel. Uji endpoint LLM setelah deploy.
- Pastikan `.env`, `.env.local`, dan `services/*/.env*` ada di `.gitignore` dan tidak pernah ter-track (`git ls-files | Select-String env`).
- Ganti semua secret yang pernah tampil di chat, log, atau screenshot.
- Batasi akses langsung ke backend (firewall) agar hanya lewat HTTPS gateway.

## Tambahan dari audit docker-compose.yml
- Backend butuh container `db` (Postgres), `redis`, `microcred-worker`, `pocketbase`, dan `auth-verifier`, bukan hanya API. Semuanya harus ikut jalan di server.
- `db` memakai `./services/microcred/.env`, jadi `POSTGRES_USER`, `POSTGRES_DB`, dan `POSTGRES_PASSWORD` harus ada di berkas itu.
- `auth-verifier` menerima seluruh `.env` microcred, jadi `JWT_SECRET` otomatis sama dengan microcred.
- Skema PocketBase tidak dibuat otomatis. Impor collections lewat admin UI PocketBase di server baru. Data di volume `pb_data`, `microcred_pg`, dan `microcred_redis` tidak ikut terbawa dari komputer lokal.
- Matkul memakai `NEXT_PUBLIC_POCKETBASE_URL` dan `NEXT_PUBLIC_PB_URL` yang sudah ditetapkan ke `http://pocketbase:8090` di compose. Nilai ini tidak perlu diubah.
- Jalankan di server dengan `docker compose -f docker-compose.yml up -d`, supaya port debug dari `docker-compose.override.yml` tidak terbuka.

## Koreksi: variabel service matkul
Kode `services/matkul` membaca variabel ini (dari `.env.local` di server):
`OPENAI_API_KEY`, `OPENAI_MODEL`, `PB_ADMIN_EMAIL`, `PB_ADMIN_PASSWORD`, `POCKETBASE_URL`, `NEXT_PUBLIC_POCKETBASE_URL`, `NEXT_PUBLIC_PB_URL`.
Tiga yang terakhir sudah ditetapkan oleh compose ke `http://pocketbase:8090`. `PB_ADMIN_EMAIL` dan `PB_ADMIN_PASSWORD` adalah kredensial admin PocketBase, jadi jangan di-commit.
