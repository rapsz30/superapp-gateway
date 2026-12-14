"""Summarize matkul-contract-v2 (5 synthetic profiles x 5 reps + 5 existing campuran runs = 30)."""

from __future__ import annotations

import csv
import itertools
import json
import re
import sys
import unicodedata
from pathlib import Path

HARNESS_DIR = Path(__file__).resolve().parents[1] / "harness"
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))

from matkul_contract_summarize import (  # noqa: E402
    compute_invariants,
    get_status_lulus,
    validate_rekomendasi_schema,
)
from stats import quantile_ci, wilson  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[4]
OUT_DIR = Path(__file__).resolve().parent
OLD_MATKUL_DIR = REPO_ROOT / "gateway" / "tests" / "v2" / "matkul-contract"
OLD_FIXTURES_PATH = REPO_ROOT / "gateway" / "tests" / "v2" / "fixtures" / "profiles-parsed.json"
SYN_FIXTURES_PATH = REPO_ROOT / "gateway" / "tests" / "v2" / "fixtures" / "matkul-synthetic-profiles.json"
PANDUAN_COURSES_PATH = OUT_DIR / "panduan-courses.json"

REAL_KODE_RE = re.compile(r"^[A-Z]{2,5}\d{3,4}[A-Z]?$")
PLACEHOLDER_MARKERS = (
    "tidak tercantum",
    "tidak ada",
    "belum tercantum",
    "tanpa kode",
    "placeholder",
    "unknown",
    "none",
    "null",
    "n/a",
    "tbd",
)


def normalize_name(name: str | None) -> str:
    if not isinstance(name, str):
        return ""
    s = unicodedata.normalize("NFKC", name).lower()
    for ch in ("’", "‘", "ʼ", "`", "´"):
        s = s.replace(ch, "'")
    s = s.replace("-", " ")
    s = " ".join(s.split())
    return s


def load_panduan_lookup(path: Path = PANDUAN_COURSES_PATH) -> tuple[set[str], set[str], list[dict]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    courses = data.get("courses", [])
    all_names: set[str] = set()
    concrete_names: set[str] = set()
    for item in courses:
        is_slot = bool(item.get("is_slot_placeholder", False))
        candidates = [item.get("nama", "")] + list(item.get("aliases", []))
        for c in candidates:
            nc = normalize_name(c)
            if nc:
                all_names.add(nc)
                if not is_slot:
                    concrete_names.add(nc)
    return all_names, concrete_names, courses


def is_placeholder_kode(kode: object) -> bool:
    if not isinstance(kode, str):
        return True
    s = kode.strip()
    if not s or s in {"-", "--", "?", "N/A", "n/a", "NA"}:
        return True
    low = s.lower()
    if any(m in low for m in PLACEHOLDER_MARKERS):
        return True
    if not REAL_KODE_RE.match(s):
        return True
    return False


def evaluate_trial_v2(
    profile: dict,
    body: dict | None,
    panduan_names_all: set[str],
    panduan_names_concrete: set[str],
) -> dict:
    schema_valid, schema_errors = validate_rekomendasi_schema(body)
    base_eval = compute_invariants(profile, body)
    if not isinstance(body, dict):
        return {
            "schema_valid": False,
            "schema_errors": schema_errors,
            "n_recommendations": 0,
            "n_ulang": 0,
            "n_baru": 0,
            "empty_recommendations": True,
            "empty_new_recommendations": True,
            **base_eval,
            "n_placeholder_kode_all": 0,
            "n_placeholder_kode_baru": 0,
            "has_placeholder_kode": False,
            "has_placeholder_kode_baru": False,
            "placeholder_kode_values": [],
            "inv_a_prime_no_passed_name_in_baru": False,
            "inv_a_prime_strict_lulus_only": False,
            "inv_e_prime_baru_in_panduan": False,
            "inv_e_prime_baru_in_panduan_concrete": False,
            "inv_e_prime_all_in_panduan": False,
            "n_baru_in_panduan": 0,
            "n_baru_unmatched": 0,
            "diagnostics_v2": {
                "viol_a_prime": ["response body bukan dict"],
                "viol_a_prime_strict": ["response body bukan dict"],
                "unmatched_baru_names": [],
                "unmatched_baru_concrete_names": [],
                "unmatched_all_names": [],
                "n_baru_evaluated": 0,
            },
        }

    rekom_list = body.get("rekomendasi_semester_depan")
    if not isinstance(rekom_list, list):
        rekom_list = []
    n_recommendations = len(rekom_list)
    n_ulang = sum(1 for x in rekom_list if isinstance(x, dict) and str(x.get("jenis") or "").strip().lower() == "ulang")
    n_baru = sum(1 for x in rekom_list if isinstance(x, dict) and str(x.get("jenis") or "").strip().lower() == "baru")

    passed_names_non_ef: set[str] = set()
    passed_names_strict: set[str] = set()
    for row in profile.get("nilai", []):
        nm = normalize_name(row.get("nama"))
        st = get_status_lulus(str(row.get("nilai", "")))
        if st != "Tidak Lulus":
            passed_names_non_ef.add(nm)
        if st == "Lulus":
            passed_names_strict.add(nm)

    placeholder_values: list[str] = []
    n_ph_all = 0
    n_ph_baru = 0
    viol_a_prime: list[str] = []
    viol_a_prime_strict: list[str] = []
    unmatched_baru: list[str] = []
    unmatched_baru_concrete: list[str] = []
    unmatched_all: list[str] = []
    n_baru_in_panduan = 0

    for item in rekom_list:
        if not isinstance(item, dict):
            continue
        kode = item.get("kode")
        nama = str(item.get("nama") or "")
        jenis = str(item.get("jenis") or "").strip().lower()
        norm_nama = normalize_name(nama)

        ph = is_placeholder_kode(kode)
        if ph:
            n_ph_all += 1
            k_str = str(kode or "")
            if k_str not in placeholder_values:
                placeholder_values.append(k_str)

        in_panduan_all = bool(norm_nama and norm_nama in panduan_names_all)
        in_panduan_concrete = bool(norm_nama and norm_nama in panduan_names_concrete)
        if not in_panduan_all:
            unmatched_all.append(nama)

        if jenis == "baru":
            if ph:
                n_ph_baru += 1
            if norm_nama in passed_names_non_ef:
                viol_a_prime.append(nama)
            if norm_nama in passed_names_strict:
                viol_a_prime_strict.append(nama)
            if in_panduan_all:
                n_baru_in_panduan += 1
            else:
                unmatched_baru.append(nama)
            if not in_panduan_concrete:
                unmatched_baru_concrete.append(nama)

    # When n_baru == 0, vacuous truth holds for universal rules ("tidak ada rekomendasi baru yang...")
    inv_a_prime = len(viol_a_prime) == 0
    inv_a_prime_strict = len(viol_a_prime_strict) == 0
    inv_e_prime_baru = len(unmatched_baru) == 0
    inv_e_prime_baru_concrete = len(unmatched_baru_concrete) == 0
    inv_e_prime_all = len(unmatched_all) == 0

    return {
        "schema_valid": schema_valid,
        "schema_errors": schema_errors,
        "n_recommendations": n_recommendations,
        "n_ulang": n_ulang,
        "n_baru": n_baru,
        "empty_recommendations": n_recommendations == 0,
        "empty_new_recommendations": n_baru == 0,
        **base_eval,
        "n_placeholder_kode_all": n_ph_all,
        "n_placeholder_kode_baru": n_ph_baru,
        "has_placeholder_kode": n_ph_all > 0,
        "has_placeholder_kode_baru": n_ph_baru > 0,
        "placeholder_kode_values": placeholder_values,
        "inv_a_prime_no_passed_name_in_baru": inv_a_prime,
        "inv_a_prime_strict_lulus_only": inv_a_prime_strict,
        "inv_e_prime_baru_in_panduan": inv_e_prime_baru,
        "inv_e_prime_baru_in_panduan_concrete": inv_e_prime_baru_concrete,
        "inv_e_prime_all_in_panduan": inv_e_prime_all,
        "n_baru_in_panduan": n_baru_in_panduan,
        "n_baru_unmatched": len(unmatched_baru),
        "diagnostics_v2": {
            "viol_a_prime": viol_a_prime,
            "viol_a_prime_strict": viol_a_prime_strict,
            "unmatched_baru_names": unmatched_baru,
            "unmatched_baru_concrete_names": unmatched_baru_concrete,
            "unmatched_all_names": unmatched_all,
            "n_baru_evaluated": n_baru,
        },
    }


def _rekom_item_set(trial_rec: dict) -> set[str]:
    """Use course codes when real, otherwise normalized course name (since baru often uses placeholder kode)."""
    body = trial_rec["raw"].get("response", {}).get("body")
    if not isinstance(body, dict):
        return set()
    items = body.get("rekomendasi_semester_depan") or []
    out: set[str] = set()
    for it in items:
        if not isinstance(it, dict):
            continue
        kode = str(it.get("kode") or "").strip()
        nama = normalize_name(it.get("nama"))
        if is_placeholder_kode(kode):
            if nama:
                out.add(f"NAME:{nama}")
        else:
            out.add(f"KODE:{kode}")
    return out


def _rekom_baru_name_set(trial_rec: dict) -> set[str]:
    body = trial_rec["raw"].get("response", {}).get("body")
    if not isinstance(body, dict):
        return set()
    items = body.get("rekomendasi_semester_depan") or []
    return {
        normalize_name(it.get("nama"))
        for it in items
        if isinstance(it, dict) and str(it.get("jenis") or "").strip().lower() == "baru" and it.get("nama")
    }


def _mean_pairwise_jaccard(sets: list[set[str]]) -> float | None:
    if len(sets) < 2:
        return None
    scores = []
    for a, b in itertools.combinations(sets, 2):
        union = a | b
        scores.append(1.0 if not union else len(a & b) / len(union))
    return round(sum(scores) / len(scores), 4)


def _summarize_records(records: list[dict]) -> dict:
    n = len(records)
    if n == 0:
        return {"n": 0}
    http_ok = sum(1 for r in records if r["raw"]["response"]["http_status"] == 200)
    schema_ok = sum(1 for r in records if r["eval"]["schema_valid"])
    empty_all = sum(1 for r in records if r["eval"]["empty_recommendations"])
    empty_baru = sum(1 for r in records if r["eval"]["empty_new_recommendations"])
    has_ph_all = sum(1 for r in records if r["eval"]["has_placeholder_kode"])
    has_ph_baru = sum(1 for r in records if r["eval"]["has_placeholder_kode_baru"])
    with_baru = [r for r in records if r["eval"]["n_baru"] > 0]
    n_with_baru = len(with_baru)
    ph_among_with_baru = sum(1 for r in with_baru if r["eval"]["has_placeholder_kode_baru"])

    inv_a = sum(1 for r in records if r["eval"]["inv_a_no_passed_in_baru"])
    inv_a_full = sum(1 for r in records if r["eval"]["inv_a_no_full_lulus_in_all"])
    inv_b = sum(1 for r in records if r["eval"]["inv_b_no_repeat_in_baru"])
    inv_c = sum(1 for r in records if r["eval"]["inv_c_no_empty_kode"])
    inv_d = sum(1 for r in records if r["eval"]["inv_d_evaluasi_matches_uii_grade"])
    inv_a_prime = sum(1 for r in records if r["eval"]["inv_a_prime_no_passed_name_in_baru"])
    inv_e_prime_baru = sum(1 for r in records if r["eval"]["inv_e_prime_baru_in_panduan"])
    inv_e_prime_baru_cond = sum(1 for r in with_baru if r["eval"]["inv_e_prime_baru_in_panduan"])
    inv_e_prime_baru_concrete = sum(1 for r in records if r["eval"]["inv_e_prime_baru_in_panduan_concrete"])
    inv_e_prime_all = sum(1 for r in records if r["eval"]["inv_e_prime_all_in_panduan"])

    all_v2 = sum(
        1
        for r in records
        if r["eval"]["inv_a_no_passed_in_baru"]
        and r["eval"]["inv_b_no_repeat_in_baru"]
        and r["eval"]["inv_c_no_empty_kode"]
        and r["eval"]["inv_d_evaluasi_matches_uii_grade"]
        and r["eval"]["inv_a_prime_no_passed_name_in_baru"]
        and r["eval"]["inv_e_prime_baru_in_panduan"]
    )
    filter_guaranteed_all = sum(
        1
        for r in records
        if r["eval"]["inv_a_no_passed_in_baru"]
        and r["eval"]["inv_b_no_repeat_in_baru"]
        and r["eval"]["inv_c_no_empty_kode"]
        and r["eval"]["inv_d_evaluasi_matches_uii_grade"]
    )
    llm_dependent_all = sum(
        1
        for r in records
        if r["eval"]["inv_a_prime_no_passed_name_in_baru"]
        and r["eval"]["inv_e_prime_baru_in_panduan"]
    )

    total_items = sum(r["eval"]["n_recommendations"] for r in records)
    total_ulang_items = sum(r["eval"]["n_ulang"] for r in records)
    total_baru_items = sum(r["eval"]["n_baru"] for r in records)
    total_ph_all_items = sum(r["eval"]["n_placeholder_kode_all"] for r in records)
    total_ph_baru_items = sum(r["eval"]["n_placeholder_kode_baru"] for r in records)
    total_baru_in_panduan = sum(r["eval"]["n_baru_in_panduan"] for r in records)

    latencies = [float(r["raw"]["response"]["latency_ms"]) for r in records]
    req_bytes = [int(r["raw"]["trial"]["request_body_bytes"]) for r in records]

    return {
        "n": n,
        "http_200": wilson(http_ok, n),
        "schema_valid": wilson(schema_ok, n),
        "empty_recommendations_all": wilson(empty_all, n),
        "empty_new_recommendations": wilson(empty_baru, n),
        "has_placeholder_kode_trial": wilson(has_ph_all, n),
        "has_placeholder_kode_baru_trial": wilson(has_ph_baru, n),
        "has_placeholder_kode_baru_conditional_nonempty": wilson(ph_among_with_baru, n_with_baru) if n_with_baru else None,
        "placeholder_kode_baru_item_rate": wilson(total_ph_baru_items, total_baru_items) if total_baru_items else None,
        "placeholder_kode_all_item_rate": wilson(total_ph_all_items, total_items) if total_items else None,
        "filter_guaranteed_invariants": {
            "all_filter_guaranteed": wilson(filter_guaranteed_all, n),
            "inv_a_no_passed_in_baru": wilson(inv_a, n),
            "inv_a_no_full_lulus_in_all": wilson(inv_a_full, n),
            "inv_b_no_repeat_in_baru": wilson(inv_b, n),
            "inv_c_no_empty_kode": wilson(inv_c, n),
            "inv_d_evaluasi_matches_uii_grade": wilson(inv_d, n),
        },
        "llm_dependent_invariants": {
            "all_llm_dependent": wilson(llm_dependent_all, n),
            "inv_a_prime_no_passed_name_in_baru": wilson(inv_a_prime, n),
            "inv_e_prime_baru_in_panduan": wilson(inv_e_prime_baru, n),
            "inv_e_prime_baru_in_panduan_conditional_nonempty": (
                wilson(inv_e_prime_baru_cond, n_with_baru) if n_with_baru else None
            ),
            "inv_e_prime_baru_in_panduan_concrete_no_slot": wilson(inv_e_prime_baru_concrete, n),
            "inv_e_prime_all_in_panduan": wilson(inv_e_prime_all, n),
            "baru_items_in_panduan_rate": wilson(total_baru_in_panduan, total_baru_items) if total_baru_items else None,
        },
        "all_v2_invariants_pass": wilson(all_v2, n),
        "item_counts": {
            "total_items": total_items,
            "total_ulang": total_ulang_items,
            "total_baru": total_baru_items,
            "total_placeholder_all": total_ph_all_items,
            "total_placeholder_baru": total_ph_baru_items,
            "total_baru_in_panduan": total_baru_in_panduan,
        },
        "latency_ms": {
            "p50": quantile_ci(latencies, 0.50),
            "p95": quantile_ci(latencies, 0.95),
            "min": round(min(latencies), 2),
            "max": round(max(latencies), 2),
        },
        "request_body_bytes": {"min": min(req_bytes), "max": max(req_bytes)},
    }


def _load_profile_map() -> dict[str, dict]:
    pmap: dict[str, dict] = {}
    for p in json.loads(OLD_FIXTURES_PATH.read_text(encoding="utf-8")).get("profiles", []):
        pmap[p["profile_id"]] = p
    if SYN_FIXTURES_PATH.exists():
        for p in json.loads(SYN_FIXTURES_PATH.read_text(encoding="utf-8")).get("profiles", []):
            pmap[p["profile_id"]] = p
    return pmap


def build_summary_v2(out_dir: Path = OUT_DIR, include_old_campuran: bool = True) -> dict:
    panduan_all, panduan_concrete, _ = load_panduan_lookup(out_dir / "panduan-courses.json")
    profile_map = _load_profile_map()

    records: list[dict] = []

    if include_old_campuran and OLD_MATKUL_DIR.exists():
        for path in sorted(OLD_MATKUL_DIR.glob("trial-*.json")):
            raw = json.loads(path.read_text(encoding="utf-8"))
            pid = raw["trial"]["profile_id"]
            ev = evaluate_trial_v2(profile_map[pid], raw["response"].get("body"), panduan_all, panduan_concrete)
            records.append({"cohort": "v1_campuran", "file": str(path), "raw": raw, "eval": ev})

    for path in sorted(out_dir.glob("trial-*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        pid = raw["trial"]["profile_id"]
        ev = evaluate_trial_v2(profile_map[pid], raw["response"].get("body"), panduan_all, panduan_concrete)
        raw["evaluation_v2"] = ev
        path.write_text(json.dumps(raw, indent=2, ensure_ascii=False), encoding="utf-8")
        records.append({"cohort": "v2_synthetic", "file": str(path), "raw": raw, "eval": ev})

    # Write combined trials.csv
    csv_path = out_dir / "trials.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow([
            "cohort",
            "profile_id",
            "category",
            "repetition",
            "http_status",
            "latency_ms",
            "request_body_bytes",
            "schema_valid",
            "n_recommendations",
            "n_ulang",
            "n_baru",
            "empty_new_recommendations",
            "n_placeholder_kode_all",
            "n_placeholder_kode_baru",
            "has_placeholder_kode_baru",
            "inv_a_no_passed_in_baru",
            "inv_b_no_repeat_in_baru",
            "inv_c_no_empty_kode",
            "inv_d_evaluasi_matches_uii_grade",
            "inv_a_prime_no_passed_name_in_baru",
            "inv_e_prime_baru_in_panduan",
            "inv_e_prime_all_in_panduan",
            "unmatched_baru_names",
            "viol_a_prime",
            "error_message",
        ])
        for r in records:
            tr = r["raw"]["trial"]
            resp = r["raw"]["response"]
            ev = r["eval"]
            d2 = ev["diagnostics_v2"]
            w.writerow([
                r["cohort"],
                tr["profile_id"],
                tr["category"],
                tr["repetition"],
                resp["http_status"],
                resp["latency_ms"],
                tr["request_body_bytes"],
                ev["schema_valid"],
                ev["n_recommendations"],
                ev["n_ulang"],
                ev["n_baru"],
                ev["empty_new_recommendations"],
                ev["n_placeholder_kode_all"],
                ev["n_placeholder_kode_baru"],
                ev["has_placeholder_kode_baru"],
                ev["inv_a_no_passed_in_baru"],
                ev["inv_b_no_repeat_in_baru"],
                ev["inv_c_no_empty_kode"],
                ev["inv_d_evaluasi_matches_uii_grade"],
                ev["inv_a_prime_no_passed_name_in_baru"],
                ev["inv_e_prime_baru_in_panduan"],
                ev["inv_e_prime_all_in_panduan"],
                "; ".join(d2["unmatched_baru_names"]),
                "; ".join(d2["viol_a_prime"]),
                resp.get("error_message") or "",
            ])

    by_profile: dict[str, dict] = {}
    ordered_pids: list[str] = []
    for r in records:
        pid = r["raw"]["trial"]["profile_id"]
        if pid not in ordered_pids:
            ordered_pids.append(pid)

    for pid in ordered_pids:
        grp = [r for r in records if r["raw"]["trial"]["profile_id"] == pid]
        s = _summarize_records(grp)
        s["profile_id"] = pid
        s["category"] = grp[0]["raw"]["trial"]["category"]
        s["cohort"] = grp[0]["cohort"]
        s["ipk"] = profile_map[pid]["ringkasan"]["ipk"]
        s["jaccard_all_items_mean"] = _mean_pairwise_jaccard([_rekom_item_set(r) for r in grp])
        s["jaccard_baru_names_mean"] = _mean_pairwise_jaccard([_rekom_baru_name_set(r) for r in grp])
        by_profile[pid] = s

    v2_only = [r for r in records if r["cohort"] == "v2_synthetic"]
    summary = {
        "combined_n30": _summarize_records(records),
        "synthetic_v2_n25": _summarize_records(v2_only),
        "by_profile": by_profile,
        "panduan_catalog_file": str(out_dir / "panduan-courses.json"),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


if __name__ == "__main__":
    res = build_summary_v2()
    print(json.dumps(res["combined_n30"], indent=2, ensure_ascii=False))
