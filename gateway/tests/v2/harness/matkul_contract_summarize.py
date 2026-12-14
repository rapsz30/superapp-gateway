"""Validator skema, penghitung invarian uii-grade.ts, dan ringkasan statistik uji matkul."""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

HARNESS_DIR = Path(__file__).resolve().parent
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))

from stats import quantile_ci, wilson  # noqa: E402


def get_status_lulus(nilai: str) -> str:
    """Salinan eksak getStatusLulus dari services/matkul/src/lib/uii-grade.ts#L35-L43."""
    n = str(nilai or "").strip().upper()
    if n in ("E", "F"):
        return "Tidak Lulus"
    if n in ("D", "D+", "C/D"):
        return "Lulus (bersyarat)"
    if n in ("A", "A-", "A/B", "B+", "B", "B-", "B/C", "C+", "C", "C-"):
        return "Lulus"
    return "Tidak Lulus"  # route.ts#L109 fallback ke "F" jika tidak dikenal


def validate_rekomendasi_schema(body: dict) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not isinstance(body, dict):
        return False, ["body bukan dict"]

    if not isinstance(body.get("semester_target"), int) or isinstance(body.get("semester_target"), bool):
        errors.append("semester_target harus int")
    if not isinstance(body.get("ringkasan"), str):
        errors.append("ringkasan harus string")

    ev = body.get("evaluasi_nilai")
    if not isinstance(ev, list):
        errors.append("evaluasi_nilai harus list")
    else:
        for i, item in enumerate(ev):
            if not isinstance(item, dict):
                errors.append(f"evaluasi_nilai[{i}] bukan dict")
                continue
            for k in ("kode", "nama", "nilai", "mutu", "status_lulus", "saran"):
                if not isinstance(item.get(k), str):
                    errors.append(f"evaluasi_nilai[{i}].{k} harus string")
            if not isinstance(item.get("lulus"), bool):
                errors.append(f"evaluasi_nilai[{i}].lulus harus bool")
            if item.get("status_lulus") not in ("Lulus", "Lulus (bersyarat)", "Tidak Lulus"):
                errors.append(f"evaluasi_nilai[{i}].status_lulus tidak valid: {item.get('status_lulus')}")

    rek = body.get("rekomendasi_semester_depan")
    if not isinstance(rek, list):
        errors.append("rekomendasi_semester_depan harus list")
    else:
        for i, item in enumerate(rek):
            if not isinstance(item, dict):
                errors.append(f"rekomendasi_semester_depan[{i}] bukan dict")
                continue
            for k in ("kode", "nama", "alasan"):
                if not isinstance(item.get(k), str):
                    errors.append(f"rekomendasi_semester_depan[{i}].{k} harus string")
            sks = item.get("sks")
            if sks is not None and (not isinstance(sks, (int, float)) or isinstance(sks, bool)):
                errors.append(f"rekomendasi_semester_depan[{i}].sks harus number|null")
            if item.get("jenis") not in ("ulang", "baru"):
                errors.append(f"rekomendasi_semester_depan[{i}].jenis harus 'ulang'|'baru'")

    return len(errors) == 0, errors


def compute_invariants(profile: dict, body: dict | None) -> dict:
    """Hitung invarian (a)-(d) dari data input dan get_status_lulus (salinan uii-grade.ts#L35-L43)."""
    if not isinstance(body, dict):
        return {
            "inv_a_no_full_lulus_in_all": False,
            "inv_a_strict_no_lulus_in_all": False,
            "inv_a_no_passed_in_baru": False,
            "inv_b_no_repeat_in_baru": False,
            "inv_c_no_empty_kode": False,
            "inv_d_evaluasi_matches_uii_grade": False,
            "inv_e_in_panduan": "skipped_no_codes_in_panduan",
            "all_invariants_pass": False,
            "diagnostics": {"reason": "body kosong atau tidak valid"},
        }

    input_rows = profile.get("nilai") or []
    input_status_by_kode: dict[str, str] = {}
    full_passed_kodes: set[str] = set()      # status == "Lulus"
    strict_passed_kodes: set[str] = set()    # status in ("Lulus", "Lulus (bersyarat)")
    repeat_kodes: set[str] = set()           # status != "Lulus" (Tidak Lulus + Lulus (bersyarat))

    for r in input_rows:
        kode = str(r.get("kode") or "").strip().upper()
        if not kode:
            continue
        st = get_status_lulus(r.get("nilai", ""))
        input_status_by_kode[kode] = st
        if st == "Lulus":
            full_passed_kodes.add(kode)
        else:
            repeat_kodes.add(kode)
        if st.lower().startswith("lulus"):
            strict_passed_kodes.add(kode)

    reks = body.get("rekomendasi_semester_depan")
    if not isinstance(reks, list):
        reks = []

    all_kodes = [str(x.get("kode") or "").strip().upper() for x in reks if isinstance(x, dict)]
    baru_kodes = [
        str(x.get("kode") or "").strip().upper()
        for x in reks
        if isinstance(x, dict) and x.get("jenis") == "baru"
    ]

    # (a) tidak ada kode di rekomendasi_semester_depan yang sudah lulus menurut getStatusLulus pada nilai input
    # Catatan: Lulus (bersyarat) [D] masuk repeatRekom (jenis='ulang') oleh desain route.ts#L127,
    # sehingga kita catat baik strict (startsWith("Lulus")) maupun full ("Lulus"), serta khusus jenis="baru".
    viol_a_full = [k for k in all_kodes if k in full_passed_kodes]
    viol_a_strict = [k for k in all_kodes if k in strict_passed_kodes]
    viol_a_baru = [k for k in baru_kodes if k in strict_passed_kodes]

    inv_a_no_full_lulus_in_all = len(viol_a_full) == 0
    inv_a_strict_no_lulus_in_all = len(viol_a_strict) == 0
    inv_a_no_passed_in_baru = len(viol_a_baru) == 0

    # (b) tidak ada kode di rekomendasi baru yang sama dengan daftar ulang dari input
    viol_b_baru = [k for k in baru_kodes if k in repeat_kodes]
    inv_b_no_repeat_in_baru = len(viol_b_baru) == 0

    # (c) tidak ada kode kosong
    inv_c_no_empty_kode = all(
        isinstance(x, dict) and bool(str(x.get("kode") or "").strip())
        for x in reks
    )

    # (d) status_lulus di evaluasi_nilai sama dengan getStatusLulus untuk nilai input yang sama
    eval_list = body.get("evaluasi_nilai")
    viol_d: list[dict] = []
    if not isinstance(eval_list, list):
        inv_d = False
        viol_d.append({"reason": "evaluasi_nilai bukan list"})
    else:
        for item in eval_list:
            if not isinstance(item, dict):
                viol_d.append({"reason": "item bukan dict"})
                continue
            k = str(item.get("kode") or "").strip().upper()
            expected = input_status_by_kode.get(k)
            got = item.get("status_lulus")
            if expected is None or got != expected:
                viol_d.append({"kode": k, "expected": expected, "got": got})
        inv_d = len(viol_d) == 0

    all_pass = (
        inv_a_no_full_lulus_in_all
        and inv_a_no_passed_in_baru
        and inv_b_no_repeat_in_baru
        and inv_c_no_empty_kode
        and inv_d
    )

    return {
        "inv_a_no_full_lulus_in_all": inv_a_no_full_lulus_in_all,
        "inv_a_strict_no_lulus_in_all": inv_a_strict_no_lulus_in_all,
        "inv_a_no_passed_in_baru": inv_a_no_passed_in_baru,
        "inv_b_no_repeat_in_baru": inv_b_no_repeat_in_baru,
        "inv_c_no_empty_kode": inv_c_no_empty_kode,
        "inv_d_evaluasi_matches_uii_grade": inv_d,
        "inv_e_in_panduan": "skipped_no_codes_in_panduan",
        "all_invariants_pass": all_pass,
        "diagnostics": {
            "viol_a_full": viol_a_full,
            "viol_a_strict": viol_a_strict,
            "viol_a_baru": viol_a_baru,
            "viol_b_baru": viol_b_baru,
            "viol_d": viol_d,
        },
    }


def _mean_pairwise_jaccard(sets: list[set[str]]) -> dict:
    if len(sets) < 2:
        return {"n_sets": len(sets), "n_pairs": 0, "mean": None, "min": None, "max": None}
    scores: list[float] = []
    for a, b in itertools.combinations(sets, 2):
        union = a | b
        scores.append(1.0 if not union else len(a & b) / len(union))
    return {
        "n_sets": len(sets),
        "n_pairs": len(scores),
        "mean": round(sum(scores) / len(scores), 4),
        "min": round(min(scores), 4),
        "max": round(max(scores), 4),
    }


def _summarize_group(trials: list[dict]) -> dict:
    n = len(trials)
    lats = [t["response"]["latency_ms"] for t in trials if t["response"]["http_status"] == 200]
    req_sizes = [t["trial"]["request_body_bytes"] for t in trials]

    all_sets: list[set[str]] = []
    baru_sets: list[set[str]] = []
    for t in trials:
        body = t["response"].get("body")
        reks = body.get("rekomendasi_semester_depan") if isinstance(body, dict) else []
        if not isinstance(reks, list):
            reks = []
        all_sets.append({str(x.get("kode") or "").strip().upper() for x in reks if isinstance(x, dict) and str(x.get("kode") or "").strip()})
        baru_sets.append({str(x.get("kode") or "").strip().upper() for x in reks if isinstance(x, dict) and x.get("jenis") == "baru" and str(x.get("kode") or "").strip()})

    return {
        "n_trials": n,
        "http_200_rate": wilson(sum(1 for t in trials if t["response"]["http_status"] == 200), n),
        "schema_valid_rate": wilson(sum(1 for t in trials if t["evaluation"]["schema_valid"]), n),
        "empty_recommendations_rate": wilson(sum(1 for t in trials if t["evaluation"]["empty_recommendations"]), n),
        "empty_new_recommendations_rate": wilson(sum(1 for t in trials if t["evaluation"]["empty_new_recommendations"]), n),
        "all_invariants_pass_rate": wilson(sum(1 for t in trials if t["evaluation"]["all_invariants_pass"]), n),
        "invariants": {
            "inv_a_no_full_lulus_in_all": wilson(sum(1 for t in trials if t["evaluation"]["inv_a_no_full_lulus_in_all"]), n),
            "inv_a_strict_no_lulus_in_all": wilson(sum(1 for t in trials if t["evaluation"]["inv_a_strict_no_lulus_in_all"]), n),
            "inv_a_no_passed_in_baru": wilson(sum(1 for t in trials if t["evaluation"]["inv_a_no_passed_in_baru"]), n),
            "inv_b_no_repeat_in_baru": wilson(sum(1 for t in trials if t["evaluation"]["inv_b_no_repeat_in_baru"]), n),
            "inv_c_no_empty_kode": wilson(sum(1 for t in trials if t["evaluation"]["inv_c_no_empty_kode"]), n),
            "inv_d_evaluasi_matches_uii_grade": wilson(sum(1 for t in trials if t["evaluation"]["inv_d_evaluasi_matches_uii_grade"]), n),
        },
        "latency_ms_http_200": {
            "p50": quantile_ci(lats, 0.50),
            "p95": quantile_ci(lats, 0.95),
        },
        "request_body_bytes": {
            "min": min(req_sizes) if req_sizes else None,
            "max": max(req_sizes) if req_sizes else None,
        },
        "jaccard_stability": {
            "all_recommendations": _mean_pairwise_jaccard(all_sets),
            "new_recommendations_only": _mean_pairwise_jaccard(baru_sets),
        },
    }


def build_summary(trials: list[dict], meta: dict) -> dict:
    by_profile: dict[str, list[dict]] = {}
    for t in trials:
        pid = t["trial"]["profile_id"]
        by_profile.setdefault(pid, []).append(t)

    return {
        "metadata": meta,
        "aggregate": _summarize_group(trials),
        "by_profile": {pid: _summarize_group(group) for pid, group in by_profile.items()},
        "uii_grade_reference": "Copied getStatusLulus from services/matkul/src/lib/uii-grade.ts#L35-L43",
        "invariant_e_note": "Skipped: Panduan Key-in Ganjil 26-27.docx (1).pdf lists course names and SKS without course codes.",
    }
