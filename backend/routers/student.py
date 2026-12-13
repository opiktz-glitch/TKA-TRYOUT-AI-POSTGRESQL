from datetime import datetime, timedelta, timezone

from attempt_utils import compute_attempt_numbers
from database import get_db, utc_now
from dependencies import get_current_user, require_role
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from question_grading import grade_question_answer
from models import (
    Answer,
    Attempt,
    ClassMember,
    Notification,
    OrgClass,
    Practice,
    PracticeAttempt,
    PracticeQuestion,
    Question,
    QuestionOption,
    Result,
    Student,
    StudentQuestionBookmark,
    Subject,
    Tryout,
    TryoutAssignment,
    TryoutQuestion,
    User,
)
from roles import Role
from tenant_scope import (
    apply_student_content_filter,
    ensure_active_organization,
    require_verified_email,
    resolve_write_org_id,
)
from pydantic import BaseModel
from schemas import (
    RecommendedPracticeItem,
    StudentProfileUpdate,
    SubjectWeaknessAnalysis,
    TopicWeaknessAnalysis,
    TryoutStartRequest,
)
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

router = APIRouter(
    prefix="/api/student",
    tags=["Student"],
)

class AnswerRequest(BaseModel):
    question_id: int
    selected_option: str | None = None

class SubmitAttemptRequest(BaseModel):
    tab_switches: int = 0

# ============================================================
# HELPER
# ============================================================

def get_student(
    current_user: User,
    db: Session,
):
    """
    Mengambil data t_student berdasarkan user yang sedang login.

    Catatan: tidak ada tempat lain (mis. saat admin membuat user
    dengan role SISWA) yang otomatis membuat baris di t_student.
    Supaya alur tryout tetap bisa dipakai, profil siswa dibuat
    otomatis di sini pada saat pertama kali dibutuhkan, alih-alih
    mengembalikan 404 "Data siswa belum ditemukan".
    """

    if current_user.role != Role.SISWA:
        raise HTTPException(
            status_code=403,
            detail="Endpoint ini hanya untuk siswa",
        )

    student = (
        db.query(Student)
        .filter(Student.user_id == current_user.id)
        .first()
    )

    if student:
        return student

    # -----------------------------------------------------
    # Buat profil siswa otomatis
    #
    # student_code di sini cuma placeholder (bukan NIS asli),
    # jadi dikasih prefix "AUTO-" yang jelas beda dari format
    # NIS sekolah manapun, supaya tidak diam-diam bentrok
    # dengan kode yang diketik manual oleh admin lewat menu
    # "Tambah Siswa". Prefix "S0007" polos (tanpa penanda)
    # pernah collide dengan NIS asli berformat sama.
    #
    # Tetap dicek + di-retry sebelum insert (bukan cuma andal
    # ke prefix-nya), karena admin toh bebas mengetik kode
    # apa saja termasuk yang kebetulan berformat "AUTO-...".
    # Kalau tetap gagal setelah beberapa percobaan, lempar
    # error yang jelas alih-alih 500 mentah dari database.
    # -----------------------------------------------------

    base_code = f"AUTO-{current_user.id:06d}"
    student_code = base_code

    attempt_suffix = 1

    while (
        db.query(Student)
        .filter(Student.student_code == student_code)
        .first()
    ):
        attempt_suffix += 1
        student_code = f"{base_code}-{attempt_suffix}"

        if attempt_suffix > 20:
            raise HTTPException(
                status_code=500,
                detail=(
                    "Gagal membuat profil siswa otomatis "
                    "(kode siswa terus bentrok). Hubungi admin "
                    "untuk membuat profil siswa secara manual."
                ),
            )

    student = Student(
        user_id=current_user.id,
        student_code=student_code,
        full_name=current_user.full_name or current_user.username,
    )

    db.add(student)

    try:
        db.commit()

    except IntegrityError:

        # Race condition: request lain berhasil insert duluan
        # di antara pengecekan di atas dan commit ini (jarang,
        # tapi mungkin kalau siswa yang sama buka 2 tab
        # sekaligus). Ambil ulang baris yang sudah ada alih-alih
        # menampilkan 500 ke user.

        db.rollback()

        student = (
            db.query(Student)
            .filter(Student.user_id == current_user.id)
            .first()
        )

        if not student:
            raise HTTPException(
                status_code=500,
                detail="Gagal membuat profil siswa otomatis. Coba lagi.",
            )

        return student

    db.refresh(student)

    return student


def get_attempt_deadline(
    attempt: Attempt,
    tryout: Tryout,
):
    """
    Menghitung batas waktu (deadline) sebuah attempt berdasarkan
    started_at + duration_minutes milik tryout.

    Dipakai di beberapa endpoint (ongoing, save_answer, submit)
    supaya perhitungan deadline konsisten dan tidak hanya
    mengandalkan timer di sisi frontend.
    """

    return attempt.started_at + timedelta(
        minutes=tryout.duration_minutes or 0
    )


def finalize_attempt(
    db: Session,
    attempt: Attempt,
    tryout: Tryout,
    finished_at: datetime | None = None,
):
    """
    Melakukan penilaian otomatis & menutup sebuah attempt
    (status -> SUBMITTED, hitung score, buat/update t_result).

    Dipisah dari endpoint submit_attempt supaya logic yang sama
    bisa dipanggil ulang saat server mendeteksi attempt sudah
    melewati deadline (auto-expire) di endpoint save_answer,
    tanpa menduplikasi logic penilaian.

    finished_at: waktu yang dicatat sebagai selesai. Kalau tidak
    diisi, pakai waktu sekarang. Untuk kasus expired, isi dengan
    waktu deadline (bukan waktu request diterima) supaya siswa
    tidak bisa "memperpanjang" waktu pengerjaan dengan menunda
    request ke server.
    """

    tryout_questions = (
        db.query(TryoutQuestion)
        .filter(
            TryoutQuestion.tryout_id
            == tryout.id
        )
        .order_by(
            TryoutQuestion.question_number
        )
        .all()
    )

    total_questions = len(tryout_questions)

    correct_count = 0
    wrong_count = 0
    unanswered_count = 0

    total_points = 0
    
    pg_points = 0.0
    pg_max = 0.0
    mcma_points = 0.0
    mcma_max = 0.0
    bs_points = 0.0
    bs_max = 0.0

    for tq in tryout_questions:
        question = db.query(Question).filter(Question.id == tq.question_id).first()
        q_type = question.question_type if question else "MULTIPLE_CHOICE"

        all_options = (
            db.query(QuestionOption)
            .filter(QuestionOption.question_id == tq.question_id)
            .all()
        )

        if q_type == "TRUE_FALSE":
            bs_max += float(len(all_options))
        elif q_type == "MULTIPLE_RESPONSE":
            mcma_max += 2.0
        else:
            pg_max += tq.points

        answer = (
            db.query(Answer)
            .filter(
                Answer.attempt_id == attempt.id,
                Answer.question_id == tq.question_id,
            )
            .first()
        )

        if (
            not answer
            or not answer.selected_option
        ):
            unanswered_count += 1
            if answer:
                answer.is_correct = False
                answer.points_earned = 0
            continue

        is_true_false = q_type == "TRUE_FALSE"

        if is_true_false:
            # Format selected_option expected: "1:T,2:F,3:T"
            # Parse it:
            student_answers = {}
            if answer.selected_option:
                parts = answer.selected_option.split(",")
                for p in parts:
                    if ":" in p:
                        k, v = p.split(":", 1)
                        student_answers[k] = (v == "T")

            # Format selected_option expected: "1:T,2:F,3:T"

            correct_statements = 0
            for opt in all_options:
                expected_ans = opt.is_correct
                student_ans = student_answers.get(opt.option_code)

                if student_ans == expected_ans:
                    correct_statements += 1

            # Rule: Tiap baris bernilai 1 poin.
            earned = float(correct_statements)

            if correct_statements == len(all_options) and len(all_options) > 0:
                correct_count += 1
                answer.is_correct = True
            else:
                wrong_count += 1
                answer.is_correct = False

            answer.points_earned = earned
            total_points += earned
            bs_points += earned

        elif question and question.question_type == "MULTIPLE_RESPONSE":
            all_options = (
                db.query(QuestionOption)
                .filter(QuestionOption.question_id == tq.question_id)
                .all()
            )
            correct_codes = set(opt.option_code for opt in all_options if opt.is_correct)
            
            student_codes = set()
            if answer.selected_option:
                student_codes = set(answer.selected_option.split(","))

            # Rule:
            # Skor Max (2 poin): Menjawab semua opsi benar tanpa memilih opsi salah
            # Skor Parsial (1 poin): Menjawab sebagian opsi benar tanpa memilih opsi salah
            # Skor 0: Memilih salah satu opsi salah atau tidak menjawab

            has_wrong_checked = any(code not in correct_codes for code in student_codes)
            correct_checked = [code for code in student_codes if code in correct_codes]

            if has_wrong_checked or len(student_codes) == 0:
                earned = 0.0
            elif len(correct_checked) == len(correct_codes):
                earned = 2.0  # Max poin
            else:
                earned = 1.0  # Parsial poin

            if earned == 2.0:
                correct_count += 1
                answer.is_correct = True
            else:
                wrong_count += 1
                answer.is_correct = False

            answer.points_earned = earned
            total_points += earned
            mcma_points += earned

        else:
            correct_option = (
                db.query(QuestionOption)
                .filter(
                    QuestionOption.question_id
                    == tq.question_id,

                    QuestionOption.is_correct == True,
                )
                .first()
            )

            if not correct_option:
                wrong_count += 1
                answer.is_correct = False
                answer.points_earned = 0
                continue

            if answer.selected_option == correct_option.option_code:
                correct_count += 1
                answer.is_correct = True
                answer.points_earned = tq.points
                total_points += tq.points
                pg_points += tq.points
            else:
                wrong_count += 1
                answer.is_correct = False
                answer.points_earned = 0

    if total_questions > 0:

        percentage = (
            correct_count
            / total_questions
        ) * 100

    else:

        percentage = 0

    effective_max_score = tryout.max_score or 100

    weight_pg = tryout.weight_pg if tryout.weight_pg is not None else 40.0
    weight_mcma = tryout.weight_mcma if tryout.weight_mcma is not None else 35.0
    weight_bs = tryout.weight_bs if tryout.weight_bs is not None else 25.0

    score_pg = (pg_points / pg_max) * weight_pg if pg_max > 0 else 0
    score_mcma = (mcma_points / mcma_max) * weight_mcma if mcma_max > 0 else 0
    score_bs = (bs_points / bs_max) * weight_bs if bs_max > 0 else 0

    total_weights_present = 0
    if pg_max > 0:
        total_weights_present += weight_pg
    if mcma_max > 0:
        total_weights_present += weight_mcma
    if bs_max > 0:
        total_weights_present += weight_bs

    raw_score = score_pg + score_mcma + score_bs
    if total_weights_present > 0:
        score = (raw_score / total_weights_present) * effective_max_score
    else:
        score = 0

    attempt.status = "SUBMITTED"

    attempt.finished_at = finished_at or utc_now()

    attempt.score = round(score, 2)

    attempt.correct_count = correct_count

    attempt.wrong_count = wrong_count

    attempt.unanswered_count = unanswered_count

    passed = score >= (
        effective_max_score * 0.70
    )

    result = (
        db.query(Result)
        .filter(
            Result.attempt_id == attempt.id
        )
        .first()
    )

    if result:

        result.total_questions = total_questions

        result.correct_count = correct_count

        result.wrong_count = wrong_count

        result.unanswered_count = (
            unanswered_count
        )

        result.score = round(score, 2)

        result.percentage = round(
            percentage,
            2
        )

        result.passed = passed

        result.completed_at = (
            attempt.finished_at
        )

    else:

        result = Result(
            attempt_id=attempt.id,

            total_questions=total_questions,

            correct_count=correct_count,

            wrong_count=wrong_count,

            unanswered_count=unanswered_count,

            score=round(score, 2),

            percentage=round(
                percentage,
                2
            ),

            passed=passed,

            completed_at=attempt.finished_at,
        )

        db.add(result)

    db.commit()

    db.refresh(result)

    # =====================================================
    # NOTIFIKASI: hasil keluar (siswa) + siswa selesai (pembuat tryout)
    #
    # Dipicu di sini (bukan di endpoint submit_attempt) supaya
    # notifikasi TETAP terkirim juga untuk kasus auto-expire
    # (attempt yang habis waktu dan ditutup otomatis lewat
    # save_answer()), bukan cuma submit manual. Kalau baris ini
    # error karena alasan apapun, JANGAN sampai menggagalkan
    # penilaian yang sudah berhasil disimpan di atas -- makanya
    # dibungkus try/except tersendiri.
    # =====================================================

    try:

        student = (
            db.query(Student)
            .filter(Student.id == attempt.student_id)
            .first()
        )

        if student:

            db.add(Notification(
                user_id=student.user_id,
                title="Hasil tryout sudah keluar",
                message=(
                    f'Hasil tryout "{tryout.title}" sudah bisa dilihat. '
                    f"Skor kamu: {round(score, 2)}."
                ),
                link="/student/history",
            ))

            if tryout.created_by:

                creator = (
                    db.query(User)
                    .filter(User.id == tryout.created_by)
                    .first()
                )

                if creator:

                    creator_link = (
                        "/admin/scores"
                        if creator.role == Role.ADMIN
                        else "/teacher/scores"
                    )

                    db.add(Notification(
                        user_id=creator.id,
                        title="Siswa menyelesaikan tryout",
                        message=(
                            f'{student.full_name} baru saja menyelesaikan '
                            f'tryout "{tryout.title}" (skor: {round(score, 2)}).'
                        ),
                        link=creator_link,
                    ))

            db.commit()

    except Exception:
        # Notifikasi gagal dibuat bukan alasan untuk menggagalkan
        # keseluruhan request penilaian yang sudah tersimpan.
        db.rollback()

    return {
        "success": True,

        "attempt_id": attempt.id,

        "status": attempt.status,

        "total_questions": total_questions,

        "correct_count": correct_count,

        "wrong_count": wrong_count,

        "unanswered_count": unanswered_count,

        "score": round(score, 2),

        "percentage": round(
            percentage,
            2
        ),

        "passed": passed,

        "tab_switches_count": getattr(attempt, "tab_switches_count", 0) or 0,

        "completed_at": result.completed_at,
    }


# ============================================================
# GET PROFIL SISWA (SELF-SERVICE)
# ============================================================

@router.get("/profile")
def get_my_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Mengambil data profil siswa yang sedang login, untuk
    menu "Profil". Kalau baris t_student belum ada, akan
    otomatis dibuatkan (lihat get_student()).
    """

    student = get_student(current_user, db)

    return {
        "student_id": student.id,
        "student_code": student.student_code,
        "full_name": student.full_name,
        "school_name": student.school_name,
        "grade": student.grade,
        "class_name": student.class_name,

        "username": current_user.username,
        "role": current_user.role,
        "is_active": current_user.is_active,
        "created_at": current_user.created_at,
    }


# ============================================================
# UPDATE PROFIL SISWA (SELF-SERVICE)
# ============================================================

@router.put("/profile")
def update_my_profile(
    profile_data: StudentProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Siswa mengubah data profilnya sendiri.

    Catatan: NIS (student_code) sengaja TIDAK bisa diubah dari sini
    karena itu identitas resmi yang dikelola admin lewat menu
    Data Siswa, bukan oleh siswa sendiri.
    """

    student = get_student(current_user, db)

    student.full_name = profile_data.full_name
    student.school_name = profile_data.school_name
    student.grade = profile_data.grade
    student.class_name = profile_data.class_name

    db.commit()
    db.refresh(student)

    return {
        "success": True,
        "message": "Profil berhasil diperbarui",
        "data": {
            "student_id": student.id,
            "student_code": student.student_code,
            "full_name": student.full_name,
            "school_name": student.school_name,
            "grade": student.grade,
            "class_name": student.class_name,
        },
    }


# ============================================================
# GET DAFTAR TRYOUT SISWA
# ============================================================

@router.get("/dashboard-summary")
def get_student_dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Ringkasan untuk Dashboard siswa. Sebelumnya Dashboard.jsx
    memanggil getStudentTryouts() (SEMUA tryout aktif, tiap satu
    lewat 3 query terpisah -- lihat komentar di /tryouts di
    bawah) dan getAttemptHistory() (SEMUA riwayat attempt, juga
    beberapa query per baris), padahal cuma untuk 4-5 angka
    ringkasan + 3 kartu preview.

    Di sini, angka-angka dihitung lewat COUNT/AVG di database,
    dan preview tryout DIBATASI 3 (bukan seluruh tryout aktif)
    sebelum baru dicek detailnya satu per satu -- jadi jumlah
    query tidak lagi ikut membengkak seiring bertambahnya jumlah
    tryout/soal di sistem.

    Ditambah "subject_breakdown": rata-rata nilai per mata
    pelajaran (dari attempt terakhir tiap tryout yang sudah
    selesai), diurutkan dari yang paling rendah -- biar siswa
    langsung lihat pelajaran mana yang paling lemah tanpa harus
    buka Riwayat dan hitung manual.

    Ditambah juga "score_trend": nilai 8 attempt terakhir siswa
    (kronologis lama -> baru) untuk grafik tren kecil di
    dashboard -- biar siswa lihat gambaran naik/turun, bukan
    cuma satu angka "rata-rata" yang statis.
    """

    student = get_student(current_user, db)
    require_verified_email(current_user)
    org = ensure_active_organization(db, current_user)

    # --- Tryout tersedia (aktif, belum SUBMITTED oleh siswa ini) ---

    submitted_tryout_ids = (
        db.query(Attempt.tryout_id)
        .filter(Attempt.student_id == student.id)
        .filter(Attempt.status == "SUBMITTED")
        .subquery()
    )

    tryout_tersedia = (
        apply_student_content_filter(db.query(Tryout), Tryout, current_user, org)
        .filter(Tryout.is_active == True)
        .filter(~Tryout.id.in_(db.query(submitted_tryout_ids.c.tryout_id)))
        .count()
    )

    # --- Riwayat (attempt yang sudah selesai, bukan IN_PROGRESS) ---

    score_expr = func.coalesce(Result.score, Attempt.score)

    completed_base = (
        db.query(Attempt)
        .outerjoin(Result, Result.attempt_id == Attempt.id)
        .filter(Attempt.student_id == student.id)
        .filter(Attempt.status != "IN_PROGRESS")
    )

    tryout_diikuti = completed_base.count()

    rata_rata = (
        db.query(func.avg(score_expr))
        .select_from(Attempt)
        .outerjoin(Result, Result.attempt_id == Attempt.id)
        .filter(Attempt.student_id == student.id)
        .filter(Attempt.status != "IN_PROGRESS")
        .filter(score_expr.isnot(None))
        .scalar()
    )

    latest_row = (
        db.query(Attempt, Result)
        .outerjoin(Result, Result.attempt_id == Attempt.id)
        .filter(Attempt.student_id == student.id)
        .filter(Attempt.status != "IN_PROGRESS")
        .order_by(
            Attempt.finished_at.desc(),
            Attempt.created_at.desc(),
        )
        .first()
    )

    nilai_terakhir = None
    last_attempt_date = None

    if latest_row:
        latest_attempt, latest_result = latest_row

        nilai_terakhir = (
            latest_result.score
            if latest_result and latest_result.score is not None
            else latest_attempt.score
        )

        last_attempt_date = latest_attempt.finished_at

    # --- Breakdown nilai rata-rata per mata pelajaran ---
    #
    # "Rata-rata" gabungan (di atas) tidak menunjukkan pelajaran
    # mana yang lemah -- di sini nilai attempt yang sudah selesai
    # (bukan IN_PROGRESS) di-rata-rata per subject_id lewat
    # GROUP BY di database, lalu digabung dengan nama mata
    # pelajaran. Dihitung dari attempt TERAKHIR per (student,
    # tryout) saja -- kalau siswa retake tryout yang sama
    # berkali-kali, hanya percobaan terakhirnya yang dipakai,
    # supaya rata-rata per mapel tidak bias ke pelajaran yang
    # sering diulang.

    latest_attempt_per_tryout = (
        db.query(
            Attempt.tryout_id,
            func.max(Attempt.id).label("latest_attempt_id"),
        )
        .filter(Attempt.student_id == student.id)
        .filter(Attempt.status != "IN_PROGRESS")
        .group_by(Attempt.tryout_id)
        .subquery()
    )

    subject_rows = (
        db.query(
            Subject.id,
            Subject.name,
            func.avg(score_expr).label("avg_score"),
            func.count(Attempt.id).label("attempt_count"),
        )
        .select_from(latest_attempt_per_tryout)
        .join(
            Attempt,
            Attempt.id == latest_attempt_per_tryout.c.latest_attempt_id,
        )
        .outerjoin(Result, Result.attempt_id == Attempt.id)
        .join(Tryout, Tryout.id == Attempt.tryout_id)
        .join(Subject, Subject.id == Tryout.subject_id)
        .filter(score_expr.isnot(None))
        .group_by(Subject.id, Subject.name)
        .order_by(func.avg(score_expr).asc())
        .all()
    )

    subject_breakdown = [
        {
            "subject_id": row.id,
            "subject_name": row.name,
            "avg_score": round(row.avg_score, 1),
            "attempt_count": row.attempt_count,
        }
        for row in subject_rows
    ]

    # --- Tren nilai: 8 attempt terakhir (kronologis) ---
    #
    # Beda dari subject_breakdown di atas (yang di-agregasi per
    # mapel), ini baris mentah per attempt -- diambil 8 TERBARU
    # lewat ORDER BY ... DESC LIMIT 8, lalu dibalik jadi urutan
    # kronologis (lama -> baru) supaya grafik di frontend tinggal
    # digambar kiri ke kanan tanpa perlu sort ulang di sana.

    trend_rows = (
        db.query(Attempt, Result, Tryout)
        .outerjoin(Result, Result.attempt_id == Attempt.id)
        .join(Tryout, Tryout.id == Attempt.tryout_id)
        .filter(Attempt.student_id == student.id)
        .filter(Attempt.status != "IN_PROGRESS")
        .filter(score_expr.isnot(None))
        .order_by(
            Attempt.finished_at.desc(),
            Attempt.created_at.desc(),
        )
        .limit(8)
        .all()
    )

    score_trend = [
        {
            "attempt_id": attempt.id,
            "tryout_title": tryout.title,
            "score": (
                result.score
                if result and result.score is not None
                else attempt.score
            ),
            "finished_at": attempt.finished_at,
        }
        for attempt, result, tryout in reversed(trend_rows)
    ]

    # --- Preview 3 tryout terbaru (bukan semua tryout aktif) ---

    preview_tryouts = (
        apply_student_content_filter(db.query(Tryout), Tryout, current_user, org)
        .filter(Tryout.is_active == True)
        .order_by(Tryout.created_at.desc())
        .limit(3)
        .all()
    )

    preview = []

    for tryout in preview_tryouts:

        subject = (
            db.query(Subject)
            .filter(Subject.id == tryout.subject_id)
            .first()
        )

        latest_attempt = (
            db.query(Attempt)
            .filter(
                Attempt.tryout_id == tryout.id,
                Attempt.student_id == student.id,
            )
            .order_by(Attempt.created_at.desc())
            .first()
        )

        preview.append({
            "id": tryout.id,
            "title": tryout.title,
            "subject_name": subject.name if subject else None,
            "attempt_status": (
                latest_attempt.status if latest_attempt else None
            ),
            "score": (
                latest_attempt.score if latest_attempt else None
            ),
        })

    # --- Ringkasan & preview Latihan Mandiri (PUBLISHED) ---

    published_practices_base = (
        apply_student_content_filter(
            db.query(Practice).join(Subject, Subject.id == Practice.subject_id),
            Practice,
            current_user,
            org,
        )
        .filter(Practice.status == "PUBLISHED")
        .filter(Subject.is_active.is_(True))
    )

    practice_published_count = published_practices_base.count()

    practice_in_progress_count = (
        db.query(PracticeAttempt.id)
        .join(Practice, Practice.id == PracticeAttempt.practice_id)
        .join(Subject, Subject.id == Practice.subject_id)
        .filter(
            PracticeAttempt.student_id == student.id,
            PracticeAttempt.status == "IN_PROGRESS",
            Practice.status == "PUBLISHED",
            Subject.is_active.is_(True),
        )
        .count()
    )

    practice_completed_count = (
        db.query(func.count(func.distinct(PracticeAttempt.practice_id)))
        .filter(
            PracticeAttempt.student_id == student.id,
            PracticeAttempt.status == "COMPLETED",
        )
        .scalar()
        or 0
    )

    # Prioritaskan latihan yang sedang dikerjakan (IN_PROGRESS), lalu terbaru.
    in_progress_practice_ids = [
        row[0]
        for row in (
            db.query(PracticeAttempt.practice_id)
            .join(Practice, Practice.id == PracticeAttempt.practice_id)
            .join(Subject, Subject.id == Practice.subject_id)
            .filter(
                PracticeAttempt.student_id == student.id,
                PracticeAttempt.status == "IN_PROGRESS",
                Practice.status == "PUBLISHED",
                Subject.is_active.is_(True),
            )
            .order_by(PracticeAttempt.started_at.desc())
            .limit(3)
            .all()
        )
    ]

    preview_practice_rows = []
    if in_progress_practice_ids:
        preview_practice_rows.extend(
            db.query(Practice, Subject.name)
            .join(Subject, Subject.id == Practice.subject_id)
            .filter(Practice.id.in_(in_progress_practice_ids))
            .all()
        )

    if len(preview_practice_rows) < 3:
        remaining_limit = 3 - len(preview_practice_rows)
        extra_query = (
            apply_student_content_filter(
                db.query(Practice, Subject.name).join(Subject, Subject.id == Practice.subject_id),
                Practice,
                current_user,
                org,
            )
            .filter(Practice.status == "PUBLISHED")
            .filter(Subject.is_active.is_(True))
        )
        if in_progress_practice_ids:
            extra_query = extra_query.filter(
                ~Practice.id.in_(in_progress_practice_ids)
            )
        preview_practice_rows.extend(
            extra_query.order_by(Practice.created_at.desc())
            .limit(remaining_limit)
            .all()
        )

    preview_practice_ids = [practice.id for practice, _ in preview_practice_rows]
    practice_q_counts = {}
    latest_practice_attempts = {}

    if preview_practice_ids:
        practice_q_counts = dict(
            db.query(
                PracticeQuestion.practice_id,
                func.count(PracticeQuestion.id),
            )
            .filter(PracticeQuestion.practice_id.in_(preview_practice_ids))
            .group_by(PracticeQuestion.practice_id)
            .all()
        )

        attempt_rows = (
            db.query(PracticeAttempt)
            .filter(
                PracticeAttempt.student_id == student.id,
                PracticeAttempt.practice_id.in_(preview_practice_ids),
            )
            .order_by(PracticeAttempt.started_at.desc(), PracticeAttempt.id.desc())
            .all()
        )
        for p_attempt in attempt_rows:
            if p_attempt.practice_id not in latest_practice_attempts:
                latest_practice_attempts[p_attempt.practice_id] = p_attempt

    practice_preview = []
    for practice, subject_name in preview_practice_rows:
        p_attempt = latest_practice_attempts.get(practice.id)
        practice_preview.append({
            "id": practice.id,
            "title": practice.title,
            "subject_id": practice.subject_id,
            "subject_name": subject_name,
            "question_count": practice_q_counts.get(practice.id, 0),
            "attempt_status": p_attempt.status if p_attempt else None,
            "correct_count": p_attempt.correct_count if p_attempt else None,
            "wrong_count": p_attempt.wrong_count if p_attempt else None,
        })

    return {

        "stats": {
            "tryout_tersedia": tryout_tersedia,
            "tryout_diikuti": tryout_diikuti,
            "nilai_terakhir": nilai_terakhir,
            "rata_rata": (
                round(rata_rata, 1) if rata_rata is not None else None
            ),
            "last_attempt_date": last_attempt_date,
        },

        "practice_summary": {
            "published_count": practice_published_count,
            "in_progress_count": practice_in_progress_count,
            "completed_count": practice_completed_count,
        },

        "subject_breakdown": subject_breakdown,

        "score_trend": score_trend,

        "preview": preview,

        "practice_preview": practice_preview,

    }


def _to_naive_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt


def _to_iso_utc(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    aware = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    return aware.isoformat()


def _tryout_schedule_info(tryout: Tryout, now_utc: datetime | None = None) -> dict:
    now = _to_naive_utc(now_utc or datetime.now(timezone.utc))
    start_naive = _to_naive_utc(tryout.start_at)
    end_naive = _to_naive_utc(tryout.end_at)
    if start_naive and now < start_naive:
        schedule_status = "SCHEDULED"
    elif end_naive and now > end_naive:
        schedule_status = "EXPIRED"
    else:
        schedule_status = "OPEN"
    return {
        "start_at": _to_iso_utc(tryout.start_at),
        "end_at": _to_iso_utc(tryout.end_at),
        "schedule_status": schedule_status,
        "requires_access_code": bool(tryout.access_code),
    }


def _filter_tryouts_for_student_assignments(
    db: Session,
    tryouts: list[Tryout],
    current_user: User,
) -> list[Tryout]:
    if not tryouts:
        return []
    tryout_ids = [t.id for t in tryouts]
    assigned_rows = (
        db.query(TryoutAssignment.tryout_id, TryoutAssignment.class_id)
        .filter(TryoutAssignment.tryout_id.in_(tryout_ids))
        .all()
    )
    if not assigned_rows:
        return tryouts

    assigned_by_tryout: dict[int, set[int]] = {}
    for tid, cid in assigned_rows:
        assigned_by_tryout.setdefault(tid, set()).add(cid)

    student_class_ids = {
        r[0]
        for r in db.query(ClassMember.class_id)
        .join(OrgClass, OrgClass.id == ClassMember.class_id)
        .filter(
            ClassMember.user_id == current_user.id,
            OrgClass.is_active.is_(True),
        )
        .all()
    }
    return [
        t
        for t in tryouts
        if t.id not in assigned_by_tryout
        or bool(assigned_by_tryout[t.id] & student_class_ids)
    ]


def _check_student_tryout_assignment(
    db: Session,
    tryout: Tryout,
    student: Student,
    current_user: User,
) -> None:
    assignments = (
        db.query(TryoutAssignment)
        .filter(TryoutAssignment.tryout_id == tryout.id)
        .all()
    )
    if not assignments:
        return

    student_class_ids = {
        r[0]
        for r in db.query(ClassMember.class_id)
        .join(OrgClass, OrgClass.id == ClassMember.class_id)
        .filter(
            ClassMember.user_id == current_user.id,
            OrgClass.is_active.is_(True),
        )
        .all()
    }
    matching = [a for a in assignments if a.class_id in student_class_ids]
    if not matching:
        raise HTTPException(
            status_code=403,
            detail="Tryout ini tidak ditugaskan ke kelas Anda.",
        )

    now = utc_now()
    open_assignments = [
        a
        for a in matching
        if (a.start_at is None or now >= a.start_at)
        and (a.end_at is None or now <= a.end_at)
    ]
    if not open_assignments:
        if any(a.start_at is not None and now < a.start_at for a in matching):
            raise HTTPException(
                status_code=403,
                detail="Tryout belum dibuka untuk kelas Anda.",
            )
        raise HTTPException(
            status_code=403,
            detail="Masa pengerjaan tryout untuk kelas Anda sudah berakhir.",
        )

    limits = [a.max_attempts for a in open_assignments if a.max_attempts is not None]
    if limits:
        allowed_max = max(limits)
        used_attempts = (
            db.query(Attempt.id)
            .filter(
                Attempt.tryout_id == tryout.id,
                Attempt.student_id == student.id,
            )
            .count()
        )
        if used_attempts >= allowed_max:
            raise HTTPException(
                status_code=403,
                detail=f"Batas percobaan tryout ({allowed_max}x) untuk kelas Anda telah tercapai.",
            )


@router.get("/tryouts")
def get_student_tryouts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Mengambil daftar tryout aktif yang tersedia untuk siswa.
    """

    student = get_student(current_user, db)
    require_verified_email(current_user)
    org = ensure_active_organization(db, current_user)

    tryouts = (
        apply_student_content_filter(db.query(Tryout), Tryout, current_user, org)
        .filter(Tryout.is_active == True)
        .order_by(Tryout.created_at.desc())
        .all()
    )
    tryouts = _filter_tryouts_for_student_assignments(db, tryouts, current_user)

    result = []

    for tryout in tryouts:

        # Jumlah soal sebenarnya di paket
        question_count = (
            db.query(TryoutQuestion)
            .filter(
                TryoutQuestion.tryout_id == tryout.id
            )
            .count()
        )

        # Cari mata pelajaran
        subject = (
            db.query(Subject)
            .filter(
                Subject.id == tryout.subject_id
            )
            .first()
        )

        # Cari attempt siswa untuk tryout ini
        latest_attempt = (
            db.query(Attempt)
            .filter(
                Attempt.tryout_id == tryout.id,
                Attempt.student_id == student.id,
            )
            .order_by(
                Attempt.created_at.desc()
            )
            .first()
        )

        result.append({
            "id": tryout.id,
            "title": tryout.title,
            "description": tryout.description,

            "subject_id": tryout.subject_id,
            "subject_name": (
                subject.name
                if subject
                else None
            ),

            "grade": tryout.grade,

            "duration_minutes": (
                tryout.duration_minutes
            ),

            "total_questions": question_count,

            "max_score": tryout.max_score,

            "difficulty": tryout.difficulty,
        **_tryout_schedule_info(tryout),

            "is_active": tryout.is_active,
            **_tryout_schedule_info(tryout),

            # Informasi pengerjaan siswa
            "attempt_id": (
                latest_attempt.id
                if latest_attempt
                else None
            ),

            "attempt_status": (
                latest_attempt.status
                if latest_attempt
                else None
            ),

            "score": (
                latest_attempt.score
                if latest_attempt
                else None
            ),
        })

    return result


# ============================================================
# DETAIL TRYOUT
# ============================================================

@router.get("/tryouts/{tryout_id}")
def get_student_tryout_detail(
    tryout_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Mengambil detail sebuah tryout untuk siswa.
    """

    student = get_student(current_user, db)
    require_verified_email(current_user)
    org = ensure_active_organization(db, current_user)

    tryout = (
        apply_student_content_filter(db.query(Tryout), Tryout, current_user, org)
        .filter(
            Tryout.id == tryout_id,
            Tryout.is_active == True,
        )
        .first()
    )

    if not tryout:
        raise HTTPException(
            status_code=404,
            detail="Tryout tidak ditemukan atau tidak aktif",
        )

    # Mata pelajaran
    subject = (
        db.query(Subject)
        .filter(
            Subject.id == tryout.subject_id
        )
        .first()
    )

    # Soal dalam tryout
    questions = (
        db.query(TryoutQuestion)
        .filter(
            TryoutQuestion.tryout_id == tryout.id
        )
        .order_by(
            TryoutQuestion.question_number
        )
        .all()
    )

    # Attempt terakhir siswa
    latest_attempt = (
        db.query(Attempt)
        .filter(
            Attempt.tryout_id == tryout.id,
            Attempt.student_id == student.id,
        )
        .order_by(
            Attempt.created_at.desc()
        )
        .first()
    )

    return {
        "id": tryout.id,

        "title": tryout.title,

        "description": tryout.description,

        "subject_id": tryout.subject_id,

        "subject_name": (
            subject.name
            if subject
            else None
        ),

        "grade": tryout.grade,

        "duration_minutes": (
            tryout.duration_minutes
        ),

        "total_questions": len(questions),

        "max_score": tryout.max_score,

        "difficulty": tryout.difficulty,
        **_tryout_schedule_info(tryout),

        "is_active": tryout.is_active,

        "attempt_id": (
            latest_attempt.id
            if latest_attempt
            else None
        ),

        "attempt_status": (
            latest_attempt.status
            if latest_attempt
            else None
        ),

        "score": (
            latest_attempt.score
            if latest_attempt
            else None
        ),
    }


# ============================================================
# START TRYOUT
# ============================================================

@router.post("/tryouts/{tryout_id}/start")
def start_tryout(
    tryout_id: int,
    payload: TryoutStartRequest | None = Body(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Memulai tryout dan membuat record t_attempt.
    """

    student = get_student(current_user, db)
    require_verified_email(current_user)
    org = ensure_active_organization(db, current_user)

    # --------------------------------------------------------
    # Pastikan tryout ada dan aktif
    # --------------------------------------------------------

    tryout = (
        apply_student_content_filter(db.query(Tryout), Tryout, current_user, org)
        .filter(
            Tryout.id == tryout_id,
            Tryout.is_active == True,
        )
        .first()
    )

    if not tryout:
        raise HTTPException(
            status_code=404,
            detail="Tryout tidak ditemukan atau tidak aktif",
        )

    # --------------------------------------------------------
    # Pastikan tryout memiliki soal
    # --------------------------------------------------------

    question_count = (
        db.query(TryoutQuestion)
        .filter(
            TryoutQuestion.tryout_id == tryout.id
        )
        .count()
    )

    if question_count == 0:
        raise HTTPException(
            status_code=400,
            detail="Tryout belum memiliki soal",
        )

    # --------------------------------------------------------
    # Cek attempt yang masih berjalan
    # --------------------------------------------------------

    existing_attempt = (
        db.query(Attempt)
        .filter(
            Attempt.tryout_id == tryout.id,
            Attempt.student_id == student.id,
            Attempt.status == "IN_PROGRESS",
        )
        .order_by(
            Attempt.created_at.desc()
        )
        .first()
    )

    if existing_attempt:

        return {
            "success": True,
            "message": "Tryout masih dalam proses",

            "attempt_id": existing_attempt.id,

            "tryout_id": existing_attempt.tryout_id,

            "student_id": existing_attempt.student_id,

            "started_at": existing_attempt.started_at,

            "finished_at": existing_attempt.finished_at,

            "status": existing_attempt.status,

            "score": existing_attempt.score,

            "duration_minutes": (
                tryout.duration_minutes
            ),

            "total_questions": question_count,
        }

    # --------------------------------------------------------
    # Cek jadwal buka/tutup dan PIN/Token akses (untuk attempt baru)
    # --------------------------------------------------------

    schedule_info = _tryout_schedule_info(tryout)
    if schedule_info["schedule_status"] == "SCHEDULED":
        raise HTTPException(
            status_code=403,
            detail="Tryout belum dibuka sesuai jadwal.",
        )
    if schedule_info["schedule_status"] == "EXPIRED":
        raise HTTPException(
            status_code=403,
            detail="Masa pengerjaan tryout sudah berakhir.",
        )

    _check_student_tryout_assignment(db, tryout, student, current_user)

    if tryout.access_code:
        submitted_code = ((payload.access_code if payload else None) or "").strip()
        if not submitted_code:
            raise HTTPException(
                status_code=403,
                detail="Tryout ini memerlukan PIN/Token akses.",
            )
        if submitted_code.upper() != tryout.access_code.strip().upper():
            raise HTTPException(
                status_code=403,
                detail="PIN/Token akses tidak sesuai.",
            )

    # --------------------------------------------------------
    # Buat attempt baru
    # --------------------------------------------------------

    now = utc_now()

    attempt = Attempt(
        student_id=student.id,
        tryout_id=tryout.id,

        started_at=now,

        finished_at=None,

        status="IN_PROGRESS",

        score=None,

        correct_count=0,

        wrong_count=0,

        unanswered_count=question_count,
        organization_id=resolve_write_org_id(current_user),
    )

    db.add(attempt)

    try:

        db.commit()

    except IntegrityError:

        # Race condition: request lain (double-klik tombol
        # "Mulai", atau dua tab dibuka bersamaan) berhasil
        # membuat attempt IN_PROGRESS duluan di antara
        # pengecekan existing_attempt di atas dan commit ini.
        # Index unik parsial uq_attempt_active_per_student_tryout
        # (models.py) menolak insert kedua ini di level
        # database. Alih-alih menampilkan error 500 ke siswa,
        # ambil ulang attempt yang menang duluan dan
        # perlakukan seperti kasus "tryout masih dalam proses".

        db.rollback()

        existing_attempt = (
            db.query(Attempt)
            .filter(
                Attempt.tryout_id == tryout.id,
                Attempt.student_id == student.id,
                Attempt.status == "IN_PROGRESS",
            )
            .order_by(
                Attempt.created_at.desc()
            )
            .first()
        )

        if not existing_attempt:
            # Tidak seharusnya terjadi (IntegrityError tapi
            # tidak ketemu baris yang bentrok) — lempar ulang
            # supaya tidak diam-diam menyembunyikan masalah lain.
            raise

        return {
            "success": True,
            "message": "Tryout masih dalam proses",

            "attempt_id": existing_attempt.id,

            "tryout_id": existing_attempt.tryout_id,

            "student_id": existing_attempt.student_id,

            "started_at": existing_attempt.started_at,

            "finished_at": existing_attempt.finished_at,

            "status": existing_attempt.status,

            "score": existing_attempt.score,

            "duration_minutes": (
                tryout.duration_minutes
            ),

            "total_questions": question_count,
        }

    db.refresh(attempt)

    # --------------------------------------------------------
    # Response
    # --------------------------------------------------------

    return {
        "success": True,

        "message": "Tryout berhasil dimulai",

        "attempt_id": attempt.id,

        "tryout_id": attempt.tryout_id,

        "student_id": attempt.student_id,

        "started_at": attempt.started_at,

        "finished_at": attempt.finished_at,

        "status": attempt.status,

        "score": attempt.score,

        "duration_minutes": (
            tryout.duration_minutes
        ),

        "total_questions": question_count,
    }


# ============================================================
# GET TRYOUT SAYA — DAFTAR ATTEMPT YANG SEDANG BERJALAN
# ============================================================

@router.get("/attempts/ongoing")
def get_ongoing_attempts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Mengambil semua attempt milik siswa yang berstatus IN_PROGRESS,
    supaya bisa dilanjutkan pengerjaannya lewat menu "Tryout Saya".

    Sisa waktu dihitung di server (bukan di frontend) supaya tidak
    tergantung zona waktu browser siswa.
    """

    student = get_student(current_user, db)

    attempts = (
        db.query(Attempt)
        .filter(
            Attempt.student_id == student.id,
            Attempt.status == "IN_PROGRESS",
        )
        .order_by(
            Attempt.started_at.desc()
        )
        .all()
    )

    now = utc_now()

    result = []

    for attempt in attempts:

        tryout = (
            db.query(Tryout)
            .filter(Tryout.id == attempt.tryout_id)
            .first()
        )

        if not tryout:
            continue

        subject = (
            db.query(Subject)
            .filter(Subject.id == tryout.subject_id)
            .first()
        )

        question_count = (
            db.query(TryoutQuestion)
            .filter(TryoutQuestion.tryout_id == tryout.id)
            .count()
        )

        answered_count = (
            db.query(Answer)
            .filter(
                Answer.attempt_id == attempt.id,
                Answer.selected_option.isnot(None),
            )
            .count()
        )

        deadline = attempt.started_at + timedelta(
            minutes=tryout.duration_minutes or 0
        )

        remaining_seconds = int(
            (deadline - now).total_seconds()
        )

        result.append({
            "attempt_id": attempt.id,
            "tryout_id": tryout.id,

            "title": tryout.title,
            "subject_name": subject.name if subject else None,

            "duration_minutes": tryout.duration_minutes,

            "total_questions": question_count,
            "answered_count": answered_count,

            "started_at": attempt.started_at,

            "remaining_seconds": max(0, remaining_seconds),
            "time_expired": remaining_seconds <= 0,
        })

    return result


# ============================================================
# GET RIWAYAT — DAFTAR ATTEMPT YANG SUDAH SELESAI
# ============================================================

@router.get("/attempts/history")
def get_attempt_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Mengambil semua attempt milik siswa yang SUDAH selesai
    (status != IN_PROGRESS), lengkap dengan skor & hasilnya,
    untuk menu "Riwayat" / "Hasil Tryout".
    """

    student = get_student(current_user, db)

    attempts = (
        db.query(Attempt)
        .filter(
            Attempt.student_id == student.id,
            Attempt.status != "IN_PROGRESS",
        )
        .order_by(
            Attempt.finished_at.desc(),
            Attempt.created_at.desc(),
        )
        .all()
    )

    attempt_numbers = compute_attempt_numbers(attempts)

    result = []

    for attempt in attempts:

        tryout = (
            db.query(Tryout)
            .filter(Tryout.id == attempt.tryout_id)
            .first()
        )

        if not tryout:
            continue

        subject = (
            db.query(Subject)
            .filter(Subject.id == tryout.subject_id)
            .first()
        )

        attempt_result = (
            db.query(Result)
            .filter(Result.attempt_id == attempt.id)
            .first()
        )

        attempt_number, attempt_total = attempt_numbers.get(
            attempt.id, (1, 1)
        )

        result.append({
            "attempt_id": attempt.id,
            "tryout_id": tryout.id,

            "title": tryout.title,
            "subject_name": subject.name if subject else None,

            "started_at": attempt.started_at,
            "finished_at": attempt.finished_at,

            "status": attempt.status,

            "attempt_number": attempt_number,
            "attempt_total": attempt_total,

            "total_questions": (
                attempt_result.total_questions
                if attempt_result
                else None
            ),

            "correct_count": (
                attempt_result.correct_count
                if attempt_result
                else attempt.correct_count
            ),

            "wrong_count": (
                attempt_result.wrong_count
                if attempt_result
                else attempt.wrong_count
            ),

            "unanswered_count": (
                attempt_result.unanswered_count
                if attempt_result
                else attempt.unanswered_count
            ),

            "score": (
                attempt_result.score
                if attempt_result
                else attempt.score
            ),

            "max_score": tryout.max_score,

            "percentage": (
                attempt_result.percentage
                if attempt_result
                else None
            ),

            "passed": (
                attempt_result.passed
                if attempt_result
                else None
            ),

            "tab_switches_count": getattr(attempt, "tab_switches_count", 0) or 0,
        })

    return result


# ============================================================
# GET DETAIL HASIL — SATU ATTEMPT (untuk halaman detail hasil)
# ============================================================

@router.get("/attempts/{attempt_id}/result")
def get_attempt_result_detail(
    attempt_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Mengambil detail hasil satu attempt yang sudah selesai,
    termasuk pembahasan tiap soal (jawaban siswa vs kunci).
    """

    student = get_student(current_user, db)

    attempt = (
        db.query(Attempt)
        .filter(
            Attempt.id == attempt_id,
            Attempt.student_id == student.id,
        )
        .first()
    )

    if not attempt:
        raise HTTPException(
            status_code=404,
            detail="Attempt tidak ditemukan",
        )

    if attempt.status == "IN_PROGRESS":
        raise HTTPException(
            status_code=400,
            detail="Tryout ini belum selesai dikerjakan",
        )

    tryout = (
        db.query(Tryout)
        .filter(Tryout.id == attempt.tryout_id)
        .first()
    )

    subject = (
        db.query(Subject)
        .filter(Subject.id == tryout.subject_id)
        .first()
        if tryout
        else None
    )

    attempt_result = (
        db.query(Result)
        .filter(Result.attempt_id == attempt.id)
        .first()
    )

    tryout_questions = (
        db.query(TryoutQuestion)
        .filter(TryoutQuestion.tryout_id == attempt.tryout_id)
        .order_by(TryoutQuestion.question_number)
        .all()
    )

    questions = []

    for tq in tryout_questions:

        question = (
            db.query(Question)
            .filter(Question.id == tq.question_id)
            .first()
        )

        if not question:
            continue

        options = (
            db.query(QuestionOption)
            .filter(QuestionOption.question_id == question.id)
            .order_by(QuestionOption.option_code)
            .all()
        )

        answer = (
            db.query(Answer)
            .filter(
                Answer.attempt_id == attempt.id,
                Answer.question_id == question.id,
            )
            .first()
        )

        correct_option = next(
            (opt for opt in options if opt.is_correct),
            None,
        )

        questions.append({
            "question_number": tq.question_number,
            "question_id": question.id,
            "stimulus_text": question.stimulus_text,
            "question_text": question.question_text,
            "image_position": question.image_position or "AFTER_STIMULUS",
            "has_image": question.image_data is not None,
            "explanation": question.explanation,

            "options": [
                {
                    "code": opt.option_code,
                    "text": opt.option_text,
                }
                for opt in options
            ],

            "selected_option": (
                answer.selected_option if answer else None
            ),

            "correct_option": (
                correct_option.option_code if correct_option else None
            ),

            "is_correct": (
                answer.is_correct if answer else False
            ),
        })

    return {
        "attempt_id": attempt.id,

        "title": tryout.title if tryout else None,
        "subject_name": subject.name if subject else None,

        "started_at": attempt.started_at,
        "finished_at": attempt.finished_at,

        "status": attempt.status,

        "score": (
            attempt_result.score if attempt_result else attempt.score
        ),

        "max_score": tryout.max_score if tryout else None,

        "percentage": (
            attempt_result.percentage if attempt_result else None
        ),

        "passed": (
            attempt_result.passed if attempt_result else None
        ),

        "correct_count": (
            attempt_result.correct_count
            if attempt_result
            else attempt.correct_count
        ),

        "wrong_count": (
            attempt_result.wrong_count
            if attempt_result
            else attempt.wrong_count
        ),

        "unanswered_count": (
            attempt_result.unanswered_count
            if attempt_result
            else attempt.unanswered_count
        ),

        "tab_switches_count": getattr(attempt, "tab_switches_count", 0) or 0,

        "questions": questions,
    }


# ============================================================
# GET SOAL ATTEMPT
# ============================================================

@router.get("/attempts/{attempt_id}")
def get_attempt(
    attempt_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Mengambil data attempt dan soal-soal yang harus dikerjakan siswa.

    Penting:
    - Tidak mengirim is_correct dari QuestionOption.
    - Tidak mengirim explanation.
    """

    student = get_student(current_user, db)
    require_verified_email(current_user)

    # --------------------------------------------------------
    # Cari attempt
    # --------------------------------------------------------

    attempt = (
        db.query(Attempt)
        .filter(
            Attempt.id == attempt_id,
            Attempt.student_id == student.id,
        )
        .first()
    )

    if not attempt:
        raise HTTPException(
            status_code=404,
            detail="Attempt tidak ditemukan",
        )

    # --------------------------------------------------------
    # Cari tryout
    # --------------------------------------------------------

    tryout = (
        db.query(Tryout)
        .filter(
            Tryout.id == attempt.tryout_id
        )
        .first()
    )

    if not tryout:
        raise HTTPException(
            status_code=404,
            detail="Tryout tidak ditemukan",
        )

    # --------------------------------------------------------
    # Ambil soal berdasarkan nomor
    # --------------------------------------------------------

    tryout_questions = (
        db.query(TryoutQuestion)
        .filter(
            TryoutQuestion.tryout_id == tryout.id
        )
        .order_by(
            TryoutQuestion.question_number
        )
        .all()
    )

    questions = []

    for tq in tryout_questions:

        question = (
            db.query(Question)
            .filter(
                Question.id == tq.question_id,
                Question.is_active == True,
            )
            .first()
        )

        if not question:
            continue

        options = (
            db.query(QuestionOption)
            .filter(
                QuestionOption.question_id == question.id
            )
            .order_by(
                QuestionOption.option_code
            )
            .all()
        )

        # ----------------------------------------------------
        # Cari jawaban siswa jika sudah pernah menjawab
        # ----------------------------------------------------

        answer = (
            db.query(Answer)
            .filter(
                Answer.attempt_id == attempt.id,
                Answer.question_id == question.id,
            )
            .first()
        )

        questions.append({
            "question_number": tq.question_number,

            "question_id": question.id,

            "question_text": question.question_text,

            "question_type": question.question_type,

            "difficulty": question.difficulty,

            "true_label": getattr(question, "true_label", "Benar") or "Benar",
            "false_label": getattr(question, "false_label", "Salah") or "Salah",

            "points": tq.points,

            "has_image": question.image_data is not None,
            "stimulus_text": question.stimulus_text,
            "image_position": question.image_position or "AFTER_STIMULUS",

            "options": [
                {
                    "code": option.option_code,
                    "text": option.option_text,
                }
                for option in options
            ],

            "selected_option": (
                answer.selected_option
                if answer
                else None
            ),
        })

    return {
        "attempt_id": attempt.id,

        "tryout_id": tryout.id,

        "title": tryout.title,

        "duration_minutes": tryout.duration_minutes,

        "started_at": attempt.started_at,

        "finished_at": attempt.finished_at,

        "status": attempt.status,

        "total_questions": len(questions),

        "questions": questions,
    }


# ============================================================
# SAVE / UPDATE JAWABAN
# ============================================================

@router.post("/attempts/{attempt_id}/answers")
def save_answer(
    attempt_id: int,
    data: AnswerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Menyimpan atau mengubah jawaban siswa.

    Backend TIDAK memberitahukan apakah jawaban benar.
    """

    student = get_student(current_user, db)
    require_verified_email(current_user)

    # --------------------------------------------------------
    # Cari attempt milik siswa
    # --------------------------------------------------------

    attempt = (
        db.query(Attempt)
        .filter(
            Attempt.id == attempt_id,
            Attempt.student_id == student.id,
        )
        .first()
    )

    if not attempt:
        raise HTTPException(
            status_code=404,
            detail="Attempt tidak ditemukan",
        )

    # --------------------------------------------------------
    # Pastikan masih bisa menjawab
    # --------------------------------------------------------

    if attempt.status != "IN_PROGRESS":
        raise HTTPException(
            status_code=400,
            detail="Tryout sudah tidak dapat dikerjakan",
        )

    # --------------------------------------------------------
    # Pastikan waktu pengerjaan belum habis (dicek di SERVER,
    # bukan cuma mengandalkan timer di frontend)
    # --------------------------------------------------------

    tryout_for_deadline = (
        db.query(Tryout)
        .filter(Tryout.id == attempt.tryout_id)
        .first()
    )

    if not tryout_for_deadline:
        raise HTTPException(
            status_code=404,
            detail="Tryout tidak ditemukan",
        )

    deadline = get_attempt_deadline(
        attempt, tryout_for_deadline
    )

    if utc_now() > deadline:

        # Waktu sudah habis: tutup attempt sekarang juga
        # (auto-submit di server) memakai waktu deadline,
        # supaya siswa tidak bisa memperpanjang waktu dengan
        # menunda request ke endpoint ini.
        finalize_attempt(
            db, attempt, tryout_for_deadline,
            finished_at=deadline,
        )

        raise HTTPException(
            status_code=400,
            detail="Waktu pengerjaan sudah habis. Tryout telah otomatis diselesaikan oleh sistem.",
        )

    # --------------------------------------------------------
    # Pastikan soal termasuk dalam tryout
    # --------------------------------------------------------

    tryout_question = (
        db.query(TryoutQuestion)
        .filter(
            TryoutQuestion.tryout_id == attempt.tryout_id,
            TryoutQuestion.question_id == data.question_id,
        )
        .first()
    )

    if not tryout_question:
        raise HTTPException(
            status_code=400,
            detail="Soal tidak termasuk dalam tryout ini",
        )

    # --------------------------------------------------------
    # Validasi pilihan jawaban
    # --------------------------------------------------------

    if data.selected_option is not None:
        question = db.query(Question).filter(Question.id == data.question_id).first()
        if question and question.question_type == "TRUE_FALSE":
            # For TRUE_FALSE, selected_option is a string like "1:T,2:F,3:T"
            # It can be anything from frontend right now, we just ensure it's not empty string
            if not data.selected_option.strip():
                raise HTTPException(
                    status_code=400,
                    detail="Jawaban tidak boleh kosong",
                )
        elif question and question.question_type == "MULTIPLE_RESPONSE":
            if not data.selected_option.strip():
                raise HTTPException(
                    status_code=400,
                    detail="Jawaban tidak boleh kosong",
                )
        else:
            option = (
                db.query(QuestionOption)
                .filter(
                    QuestionOption.question_id
                    == data.question_id,

                    QuestionOption.option_code
                    == data.selected_option,
                )
                .first()
            )

            if not option:
                raise HTTPException(
                    status_code=400,
                    detail="Pilihan jawaban tidak valid",
                )

    # --------------------------------------------------------
    # Cari jawaban lama
    # --------------------------------------------------------

    answer = (
        db.query(Answer)
        .filter(
            Answer.attempt_id == attempt.id,
            Answer.question_id == data.question_id,
        )
        .first()
    )

    # --------------------------------------------------------
    # UPDATE
    # --------------------------------------------------------

    if answer:

        answer.selected_option = (
            data.selected_option
        )

        answer.answered_at = utc_now()

    # --------------------------------------------------------
    # INSERT
    # --------------------------------------------------------

    else:

        answer = Answer(
            attempt_id=attempt.id,

            question_id=data.question_id,

            selected_option=data.selected_option,

            is_correct=None,

            points_earned=0,

            answered_at=utc_now(),
        )

        db.add(answer)

    db.commit()

    return {
        "success": True,
        "message": "Jawaban berhasil disimpan",
        "attempt_id": attempt.id,
        "question_id": data.question_id,
        "selected_option": data.selected_option,
    }


# ============================================================
# SUBMIT TRYOUT + AUTO GRADING
# ============================================================

@router.post("/attempts/{attempt_id}/submit")
def submit_attempt(
    attempt_id: int,
    data: SubmitAttemptRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Submit tryout dan melakukan penilaian otomatis.
    Menerima telemetri anti-cheat (tab_switches) dari frontend.
    """

    student = get_student(current_user, db)
    require_verified_email(current_user)

    # --------------------------------------------------------
    # Cari attempt
    # --------------------------------------------------------

    attempt = (
        db.query(Attempt)
        .filter(
            Attempt.id == attempt_id,
            Attempt.student_id == student.id,
        )
        .first()
    )

    if not attempt:
        raise HTTPException(
            status_code=404,
            detail="Attempt tidak ditemukan",
        )

    # --------------------------------------------------------
    # Jangan submit dua kali
    # --------------------------------------------------------

    if attempt.status != "IN_PROGRESS":
        raise HTTPException(
            status_code=400,
            detail="Tryout sudah diselesaikan",
        )

    # --------------------------------------------------------
    # Catat telemetri perpindahan tab anti-cheat
    # --------------------------------------------------------

    if data and data.tab_switches is not None:
        attempt.tab_switches_count = max(0, int(data.tab_switches))
        db.flush()

    # --------------------------------------------------------
    # Ambil tryout
    # --------------------------------------------------------

    tryout = (
        db.query(Tryout)
        .filter(
            Tryout.id == attempt.tryout_id
        )
        .first()
    )

    if not tryout:
        raise HTTPException(
            status_code=404,
            detail="Tryout tidak ditemukan",
        )

    # --------------------------------------------------------
    # Cek deadline (dicek di SERVER, bukan cuma timer frontend)
    # --------------------------------------------------------

    deadline = get_attempt_deadline(attempt, tryout)

    now = utc_now()

    # Kalau submit datang setelah deadline, catat waktu selesai
    # sebagai waktu deadline (bukan waktu request diterima),
    # supaya siswa tidak bisa memperpanjang waktu pengerjaan
    # dengan menunda pengiriman request submit.
    finished_at = min(now, deadline)

    # --------------------------------------------------------
    # Nilai & tutup attempt (logic penilaian dipakai bersama
    # dengan auto-expire di endpoint save_answer)
    # --------------------------------------------------------

    result_data = finalize_attempt(
        db, attempt, tryout, finished_at=finished_at,
    )

    # --------------------------------------------------------
    # Response
    # --------------------------------------------------------

    return {
        **result_data,
        "message": "Tryout berhasil diselesaikan",
    }

# ============================================================
# ANALISIS KELEMAHAN SISWA
# ============================================================

@router.get("/weakness-analysis", response_model=list[SubjectWeaknessAnalysis])
def get_weakness_analysis(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    student = get_student(current_user, db)

    attempts = db.query(Attempt).filter(
        Attempt.student_id == student.id,
        Attempt.finished_at != None,
        Attempt.score != None
    ).all()

    if not attempts:
        return []
        
    attempt_ids = [a.id for a in attempts]
    
    
    import schemas
    
    # query all answers for this student
    # join with question to get subject_id
    answers = (
        db.query(Answer, Question.subject_id)
        .join(Question, Answer.question_id == Question.id)
        .filter(Answer.attempt_id.in_(attempt_ids))
        .all()
    )
    
    # Group by subject
    subject_stats = {}
    
    for ans, subj_id in answers:
        if subj_id not in subject_stats:
            subject_stats[subj_id] = {
                "total_answered": 0,
                "correct_count": 0,
                "wrong_count": 0,
                "blank_count": 0
            }
            
        subject_stats[subj_id]["total_answered"] += 1
        if not ans.selected_option:
            subject_stats[subj_id]["blank_count"] += 1
        elif ans.is_correct:
            subject_stats[subj_id]["correct_count"] += 1
        else:
            subject_stats[subj_id]["wrong_count"] += 1

    # Format result
    result = []
    subjects = db.query(Subject).filter(Subject.id.in_(subject_stats.keys())).all()
    subject_map = {s.id: s.name for s in subjects}
    
    for subj_id, stats in subject_stats.items():
        total = stats["total_answered"]
        accuracy = (stats["correct_count"] / total * 100) if total > 0 else 0.0
        
        result.append({
            "subject_id": subj_id,
            "subject_name": subject_map.get(subj_id, "Unknown"),
            "total_answered": total,
            "correct_count": stats["correct_count"],
            "wrong_count": stats["wrong_count"],
            "blank_count": stats["blank_count"],
            "accuracy_percentage": round(accuracy, 1)
        })
        
    # Sort by lowest accuracy (weakest first)
    result.sort(key=lambda x: x["accuracy_percentage"])
    
    return result


@router.get("/topic-weakness-analysis", response_model=list[TopicWeaknessAnalysis])
def get_topic_weakness_analysis(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = get_student(current_user, db)

    attempts = db.query(Attempt.id).filter(
        Attempt.student_id == student.id,
        Attempt.finished_at != None,
        Attempt.score != None,
    ).all()

    if not attempts:
        return []

    attempt_ids = [a.id for a in attempts]
    answers = (
        db.query(
            Answer.selected_option,
            Answer.is_correct,
            Question.subject_id,
            Question.materi,
            Question.sub_materi,
        )
        .join(Question, Answer.question_id == Question.id)
        .filter(
            Answer.attempt_id.in_(attempt_ids),
            Question.materi != None,
            Question.materi != "",
        )
        .all()
    )

    if not answers:
        return []

    topic_stats: dict[tuple[int, str, str | None], dict[str, int]] = {}
    for selected_option, is_correct, subj_id, materi, sub_materi in answers:
        key = (subj_id, materi, sub_materi)
        if key not in topic_stats:
            topic_stats[key] = {
                "total_answered": 0,
                "correct_count": 0,
                "wrong_count": 0,
                "blank_count": 0,
            }
        topic_stats[key]["total_answered"] += 1
        if not selected_option:
            topic_stats[key]["blank_count"] += 1
        elif is_correct:
            topic_stats[key]["correct_count"] += 1
        else:
            topic_stats[key]["wrong_count"] += 1

    subject_ids = {key[0] for key in topic_stats}
    materi_values = {key[1] for key in topic_stats}
    subjects = db.query(Subject).filter(Subject.id.in_(subject_ids)).all()
    subject_map = {s.id: s.name for s in subjects}

    practice_rows = (
        db.query(
            Practice.id,
            Practice.title,
            Practice.subject_id,
            Question.materi,
            Question.sub_materi,
        )
        .join(PracticeQuestion, PracticeQuestion.practice_id == Practice.id)
        .join(Question, Question.id == PracticeQuestion.question_id)
        .filter(
            Practice.status == "PUBLISHED",
            Practice.subject_id.in_(subject_ids),
            Question.materi.in_(materi_values),
        )
        .distinct()
        .all()
    )

    by_subtopic: dict[tuple[int, str, str | None], dict[int, str]] = {}
    by_topic: dict[tuple[int, str], dict[int, str]] = {}
    for pid, ptitle, psubj, pmateri, psub in practice_rows:
        by_subtopic.setdefault((psubj, pmateri, psub), {})[pid] = ptitle
        by_topic.setdefault((psubj, pmateri), {})[pid] = ptitle

    result: list[TopicWeaknessAnalysis] = []
    for (subj_id, materi, sub_materi), stats in topic_stats.items():
        total = stats["total_answered"]
        acc = round((stats["correct_count"] / total) * 100, 1) if total > 0 else 0.0
        subj_name = subject_map.get(subj_id, "Tidak Diketahui")

        recommendations: list[RecommendedPracticeItem] = []
        if acc < 70.0:
            matched: dict[int, str] = {}
            for pid, ptitle in by_subtopic.get((subj_id, materi, sub_materi), {}).items():
                matched[pid] = ptitle
            for pid, ptitle in by_topic.get((subj_id, materi), {}).items():
                if pid not in matched:
                    matched[pid] = ptitle
            for pid, ptitle in list(matched.items())[:3]:
                recommendations.append(
                    RecommendedPracticeItem(
                        practice_id=pid,
                        title=ptitle,
                        subject_name=subj_name,
                    )
                )

        result.append(
            TopicWeaknessAnalysis(
                subject_id=subj_id,
                subject_name=subj_name,
                materi=materi,
                sub_materi=sub_materi,
                total_answered=total,
                correct_count=stats["correct_count"],
                wrong_count=stats["wrong_count"],
                blank_count=stats["blank_count"],
                accuracy_percentage=acc,
                recommended_practices=recommendations,
            )
        )

    result.sort(key=lambda x: (x.accuracy_percentage, -x.total_answered))
    return result


# ============================================================
# BOOKMARK SOAL & LATIHAN ULANG SOAL SALAH (MISTAKE REVIEW)
# ============================================================

class ReviewCheckRequest(BaseModel):
    question_id: int
    selected_option: str


@router.get("/bookmarks")
def get_student_bookmarks(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.SISWA, Role.DEMO_VIEWER)),
):
    student = get_student(current_user, db)
    rows = (
        db.query(
            StudentQuestionBookmark.question_id,
            StudentQuestionBookmark.created_at,
            Subject.name.label("subject_name"),
            Question.materi,
            Question.sub_materi,
        )
        .join(Question, Question.id == StudentQuestionBookmark.question_id)
        .outerjoin(Subject, Subject.id == Question.subject_id)
        .filter(
            StudentQuestionBookmark.student_id == student.id,
            Question.is_active == True,
        )
        .order_by(StudentQuestionBookmark.created_at.desc())
        .all()
    )
    return {
        "question_ids": [r.question_id for r in rows],
        "bookmarks": [
            {
                "question_id": r.question_id,
                "subject_name": r.subject_name,
                "materi": r.materi,
                "sub_materi": r.sub_materi,
                "created_at": r.created_at,
            }
            for r in rows
        ],
    }


@router.post("/bookmarks/{question_id}")
def toggle_student_bookmark(
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.SISWA)),
):
    student = get_student(current_user, db)
    require_verified_email(current_user)
    org = ensure_active_organization(db, current_user)
    question_exists = (
        apply_student_content_filter(db.query(Question.id), Question, current_user, org)
        .filter(Question.id == question_id, Question.is_active == True)
        .first()
    )
    if not question_exists:
        raise HTTPException(status_code=404, detail="Soal tidak ditemukan.")

    existing = (
        db.query(StudentQuestionBookmark)
        .filter(
            StudentQuestionBookmark.student_id == student.id,
            StudentQuestionBookmark.question_id == question_id,
        )
        .first()
    )
    if existing:
        db.delete(existing)
        db.commit()
        return {"question_id": question_id, "bookmarked": False}

    db.add(
        StudentQuestionBookmark(
            student_id=student.id,
            question_id=question_id,
            organization_id=resolve_write_org_id(current_user),
        )
    )
    db.commit()
    return {"question_id": question_id, "bookmarked": True}


@router.get("/review-practice/summary")
def get_review_practice_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.SISWA, Role.DEMO_VIEWER)),
):
    student = get_student(current_user, db)
    require_verified_email(current_user)
    org = ensure_active_organization(db, current_user)

    wrong_count = (
        apply_student_content_filter(
            db.query(func.count(func.distinct(Answer.question_id)))
            .join(Attempt, Attempt.id == Answer.attempt_id)
            .join(Question, Question.id == Answer.question_id),
            Question,
            current_user,
            org,
        )
        .filter(
            Attempt.student_id == student.id,
            Attempt.status == "SUBMITTED",
            Answer.is_correct == False,
            Question.is_active == True,
        )
        .scalar()
        or 0
    )

    bookmark_count = (
        apply_student_content_filter(
            db.query(func.count(StudentQuestionBookmark.id))
            .join(Question, Question.id == StudentQuestionBookmark.question_id),
            Question,
            current_user,
            org,
        )
        .filter(
            StudentQuestionBookmark.student_id == student.id,
            Question.is_active == True,
        )
        .scalar()
        or 0
    )

    return {
        "wrong_count": int(wrong_count),
        "bookmark_count": int(bookmark_count),
    }


@router.get("/review-practice/questions")
def get_review_practice_questions(
    mode: str = Query("wrong", pattern="^(wrong|bookmarks)$"),
    subject_id: int | None = Query(None),
    limit: int = Query(20, ge=1, le=30),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.SISWA, Role.DEMO_VIEWER)),
):
    student = get_student(current_user, db)
    require_verified_email(current_user)
    org = ensure_active_organization(db, current_user)

    if mode == "bookmarks":
        q_id_rows = (
            apply_student_content_filter(
                db.query(StudentQuestionBookmark.question_id)
                .join(Question, Question.id == StudentQuestionBookmark.question_id),
                Question,
                current_user,
                org,
            )
            .filter(
                StudentQuestionBookmark.student_id == student.id,
                Question.is_active == True,
                *(
                    [Question.subject_id == subject_id]
                    if subject_id is not None
                    else []
                ),
            )
            .order_by(StudentQuestionBookmark.created_at.desc())
            .limit(limit)
            .all()
        )
        question_ids = [row[0] for row in q_id_rows]
    else:
        q_id_rows = (
            apply_student_content_filter(
                db.query(Answer.question_id, func.max(Attempt.finished_at).label("last_seen"))
                .join(Attempt, Attempt.id == Answer.attempt_id)
                .join(Question, Question.id == Answer.question_id),
                Question,
                current_user,
                org,
            )
            .filter(
                Attempt.student_id == student.id,
                Attempt.status == "SUBMITTED",
                Answer.is_correct == False,
                Question.is_active == True,
                *(
                    [Question.subject_id == subject_id]
                    if subject_id is not None
                    else []
                ),
            )
            .group_by(Answer.question_id)
            .order_by(func.max(Attempt.finished_at).desc())
            .limit(limit)
            .all()
        )
        question_ids = [row[0] for row in q_id_rows]

    if not question_ids:
        return {"mode": mode, "questions": []}

    question_rows = (
        db.query(
            Question.id,
            Question.subject_id,
            Subject.name.label("subject_name"),
            Question.question_text,
            Question.stimulus_text,
            Question.image_position,
            Question.question_type,
            Question.true_label,
            Question.false_label,
            Question.materi,
            Question.sub_materi,
            Question.image_data.is_not(None).label("has_image"),
        )
        .outerjoin(Subject, Subject.id == Question.subject_id)
        .filter(Question.id.in_(question_ids))
        .all()
    )
    question_map = {row.id: row for row in question_rows}

    options_rows = (
        db.query(QuestionOption)
        .filter(QuestionOption.question_id.in_(question_ids))
        .order_by(QuestionOption.option_code.asc())
        .all()
    )
    options_by_qid: dict[int, list[dict]] = {}
    for opt in options_rows:
        options_by_qid.setdefault(opt.question_id, []).append(
            {
                "option_code": opt.option_code,
                "option_text": opt.option_text,
            }
        )

    questions_payload = []
    for qid in question_ids:
        row = question_map.get(qid)
        if not row:
            continue
        questions_payload.append(
            {
                "question_id": row.id,
                "subject_id": row.subject_id,
                "subject_name": row.subject_name,
                "question_text": row.question_text,
                "stimulus_text": row.stimulus_text,
                "image_position": row.image_position or "AFTER_STIMULUS",
                "has_image": bool(row.has_image),
                "question_type": row.question_type or "MULTIPLE_CHOICE",
                "true_label": row.true_label or "Benar",
                "false_label": row.false_label or "Salah",
                "materi": row.materi,
                "sub_materi": row.sub_materi,
                "options": options_by_qid.get(row.id, []),
            }
        )

    return {"mode": mode, "questions": questions_payload}


@router.post("/review-practice/check")
def check_review_practice_answer(
    data: ReviewCheckRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.SISWA)),
):
    student = get_student(current_user, db)
    require_verified_email(current_user)
    org = ensure_active_organization(db, current_user)
    question = (
        apply_student_content_filter(db.query(Question), Question, current_user, org)
        .filter(Question.id == data.question_id, Question.is_active == True)
        .first()
    )
    if not question:
        raise HTTPException(status_code=404, detail="Soal tidak ditemukan.")

    # Pastikan soal memang pernah muncul di attempt atau bookmark siswa
    allowed_in_bookmark = (
        db.query(StudentQuestionBookmark.id)
        .filter(
            StudentQuestionBookmark.student_id == student.id,
            StudentQuestionBookmark.question_id == question.id,
        )
        .first()
    )
    allowed_in_attempt = (
        db.query(Answer.id)
        .join(Attempt, Attempt.id == Answer.attempt_id)
        .filter(
            Attempt.student_id == student.id,
            Attempt.status == "SUBMITTED",
            Answer.question_id == question.id,
        )
        .first()
    )
    if not allowed_in_bookmark and not allowed_in_attempt:
        raise HTTPException(status_code=403, detail="Soal tidak termasuk riwayat belajar Anda.")

    options = (
        db.query(QuestionOption)
        .filter(QuestionOption.question_id == question.id)
        .order_by(QuestionOption.option_code.asc())
        .all()
    )
    is_correct, correct_answers = grade_question_answer(
        question, options, data.selected_option
    )

    return {
        "question_id": question.id,
        "is_correct": is_correct,
        "correct_answers": correct_answers,
        "explanation": question.explanation or "",
    }
