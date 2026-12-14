# Analisis Referensi Semantic Scholar & Jumlah Judul (`services/judul`)

Dokumen ini disusun hanya dari pembacaan kode `services/judul`, pengecekan keberadaan variabel konfigurasi (tanpa mencetak nilai rahasia), serta pembacaan log container `judul-api` tanpa memanggil LLM, sesuai [RULES.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/RULES.md).

## 1. Kondisi Persis yang Memicu `_get_fallback_references`

Alur pengambilan referensi berada di [ai_service.py#L90-L124](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/ai_service.py#L90-L124) dan [reference_service.py#L20-L215](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/reference_service.py#L20-L215):

1. Untuk setiap item rekomendasi, `AIService._add_real_references` mengambil `keywords` (atau mengekstrak kata dari `judul` lewat `_extract_keywords_from_title` jika `keywords` kosong) lalu memanggil `reference_service.search_papers(keywords=keywords, limit=3, min_citations=5)`.
2. Di dalam `ReferenceService.search_papers` dan `_call_semantic_scholar_api`, `_get_fallback_references(keywords)` dipicu apabila terjadi **salah satu** dari kondisi berikut:
   - **`raw_papers` kosong** ([reference_service.py#L42-L44](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/reference_service.py#L42-L44)), yang terjadi bila:
     - Semantic Scholar mengembalikan **HTTP `429`** ([reference_service.py#L142-L145](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/reference_service.py#L142-L145)) — fungsi melakukan `time.sleep(5)` lalu langsung `return []` **tanpa melakukan retry request** meski komentar tertulis *"Delay sebelum retry"*;
     - Permintaan ke `https://api.semanticscholar.org/graph/v1/paper/search` mengalami **`Timeout`** (`timeout=10` detik, [reference_service.py#L18,L152-L154](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/reference_service.py#L152-L154));
     - Terjadi **`RequestException`** termasuk error HTTP non-2xx/non-429 (`401`/`403`/`5xx` dari `response.raise_for_status()` di [#L147](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/reference_service.py#L147)) atau kegagalan DNS/koneksi ([#L155-L157](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/reference_service.py#L155-L157));
     - Field `data` pada JSON respons API kosong (`[]`, [#L150](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/reference_service.py#L150)).
   - **`top_papers` kosong** ([reference_service.py#L71-L73](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/reference_service.py#L71-L73)) setelah penyaringan/pengurutan (secara praktis jarang tercapai jika `raw_papers` tidak kosong karena ambang `min_citations` otomatis diturunkan ke `0` di [#L55-L57](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/reference_service.py#L55-L57)).
   - **`formatted_papers` kosong** ([reference_service.py#L91-L93](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/reference_service.py#L91-L93)) — seluruh item gagal diformat oleh `_format_paper`.
   - **Exception lain di dalam `search_papers`** ([reference_service.py#L98-L102](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/reference_service.py#L98-L102)) atau yang lolos ke `_add_real_references` ([ai_service.py#L119-L123](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/ai_service.py#L119-L123)).
3. Saat fallback aktif, `_get_fallback_references` mengembalikan **2 entri statis** ([reference_service.py#L202-L215](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/reference_service.py#L202-L215)): satu tautan pencarian Google Scholar dan satu tautan pencarian Semantic Scholar.

## 2. Status `SEMANTIC_SCHOLAR_API_KEY` & Log `judul-api` Saat `judul-contract`

- **Konfigurasi `SEMANTIC_SCHOLAR_API_KEY`**: Pemeriksaan boolean pada container `judul-api` (`bool(os.getenv('SEMANTIC_SCHOLAR_API_KEY', '').strip())`) menunjukkan hasil **`True` (dikonfigurasi)**. Nilai key tidak dibaca maupun dicetak.
- **Log `judul-api` (`docker compose logs --since 2026-12-14T08:50:00+07:00 judul-api`)**:
  - Keluaran log hanya memuat `16` baris terhitung sejak `2026-12-14T06:56:03Z` (`13:56:03+07:00`, saat container `judul-api` dibuat ulang dan dipulihkan sesudah uji `fault-llm` dan `degraded-flag`).
  - Log container dari jendela eksekusi `judul-contract` (`2026-12-14T08:57:14+07:00` – `09:16:00+07:00`) telah terhapus akibat *container recreate* tersebut, sehingga **kode status HTTP / pesan error spesifik dari Semantic Scholar saat uji `judul-contract` tidak tersedia di log** dan tidak dapat dipastikan tanpa panggilan ulang.
  - Dari berkas mentah `gateway/tests/v2/judul-contract/trial-*.json`, seluruh `50/50` percobaan (`150` rekomendasi) memuat `6` entri fallback per respons (`2` fallback per rekomendasi), yang membuktikan bahwa setiap panggilan `search_papers` selama `judul-contract` berakhir memicu `_get_fallback_references`.

## 3. Apakah "Tepat 3 Judul" Dijamin Kode atau Murni dari Model?

**Murni bergantung pada model (tidak dijamin, tidak dipotong, dan tidak di-pad oleh kode).**

Bukti kode:
- [prompt_service.py#L10](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/prompt_service.py#L10): Prompt hanya memberi instruksi tekstual `"Berikan 3 rekomendasi tugas akhir untuk mahasiswa S1."`
- [ai_service.py#L74-L88](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/services/ai_service.py#L74-L88): `_validate_response` hanya memeriksa keberadaan key `"rekomendasi"`, tipe `list`, dan `len(response["rekomendasi"]) > 0`. Tidak ada pemotongan `[:3]` maupun *padding* bila jumlah elemen tidak sama dengan 3.
- [schemas.py#L27-L28](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/judul/models/schemas.py#L27-L28): Skema `RecommendationResponse` hanya mendefinisikan `rekomendasi: List[Recommendation]` tanpa batasan panjang (`min_length`/`max_length`).
