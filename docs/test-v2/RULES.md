# Aturan Pengujian v2 (`superapp-gateway`)

## Konteks

Repo `superapp-gateway` (NGINX gateway + `auth-verifier` JWT + tiga service: `judul`, `matkul`, `microcred`, semua via Docker Compose). Pengujian ini dilakukan untuk keperluan skripsi, sehingga seluruh data dan prosedur harus dapat dipertanggungjawabkan.

## Aturan

1. **Jangan mengubah kode aplikasi**: Jangan mengubah kode aplikasi di `services/` atau `gateway/nginx` dan `gateway/auth`, kecuali diminta secara eksplisit. Skrip, compose override, dan berkas hasil dibuat di folder baru.
2. **Simpan data mentah per percobaan**: Semua keluaran uji disimpan di `gateway/tests/v2/<nama-uji>/` dalam bentuk data mentah (JSON atau CSV per percobaan), bukan hanya ringkasan.
3. **Sertakan metadata di setiap berkas hasil**: Setiap berkas hasil memuat metadata:
   - Commit hash (`git rev-parse HEAD`)
   - Tanggal dan jam
   - Nama model LLM yang dipakai
   - Versi image
4. **Jangan mengarang atau membuang data gagal**: Jangan mengarang atau memperkirakan angka. Jika sebuah percobaan gagal, catat sebagai gagal beserta penyebabnya. Jangan diulang diam-diam atau dibuang.
5. **Lindungi rahasia**: Jangan mencetak isi `.env`, API key, atau token ke log atau berkas hasil.
6. **Aturan panggilan LLM nyata**: Beri jeda antar permintaan, hentikan seluruh uji jika error rate melewati 30% pada 10 percobaan berturut-turut atau muncul error kuota, lalu laporkan. Catat penggunaan token jika tersedia.
7. **Lingkungan dan perkakas**: Lingkungan menggunakan Windows 11, PowerShell, Docker Desktop. Gunakan PowerShell atau Python, dan `k6` hanya bila memang perlu beban.
8. **Pelajari skrip dan endpoint sebelum menulis skrip**: Sebelum menulis skrip, baca skrip yang sudah ada (`gateway/tests/e2e-flow.ps1`, `gateway/auth/smoke-test.ps1`, `gateway/tests/perf`) dan ikuti gaya serta endpoint yang sudah terbukti jalan. Jangan menebak endpoint, temukan dari kode.
9. **Format ringkasan akhir tiap tugas**: Akhiri setiap tugas dengan ringkasan:
   - Apa yang dibuat
   - Apa yang dijalankan
   - Apa yang gagal
   - Apa yang belum bisa dipastikan
