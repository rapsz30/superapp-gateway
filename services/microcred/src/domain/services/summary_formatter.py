from __future__ import annotations

from collections.abc import Iterable

from src.infrastructure.db.models import RecommendationItem


def _format_pts(value: float) -> str:
    """Format score in points."""
    return f"{float(value):.1f} poin"


def _format_pts_with_total(value: float, total: float | None) -> str:
    """Format score with denominator when available."""
    if isinstance(total, int | float) and float(total) > 0:
        return f"{float(value):.1f} / {float(total):.1f} poin"
    return _format_pts(value)


def _parse_non_negative_int(value: object) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, float):
        return int(value) if value >= 0 else None
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.isdigit():
            parsed = int(stripped)
            return parsed if parsed >= 0 else None
    return None


def _clean_text_list(value: object) -> list[str]:
    if isinstance(value, list | tuple | set):
        raw_values = value
    elif value is None:
        raw_values = []
    else:
        raw_values = [value]

    cleaned: list[str] = []
    for item in raw_values:
        text = str(item).strip()
        if text:
            cleaned.append(text)
    return cleaned


def _format_project_context(context: str) -> str:
    mapping = {
        "personal": "proyek pribadi",
        "kampus": "proyek kampus/bootcamp",
        "production": "proyek produksi",
        "lintas-domain": "proyek lintas domain",
    }
    normalized = context.strip().lower()
    return mapping.get(normalized, context.strip())


def _threshold_pct_to_pts(value_pct: object, overall_max_value: float | None) -> float | None:
    if not isinstance(value_pct, int | float):
        return None
    pct_value = float(value_pct)
    if overall_max_value is not None and overall_max_value > 0:
        return (pct_value / 100.0) * overall_max_value
    return pct_value


def _build_threshold_breakdown_text(
    readiness: dict | None,
    overall_max_value: float | None,
) -> str:
    """Build human-readable threshold adjustment breakdown."""
    if not isinstance(readiness, dict):
        return ""

    base_pct = readiness.get("base_advanced_threshold_pct")
    admin_base_pct = readiness.get("admin_base_advanced_threshold_pct")
    final_pct = readiness.get("advanced_threshold_pct", readiness.get("advanced_kkm"))
    adjustments = readiness.get("threshold_adjustments")
    if not isinstance(adjustments, dict):
        adjustments = {}

    target_base_adjustment_pct = float(adjustments.get("target_base_adjustment", 0.0) or 0.0)
    complexity_pct = float(adjustments.get("complexity", 0.0) or 0.0)
    prerequisite_pct = float(adjustments.get("prerequisite_gap", 0.0) or 0.0)
    experience_bonus_pct = float(adjustments.get("experience_bonus", 0.0) or 0.0)

    base_pts = _threshold_pct_to_pts(base_pct, overall_max_value)
    admin_base_pts = _threshold_pct_to_pts(admin_base_pct, overall_max_value)
    target_base_adjustment_pts = _threshold_pct_to_pts(
        target_base_adjustment_pct,
        overall_max_value,
    )
    final_pts = _threshold_pct_to_pts(final_pct, overall_max_value)
    complexity_pts = _threshold_pct_to_pts(complexity_pct, overall_max_value)
    prerequisite_pts = _threshold_pct_to_pts(prerequisite_pct, overall_max_value)
    experience_bonus_pts = _threshold_pct_to_pts(experience_bonus_pct, overall_max_value)

    if base_pts is None or final_pts is None:
        return ""

    if (
        admin_base_pts is not None
        and abs(target_base_adjustment_pct) > 0
        and target_base_adjustment_pts is not None
    ):
        base_segment = (
            f"basis admin **{_format_pts(admin_base_pts)}** + penyesuaian level target "
            f"**{_format_pts(target_base_adjustment_pts)}** = basis hasil penyesuaian target "
            f"**{_format_pts(base_pts)}**"
        )
    else:
        base_segment = f"basis **{_format_pts(base_pts)}**"

    return (
        "Rincian ambang batas: "
        f"{base_segment} + kompleksitas **+{_format_pts(complexity_pts or 0.0)}** "
        f"+ kesenjangan prasyarat **+{_format_pts(prerequisite_pts or 0.0)}** "
        f"- bonus pengalaman **{_format_pts(experience_bonus_pts or 0.0)}** "
        f"= ambang batas akhir **{_format_pts(final_pts)}**."
    )


def format_assessment_summary(
    role_title: str,
    overall_pct: float,
    theoretical_pct: float,
    profile_pct: float,
    essay_pct: float,
    has_essay: bool,
    recommendations: Iterable[RecommendationItem],
    degraded: bool,
    profile_signals: dict | None = None,
    missed_topics: list[str] | None = None,
    user_name: str | None = None,
    readiness: dict | None = None,
    overall_score: float | None = None,
    overall_max: float | None = None,
    theoretical_score: float | None = None,
    profile_score: float | None = None,
    essay_score: float | None = None,
) -> str:
    """Build a markdown summary for assessment results.

    Args:
        role_title: The assessment role title
        overall_pct: Overall score percentage
        overall_score: Overall score in points
        overall_max: Maximum possible overall score
        theoretical_pct: Theoretical questions score percentage
        theoretical_score: Theoretical score in points
        profile_pct: Profile questions score percentage
        profile_score: Profile score in points
        essay_pct: Essay questions score percentage
        essay_score: Essay score in points
        has_essay: Whether assessment had essay questions
        recommendations: List of course recommendations
        degraded: Whether recommendations are in degraded mode
        profile_signals: Profile signals from profiling questions (Q7-Q10)
            - tech-preferences: What technologies/topics user wants to learn
            - content-duration: Preferred course duration (short/medium/long/any)
            - payment-preference: Payment preference (paid/free/any)
        missed_topics: List of topics where user scored poorly (weakness areas)
        user_name: User's display name for personalized greeting
    """
    lines: list[str] = []
    profile_signals = profile_signals or {}
    missed_topics = missed_topics or []
    display_overall = (
        float(overall_score) if isinstance(overall_score, int | float) else float(overall_pct)
    )
    display_theoretical = (
        float(theoretical_score)
        if isinstance(theoretical_score, int | float)
        else float(theoretical_pct)
    )
    display_profile = (
        float(profile_score) if isinstance(profile_score, int | float) else float(profile_pct)
    )
    display_essay = float(essay_score) if isinstance(essay_score, int | float) else float(essay_pct)
    overall_max_value = (
        float(overall_max)
        if isinstance(overall_max, int | float) and float(overall_max) > 0
        else None
    )

    # Extract tech preferences for personalized greeting
    tech_prefs_raw = profile_signals.get("tech-preferences", "")
    if isinstance(tech_prefs_raw, list):
        tech_prefs = ", ".join(str(item).strip() for item in tech_prefs_raw if str(item).strip())
    else:
        tech_prefs = str(tech_prefs_raw) if tech_prefs_raw is not None else ""

    # Build personalized greeting with name
    name_greeting = f"**Halo, {user_name}!** " if user_name else ""

    # Opening headline based on score with personalization
    if overall_pct >= 80:
        headline = (
            f"{name_greeting}**Kerja bagus!** Anda menunjukkan kemampuan yang kuat "
            f"untuk peran {role_title} dengan skor keseluruhan **{_format_pts(display_overall)}**."
        )
        if tech_prefs:
            headline += f" Minat Anda mempelajari **{tech_prefs}** sangat tepat untuk tahap ini."
    elif overall_pct >= 60:
        headline = (
            f"{name_greeting}**Bagus!** Asesmen Anda untuk peran {role_title} menunjukkan "
            f"fondasi yang solid. Skor keseluruhan: **{_format_pts(display_overall)}**."
        )
        if tech_prefs:
            headline += f" Fokus Anda pada **{tech_prefs}** akan membantu meningkatkan kemampuan Anda."
    else:
        headline = (
            f"{name_greeting}**Terima kasih telah menyelesaikan asesmen {role_title}.** "
            f"Skor keseluruhan: **{_format_pts(display_overall)}**."
        )
        if tech_prefs:
            headline += f" Keinginan Anda mempelajari **{tech_prefs}** adalah langkah awal yang baik!"

    lines.append(headline)
    lines.append("")

    # Detailed score breakdown with insights
    lines.append("**Rincian Skor & Wawasan**")
    lines.append("")

    # Theory analysis with actionable recommendations
    if theoretical_pct >= 80:
        theory_insight = (
            "Pemahaman teori Anda sangat baik! "
            "Anda telah menguasai konsep-konsep dasar dan siap menghadapi tantangan dunia nyata. "
            "Pertimbangkan kursus lanjutan untuk memperdalam keahlian di bidang spesialisasi."
        )
    elif theoretical_pct >= 60:
        theory_insight = (
            "Fondasi teori Anda sudah solid. Untuk meningkatkannya lebih jauh, "
            "fokuslah pada bagian yang skornya lebih rendah dan berlatih lewat proyek "
            "langsung. Kursus di bawah menargetkan celah pengetahuan Anda."
        )
    else:
        theory_insight = (
            "Dasar teori Anda masih perlu diperkuat. "
            "Mulailah dengan kursus yang ramah bagi pemula dan mencakup konsep-konsep dasar, "
            "kemudian tingkatkan kemampuan melalui latihan praktik. "
            "Jangan terburu-buru, karena menguasai dasar adalah kunci keberhasilan jangka panjang."
        )
    lines.append(f"• **Teori:** {_format_pts(display_theoretical)}")
    lines.append(f"  {theory_insight}")
    lines.append("")

    # Essay quality analysis (if applicable) - includes missed topics feedback
    if has_essay:
        # Format missed topics for display in essay section
        missed_topics_text = ""
        if missed_topics:
            if len(missed_topics) == 1:
                missed_topics_text = f"**{missed_topics[0]}**"
            elif len(missed_topics) == 2:
                missed_topics_text = f"**{missed_topics[0]}** dan **{missed_topics[1]}**"
            else:
                joined = ", ".join(missed_topics[:-1])
                missed_topics_text = f"**{joined}**, dan **{missed_topics[-1]}**"

        if essay_pct >= 80:
            essay_insight = (
                "Kemampuan komunikasi dan pemecahan masalah Anda sangat baik! "
                "Jawaban Anda menunjukkan penyampaian konsep teknis yang jelas, "
                "penalaran yang logis, dan kemampuan menjelaskan ide kompleks secara efektif. "
                "Ini adalah keterampilan berharga untuk kolaborasi dan peran kepemimpinan teknis."
            )
        elif essay_pct >= 60:
            if missed_topics:
                essay_insight = (
                    "Penjelasan Anda sudah cukup baik dan menunjukkan pemahaman yang jelas. "
                    "Namun, jawaban esai Anda menunjukkan bahwa pemahaman Anda tentang "
                    f"{missed_topics_text} masih bisa diperkuat. "
                    "Untuk meningkatkannya, pertimbangkan menambahkan contoh yang lebih spesifik "
                    "dan detail teknis yang lebih mendalam pada bidang-bidang tersebut. "
                    "Berlatih menulis dokumentasi teknis juga dapat membantu."
                )
            else:
                essay_insight = (
                    "Penjelasan Anda sudah cukup baik dan menunjukkan pemahaman yang jelas. "
                    "Untuk meningkatkannya, pertimbangkan menambahkan contoh yang lebih spesifik, "
                    "detail teknis yang lebih mendalam, dan penjelasan yang lebih terstruktur. "
                    "Berlatih menulis dokumentasi teknis dapat membantu mengasah keterampilan ini."
                )
        else:
            if missed_topics:
                essay_insight = (
                    "Masih ada ruang untuk meningkatkan kemampuan Anda menjelaskan "
                    "konsep teknis. Jawaban esai Anda menunjukkan celah pemahaman pada "
                    f"{missed_topics_text}. Fokuslah mempelajari topik-topik tersebut, "
                    "menyusun pemikiran secara logis, dan "
                    "menjelaskan alasan di balik keputusan teknis. "
                    "Membaca blog teknis dan dokumentasi dapat membantu."
                )
            else:
                essay_insight = (
                    "Masih ada ruang untuk meningkatkan kemampuan Anda menjelaskan konsep teknis. "
                    "Fokuslah menyusun pemikiran secara logis, memberikan contoh yang spesifik, "
                    "dan menjelaskan alasan di balik keputusan teknis. "
                    "Membaca blog teknis dan dokumentasi dapat membantu mengasah keterampilan ini."
                )
        lines.append(f"• **Kualitas Esai:** {_format_pts(display_essay)}")
        lines.append(f"  {essay_insight}")
        lines.append("")

    # Extract user preferences for profile insight
    duration_pref_raw = profile_signals.get("content-duration", "any")
    if isinstance(duration_pref_raw, list):
        duration_pref_raw = duration_pref_raw[0] if duration_pref_raw else "any"
    duration_pref = str(duration_pref_raw).lower()

    payment_pref_raw = profile_signals.get("payment-preference", "any")
    if isinstance(payment_pref_raw, list):
        payment_pref_raw = payment_pref_raw[0] if payment_pref_raw else "any"
    payment_pref = str(payment_pref_raw).lower()

    # Map duration preference to readable text
    duration_text_map = {
        "short": "kursus singkat (< 2 jam)",
        "medium": "kursus berdurasi menengah (2-10 jam)",
        "long": "kursus komprehensif/panjang (> 10 jam)",
        "any": "durasi apa pun",
    }
    duration_text = duration_text_map.get(duration_pref, "durasi apa pun")

    # Map payment preference to readable text
    payment_text_map = {
        "free": "kursus gratis",
        "paid": "kursus berbayar (premium)",
        "any": "kursus gratis maupun berbayar",
    }
    payment_text = payment_text_map.get(payment_pref, "kursus gratis maupun berbayar")

    # Profile Alignment - FINAL SECTION as conclusion
    # This discusses: experience/projects, tech preferences, duration, payment
    # Then concludes with WHY the recommendations are suitable

    # Build profile insight focusing on user's background and preferences
    profile_parts = []

    # Part 1: Experience level interpretation
    if profile_pct >= 80:
        exp_text = (
            f"Dengan skor profil **{_format_pts(display_profile)}**, Anda memiliki "
            f"pengalaman yang signifikan di bidang {role_title}. Perjalanan coding dan "
            "portofolio proyek Anda menunjukkan fondasi praktis yang solid."
        )
    elif profile_pct >= 60:
        exp_text = (
            f"Dengan skor profil **{_format_pts(display_profile)}**, Anda memiliki "
            f"pengalaman tingkat menengah sebagai {role_title}. Anda sudah mulai membangun "
            "portofolio, tetapi masih ada ruang untuk pengalaman proyek langsung yang lebih banyak."
        )
    else:
        exp_text = (
            f"Dengan skor profil **{_format_pts(display_profile)}**, "
            f"Anda masih berada di tahap awal perjalanan menjadi {role_title}. "
            "Membangun lebih banyak proyek dan pengalaman coding akan memperkuat fondasi Anda."
        )
    profile_parts.append(exp_text)

    # Part 2: Tech preferences - Critical for personalization
    if tech_prefs and tech_prefs.strip():
        # Parse tech preferences (may be comma-separated)
        tech_list = [t.strip() for t in tech_prefs.split(",") if t.strip()]
        if tech_list:
            if len(tech_list) == 1:
                tech_display = f"**{tech_list[0]}**"
            elif len(tech_list) == 2:
                tech_display = f"**{tech_list[0]}** dan **{tech_list[1]}**"
            else:
                tech_display = ", ".join(f"**{t}**" for t in tech_list[:-1])
                tech_display += f", dan **{tech_list[-1]}**"

            tech_text = f"Anda tertarik mempelajari {tech_display}."
            profile_parts.append(tech_text)
    else:
        # User hasn't specified tech preferences - guide them
        tech_text = (
            "**Catatan:** Anda belum menentukan teknologi yang ingin dipelajari. "
            "Menentukan tujuan belajar (mis. Python, Docker, AWS) akan membantu kami "
            "memberikan rekomendasi kursus yang lebih tepat sasaran."
        )
        profile_parts.append(tech_text)

    # Extract Q7 structured profile signals (project count + contexts).
    project_count = _parse_non_negative_int(profile_signals.get("experience-project-count"))
    project_contexts = _clean_text_list(profile_signals.get("experience-project-contexts"))

    # Backward compatibility: some payloads may still keep this under experience-level dict.
    experience_payload = profile_signals.get("experience-level")
    if isinstance(experience_payload, dict):
        if project_count is None:
            project_count = _parse_non_negative_int(experience_payload.get("project_count"))
        if not project_contexts:
            project_contexts = _clean_text_list(
                experience_payload.get("selected_options")
                or experience_payload.get("project_contexts")
            )

    if project_count is not None or project_contexts:
        contexts_display = [_format_project_context(item) for item in project_contexts]
        if project_count is not None:
            count_text = f"**{project_count} proyek**"
        else:
            count_text = "**beberapa proyek**"

        if contexts_display:
            if len(contexts_display) == 1:
                context_text = f" pada **{contexts_display[0]}**"
            elif len(contexts_display) == 2:
                context_text = f" pada **{contexts_display[0]}** dan **{contexts_display[1]}**"
            else:
                context_text = (
                    " pada **"
                    + ", ".join(contexts_display[:-1])
                    + f"**, dan **{contexts_display[-1]}**"
                )
        else:
            context_text = ""

        profile_parts.append(
            f"Dari **pengalaman proyek Q7** Anda, Anda melaporkan {count_text}{context_text}."
        )

    # Part 3: Learning preferences (duration + payment)
    if duration_pref != "any" or payment_pref != "any":
        pref_items = []
        if duration_pref != "any":
            pref_items.append(duration_text)
        if payment_pref != "any":
            pref_items.append(payment_text)
        pref_text = "Preferensi belajar Anda: " + ", ".join(pref_items) + "."
        profile_parts.append(pref_text)

    # Part 4: READINESS ASSESSMENT & CONCLUSION
    # Determine if user is ready for their desired tech or needs prerequisites
    has_valid_tech_prefs = tech_prefs and tech_prefs.strip()

    force_foundation = bool((readiness or {}).get("force_foundation"))
    # Alasan dari mesin rekomendasi berbahasa Inggris, jadi teks kesiapan disusun ulang di sini.
    advanced_threshold = (readiness or {}).get(
        "advanced_threshold_pct", (readiness or {}).get("advanced_kkm")
    )
    learning_paths = (readiness or {}).get("learning_paths")
    learning_mode = str((learning_paths or {}).get("mode") or "")
    learning_paths_note = str((learning_paths or {}).get("note") or "").strip()
    target_coverage = (
        (readiness or {}).get("target_coverage") if isinstance(readiness, dict) else None
    )
    threshold_pct = (
        float(advanced_threshold) if isinstance(advanced_threshold, int | float) else None
    )
    threshold_display = (
        float((threshold_pct / 100.0) * overall_max_value)
        if threshold_pct is not None and overall_max_value is not None
        else threshold_pct
    )
    threshold_breakdown_text = _build_threshold_breakdown_text(readiness, overall_max_value)
    readiness_overall_pct = (readiness or {}).get("overall_pct")
    current_overall_pct = (
        float(readiness_overall_pct)
        if isinstance(readiness_overall_pct, int | float)
        else float(overall_pct)
    )
    readiness_overall_score = (readiness or {}).get("overall_score")
    current_overall_display = (
        float(readiness_overall_score)
        if isinstance(readiness_overall_score, int | float)
        else display_overall
    )

    if force_foundation and has_valid_tech_prefs:
        recommendation_text = (
            "Selesaikan **Fondasi Wajib** terlebih dahulu, lalu lanjutkan ke **Jalur Target**."
        )
        if threshold_pct is not None:
            threshold_text = _format_pts_with_total(
                threshold_display if threshold_display is not None else threshold_pct,
                overall_max_value,
            )
            kkm_text = f"Ambang kesiapan minimum: **{threshold_text}**."
            current_overall_text = _format_pts_with_total(
                current_overall_display,
                overall_max_value,
            )
            score_text = (
                f"Skor Anda saat ini **{current_overall_text}**, " "sehingga Anda belum siap."
            )
        else:
            kkm_text = "Skor Anda saat ini belum mencapai ambang kesiapan."
            score_text = "Skor Anda saat ini menunjukkan perlu memperkuat dasar terlebih dahulu."
        readiness_assessment = (
            f"**Penilaian Kesiapan:** Untuk target Anda **{tech_prefs}**, {score_text} {kkm_text}"
        )
        if threshold_breakdown_text:
            readiness_assessment += f"\n{threshold_breakdown_text}"
        conclusion = (
            f"{readiness_assessment}\n\n"
            "**Prioritas Tindakan:** Kerjakan **Fondasi Wajib** lebih dulu agar transisi ke "
            "topik lanjutan lebih aman dan efektif.\n\n"
            "Keputusan ini menggabungkan performa **teori**, **esai**, dan **profil** Anda. "
            f"**Rekomendasi:** {recommendation_text}"
        )
    elif has_valid_tech_prefs:
        tech_lower = tech_prefs.lower()

        # Define advanced topics that require strong fundamentals
        advanced_topics = [
            "kubernetes",
            "k8s",
            "microservices",
            "machine learning",
            "ml",
            "deep learning",
            "ai",
            "artificial intelligence",
            "docker",
            "terraform",
            "aws",
            "azure",
            "gcp",
            "cloud",
            "devops",
            "kafka",
            "redis",
            "elasticsearch",
            "graphql",
        ]

        # Define fundamental topics
        fundamental_topics = [
            "python",
            "javascript",
            "java",
            "html",
            "css",
            "sql",
            "git",
            "api",
            "rest",
            "database",
            "programming",
        ]

        is_advanced = any(adv in tech_lower for adv in advanced_topics)
        is_fundamental = any(fund in tech_lower for fund in fundamental_topics)

        # ADVANCED topics + LOW experience = Need prerequisites
        if is_advanced and profile_pct < 50 and theoretical_pct < 60:
            conclusion = (
                f"**Penilaian Kesiapan:** Minat Anda pada {tech_prefs} sangat baik "
                "untuk perkembangan karier jangka panjang! Namun, topik ini tergolong lanjutan "
                "dan membutuhkan dasar pemrograman yang kuat, sehingga Anda belum siap "
                "mempelajarinya sekarang. "
                "**Rekomendasi:** Kursus di bawah berfokus membangun fondasi yang kuat "
                "(API, basis data, dasar backend). Kuasai dasar ini terlebih dahulu, "
                f"lalu Anda akan siap mendalami {tech_prefs}. Perkiraan waktu: 3-6 bulan "
                "membangun fondasi sebelum masuk ke topik lanjutan."
            )

        # ADVANCED topics + MODERATE experience = Can start with guided approach
        elif is_advanced and profile_pct >= 50 and theoretical_pct >= 60:
            conclusion = (
                f"**Penilaian Kesiapan:** Anda memiliki dasar yang cukup untuk mulai "
                f"menjelajahi {tech_prefs}! Pengetahuan teori Anda "
                f"({_format_pts(display_theoretical)}) menunjukkan bahwa Anda "
                "memahami konsep inti. "
                "**Rekomendasi:** Kursus di bawah mencakup penguatan dasar sekaligus "
                f"pengantar {tech_prefs}. Ikuti secara berurutan untuk membangun "
                "kepercayaan diri sebelum masuk ke implementasi lanjutan."
            )

        # FUNDAMENTAL topics + ANY level = Good match
        elif is_fundamental:
            if profile_pct >= 60:
                conclusion = (
                    f"**Penilaian Kesiapan:** Sangat cocok! Tingkat pengalaman Anda "
                    f"dan minat pada {tech_prefs} selaras dengan baik. "
                    "**Rekomendasi:** Kursus di bawah akan memperdalam keahlian Anda "
                    "pada teknologi inti ini dan memperkenalkan pola-pola lanjutan."
                )
            else:
                conclusion = (
                    f"**Penilaian Kesiapan:** Pilihan yang bagus! {tech_prefs} adalah "
                    "teknologi fundamental yang perlu dikuasai setiap developer. "
                    "**Rekomendasi:** Kursus di bawah dirancang untuk pemula "
                    "dan membangun kemampuan Anda selangkah demi selangkah. Fokuslah pada "
                    "praktik langsung di samping mengikuti kursus ini."
                )

        # HIGH experience + ANY tech = Ready
        elif profile_pct >= 80:
            conclusion = (
                f"**Penilaian Kesiapan:** Anda siap mempelajari {tech_prefs}! "
                "Pengalaman Anda yang kuat menjadi dasar yang kokoh untuk mempelajari "
                "teknologi baru. "
                "**Rekomendasi:** Kursus di bawah sesuai dengan tujuan Anda dan akan membantu "
                "Anda berspesialisasi dengan cepat. Pertimbangkan membangun proyek sambil belajar."
            )

        # Default case
        else:
            conclusion = (
                f"**Penilaian Kesiapan:** Anda berada di jalur yang tepat untuk mempelajari "
                f"{tech_prefs}. "
                "**Rekomendasi:** Kursus di bawah dikurasi berdasarkan tingkat pengalaman "
                "dan tujuan belajar Anda. Mulailah dari kursus fondasi, lalu secara bertahap "
                "lanjutkan ke topik yang lebih tinggi."
            )

    else:
        # No tech preferences specified
        conclusion = (
            "**Rekomendasi:** Karena Anda belum menentukan minat teknologi, "
            "kursus di bawah mencakup dasar-dasar umum untuk peran " + role_title + ". "
            "Setelah Anda menentukan teknologi yang ingin dipelajari, kami dapat memberikan "
            "rekomendasi yang lebih tepat sasaran sesuai tujuan karier Anda."
        )
    profile_parts.append(conclusion)

    profile_insight = " ".join(profile_parts)

    lines.append(f"• **Kesesuaian Profil:** {_format_pts(display_profile)}")
    lines.append(f"  {profile_insight}")
    lines.append("")

    # Personalized learning path recommendations
    def append_recommendation_items(path_recs: list[RecommendationItem]) -> None:
        """Append recommendation items with details and preference match notes."""
        for idx, rec in enumerate(path_recs[:5], start=1):
            lines.append(f"{idx}. **{rec.course_title}**")

            if rec.match_reason:
                lines.append(f"   • Recommendation reason: {rec.match_reason}")

            metadata = rec.course_metadata or {}
            personalization_matches = []

            if tech_prefs:
                course_title_lower = str(rec.course_title or "").lower()
                tech_keywords = [t.strip().lower() for t in tech_prefs.replace(",", " ").split()]
                matched_techs = [t for t in tech_keywords if t in course_title_lower]
                if matched_techs:
                    personalization_matches.append("Matches interest: " + ", ".join(matched_techs))

            level = str(metadata.get("level", "")).lower()
            if duration_pref == "short" and "beginner" in level:
                personalization_matches.append("Suitable for beginners (short duration)")
            elif duration_pref == "medium" and "intermediate" in level:
                personalization_matches.append("Intermediate level matches preference")
            elif duration_pref == "long" and ("advanced" in level or "all levels" in level):
                personalization_matches.append("Comprehensive/advanced content matches preference")

            is_paid = str(metadata.get("is_paid", "True")).lower() == "true"
            if payment_pref == "free" and not is_paid:
                personalization_matches.append("Free as preferred")
            elif payment_pref == "paid" and is_paid:
                personalization_matches.append("Premium course as preferred")

            if personalization_matches:
                lines.append("   • Preference match: " + "; ".join(personalization_matches))

            if level:
                lines.append(f"   • Difficulty level: {level.title()}")

            rel_score = rec.relevance_score
            if rel_score >= 0.8:
                rel_text = f"{rel_score:.2f}/1.0 (Highly Relevant)"
            elif rel_score >= 0.6:
                rel_text = f"{rel_score:.2f}/1.0 (Relevant)"
            else:
                rel_text = f"{rel_score:.2f}/1.0 (Somewhat Relevant)"
            lines.append(f"   • Match score: {rel_text}")
            lines.append("")

    recs = list(recommendations)
    if recs:
        lines.append("")
        lines.append("**Personalized Learning Path**")
        lines.append("")
        lines.append(
            "Recommendations are ranked using your **theoretical**, **essay**, and **profile** "
            "results, then filtered by your **payment** and **content duration** preferences."
        )
        lines.append("")
        if learning_paths_note:
            lines.append(learning_paths_note)
            lines.append("")

        if isinstance(target_coverage, dict):
            target_keywords = target_coverage.get("target_keywords")
            covered_keywords = target_coverage.get("covered_keywords")
            missing_keywords = target_coverage.get("missing_keywords")
            catalog_missing_keywords = target_coverage.get("catalog_missing_keywords")
            coverage_ratio = target_coverage.get("coverage_ratio")
            coverage_percentage = target_coverage.get("coverage_percentage")
            target_count = target_coverage.get("target_count")
            covered_count_raw = target_coverage.get("covered_count")

            if isinstance(target_keywords, list) and target_keywords:
                resolved_target_count = (
                    int(target_count)
                    if isinstance(target_count, int | float) and int(target_count) > 0
                    else len(target_keywords)
                )
                covered_count = (
                    int(covered_count_raw)
                    if isinstance(covered_count_raw, int | float)
                    else (
                        len(covered_keywords)
                        if isinstance(covered_keywords, list)
                        else int(round(float(coverage_ratio or 0.0) * resolved_target_count))
                    )
                )
                coverage_pct_display = (
                    float(coverage_percentage)
                    if isinstance(coverage_percentage, int | float)
                    else round((covered_count / resolved_target_count) * 100.0, 1)
                )
                coverage_text = (
                    f"{covered_count}/{resolved_target_count} keywords "
                    f"({coverage_pct_display:.1f}%)"
                )
                lines.append("Target coverage in current recommendations: " f"**{coverage_text}**.")
                if isinstance(catalog_missing_keywords, list) and catalog_missing_keywords:
                    lines.append(
                        "Unavailable in current catalog: "
                        + ", ".join(str(item) for item in catalog_missing_keywords)
                        + "."
                    )
                if (
                    isinstance(missing_keywords, list)
                    and missing_keywords
                    and not (
                        isinstance(catalog_missing_keywords, list) and len(catalog_missing_keywords)
                    )
                ):
                    lines.append(
                        "Not yet matched in top recommendations: "
                        + ", ".join(str(item) for item in missing_keywords)
                        + "."
                    )
                lines.append("")

        mandatory_recs: list[RecommendationItem] = []
        target_recs: list[RecommendationItem] = []
        fallback_recs: list[RecommendationItem] = []
        for rec in recs:
            metadata = rec.course_metadata or {}
            learning_path = str(metadata.get("learning_path") or "").strip().lower()
            if learning_path == "mandatory_foundation":
                mandatory_recs.append(rec)
            elif learning_path == "target_path":
                target_recs.append(rec)
            else:
                fallback_recs.append(rec)

        # Add personalized intro based on overall performance and readiness mode.
        rendered_two_path = False
        if learning_mode == "two-path" and (mandatory_recs or target_recs):
            rendered_two_path = True
            if threshold_pct is not None and current_overall_pct < threshold_pct:
                threshold_text = _format_pts_with_total(
                    threshold_display if threshold_display is not None else threshold_pct,
                    overall_max_value,
                )
                current_overall_text = _format_pts_with_total(
                    current_overall_display,
                    overall_max_value,
                )
                path_intro = (
                    f"Your current score is **{current_overall_text}**, below "
                    "the minimum "
                    f"readiness threshold (**{threshold_text}**). "
                    "Prioritize **Mandatory Foundation** "
                    "first, then continue to **Target Path** once your fundamentals are stronger."
                )
            elif threshold_pct is not None:
                threshold_text = _format_pts_with_total(
                    threshold_display if threshold_display is not None else threshold_pct,
                    overall_max_value,
                )
                current_overall_text = _format_pts_with_total(
                    current_overall_display,
                    overall_max_value,
                )
                path_intro = (
                    f"Your score (**{current_overall_text}**) has reached "
                    "the minimum "
                    f"readiness threshold (**{threshold_text}**). You can progress through both "
                    "paths in sequence."
                )
            else:
                path_intro = (
                    "This plan is split into two tracks: **Mandatory Foundation** and "
                    "**Target Path**. Finish foundation first to reduce learning risk."
                )
            lines.append(path_intro)
            if threshold_breakdown_text:
                lines.append(threshold_breakdown_text)
            lines.append("")

            lines.append("**Mandatory Foundation (Top 5)**")
            lines.append("")
            if mandatory_recs:
                append_recommendation_items(mandatory_recs)
            else:
                lines.append("No mandatory foundation courses were found for this attempt.")
                lines.append("")

            lines.append("**Target Path (Top 5)**")
            lines.append("")
            if target_recs:
                append_recommendation_items(target_recs)
            else:
                lines.append("No target path courses were found for this attempt.")
                lines.append("")

            if fallback_recs:
                lines.append("**Additional Recommendations**")
                lines.append("")
                append_recommendation_items(fallback_recs)
        elif overall_pct >= 80:
            if tech_prefs:
                path_intro = (
                    f"Based on your strong performance and interest in **{tech_prefs}**, "
                    f"these advanced courses will help you reach expert level as a {role_title}:"
                )
            else:
                path_intro = (
                    f"Based on your strong performance, these advanced courses will help you "
                    f"specialize and reach expert level as a {role_title}:"
                )
        elif overall_pct >= 60:
            if tech_prefs:
                path_intro = (
                    f"To grow from your intermediate level and master **{tech_prefs}**, "
                    f"these courses target your growth areas:"
                )
            else:
                path_intro = (
                    "To grow from your intermediate level, these courses target "
                    "your growth areas and build on your existing strengths:"
                )
        else:
            if tech_prefs:
                path_intro = (
                    f"To build a strong foundation towards **{tech_prefs}**, start with "
                    f"these courses suited to your level that will gradually develop your skills:"
                )
            else:
                path_intro = (
                    "To build a strong foundation, start with these courses suited "
                    "to your level that will gradually develop your skills:"
                )

        if not rendered_two_path:
            lines.append(path_intro)
            lines.append("")
            append_recommendation_items(recs)

    if degraded:
        lines.append("")
        lines.append(
            "_Note: Some recommendations may be limited due to temporary service constraints._"
        )

    return "\n".join(lines)
