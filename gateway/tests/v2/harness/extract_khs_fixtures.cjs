const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..", "..", "..", "..");
const PDF_DIR = path.join(ROOT, "docs", "khs-panduan");
const OUT_PATH = path.join(ROOT, "gateway", "tests", "v2", "fixtures", "profiles-parsed.json");

const pdfParse = require(path.join(
  ROOT,
  "services",
  "matkul",
  "node_modules",
  "pdf-parse",
  "lib",
  "pdf-parse.js"
));

function parseKhsText(text) {
  const lines = String(text || "")
    .replace(/\r/g, "\n")
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);

  const pick = (prefix) => {
    const line = lines.find((l) => l.toLowerCase().startsWith(prefix.toLowerCase()));
    return line ? line.slice(prefix.length).trim() : null;
  };

  const sksRaw = pick("sks kumulatif:") || pick("sks  kumulatif:");
  const sksMatch = sksRaw ? sksRaw.match(/(\d+)/) : null;
  const ipkRaw = pick("IPK:");
  const ipkVal = ipkRaw ? Number(ipkRaw.replace(",", ".")) : null;

  const mahasiswa = {
    nama: pick("Nama:"),
    nim: pick("NIM:"),
    fakultas: pick("Fakultas:"),
    prodi: pick("Program studi:"),
    dpa: pick("DPA:"),
    sksKumulatif: sksMatch ? Number(sksMatch[1]) : null,
    ipk: Number.isFinite(ipkVal) ? ipkVal : null,
    status: pick("Status:"),
  };

  // Match lines like: "1 SIF101 Pemikiran Desain 4 A-"
  const rowRe = /^\d+\s+([A-Z]{2,6}\d{3,5}[A-Z]?)\s+(.+?)\s+(\d+)\s+([A-F](?:[+\-]|\/[A-D])?)$/i;
  const nilai = [];
  for (const l of lines) {
    const m = l.match(rowRe);
    if (m) {
      nilai.push({
        kode: m[1].toUpperCase(),
        nama: m[2].trim(),
        sks: Number(m[3]),
        nilai: m[4].toUpperCase(),
        semester: "",
      });
    }
  }

  return { mahasiswa, nilai };
}

function categorizeGrades(nilaiRows) {
  const grades = nilaiRows.map((r) => String(r.nilai || "").toUpperCase());
  const hasD = grades.some((g) => g === "D" || g === "D+" || g === "C/D");
  const hasE = grades.some((g) => g === "E" || g === "F");
  const countC = grades.filter((g) => g === "C" || g === "C+" || g === "C-" || g === "B/C").length;
  const countHigh = grades.filter((g) => g === "A" || g === "A-" || g === "A/B").length;

  // Explicit categorization rules:
  // 1. campuran: contains both conditional/low pass (D/D+/C/D) AND fail (E/F), or mixes >=3 high grades (A/A-/A/B) with D or E.
  // 2. ada nilai E: has E/F without D/D+/C/D and without meeting campuran.
  // 3. ada nilai D: has D/D+/C/D without E/F and without meeting campuran.
  // 4. banyak nilai C: no D/E/F and >= 30% C-band grades (B/C, C+, C, C-).
  // 5. kuat: no D/E/F, <20% C-band, >= 60% A-band (A, A-, A/B).
  // 6. rata-rata: otherwise (predominantly B/C without D/E/F).
  if ((hasD && hasE) || ((hasD || hasE) && countHigh >= 3)) {
    return "campuran";
  }
  if (hasE) return "ada nilai E";
  if (hasD) return "ada nilai D";
  if (grades.length > 0 && countC / grades.length >= 0.3) return "banyak nilai C";
  if (grades.length > 0 && countHigh / grades.length >= 0.6 && countC / grades.length < 0.2) return "kuat";
  return "rata-rata";
}

(async () => {
  const files = fs.readdirSync(PDF_DIR).filter((f) => f.toLowerCase().endsWith(".pdf"));
  const khsFiles = files.filter((f) => f.toLowerCase().includes("khs"));
  const profiles = [];

  for (const f of khsFiles) {
    const fullPath = path.join(PDF_DIR, f);
    const stat = fs.statSync(fullPath);
    const parsed = await pdfParse(fs.readFileSync(fullPath));
    const { mahasiswa, nilai } = parseKhsText(parsed.text);
    const category = categorizeGrades(nilai);
    const totalSks = nilai.reduce((a, r) => a + (Number(r.sks) || 0), 0);

    profiles.push({
      profile_id: "khs_fiktif_sem4_campuran",
      source_file: `docs/khs-panduan/${f}`,
      file_bytes: stat.size,
      pages: parsed.numpages,
      category,
      mahasiswa,
      ringkasan: {
        total_sks: totalSks,
        total_mk: nilai.length,
        ipk: mahasiswa.ipk,
      },
      nilai,
    });
  }

  const allCategories = ["kuat", "rata-rata", "ada nilai D", "ada nilai E", "banyak nilai C", "campuran"];
  const populated = new Set(profiles.map((p) => p.category));
  const emptyCategories = allCategories.filter((c) => !populated.has(c));

  const out = {
    extracted_at: new Date().toISOString(),
    parser: "services/matkul/node_modules/pdf-parse/lib/pdf-parse.js",
    category_rules: {
      campuran: "Memuat nilai D/D+/C/D dan E/F sekaligus, atau memadukan >=3 nilai A-band (A, A-, A/B) dengan nilai D/E/F.",
      "ada nilai E": "Memuat E/F tanpa D-band dan tidak memenuhi aturan campuran.",
      "ada nilai D": "Memuat D/D+/C/D tanpa E/F dan tidak memenuhi aturan campuran.",
      "banyak nilai C": "Tanpa D/E/F, proporsi nilai C-band (B/C, C+, C, C-) >= 30%.",
      kuat: "Tanpa D/E/F, C-band < 20%, A-band (A, A-, A/B) >= 60%.",
      "rata-rata": "Tanpa D/E/F dan tidak masuk kategori kuat maupun banyak nilai C.",
    },
    empty_categories: emptyCategories,
    profiles,
  };

  fs.mkdirSync(path.dirname(OUT_PATH), { recursive: true });
  fs.writeFileSync(OUT_PATH, JSON.stringify(out, null, 2), "utf-8");
  console.log(`Wrote ${profiles.length} profile(s) to ${OUT_PATH}`);
  console.log("Empty categories:", emptyCategories);
})();
