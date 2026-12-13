"""Layanan pengiriman email (Gmail SMTP STARTTLS + antrean t_email_outbox).

Satu antarmuka `send_email(db, to_email, template, context)` membungkus
penyimpanan antrean dan pengiriman sinkron berbatas timeout pendek (~5 detik)
agar kompatibel dengan Docker persisten maupun Vercel serverless.
"""

from datetime import timedelta
from email.message import EmailMessage
import logging
import smtplib
import ssl

import config
from database import utc_now
from models import EmailOutbox
from sqlalchemy import func
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

MAX_OUTBOX_ATTEMPTS = 5


def _render_email(template: str, context: dict) -> tuple[str, str]:
    full_name = (context.get("full_name") or "Pengguna").strip()
    action_url = context.get("action_url") or ""
    if template == "VERIFY_EMAIL":
        subject = "Verifikasi Email Akun TKA TryOut"
        body = (
            f"Halo {full_name},\n\n"
            "Terima kasih telah mendaftar di TKA TryOut.\n"
            "Silakan verifikasi alamat email Anda melalui tautan berikut (berlaku 24 jam):\n"
            f"{action_url}\n\n"
            "Jika Anda tidak merasa mendaftar, abaikan email ini.\n"
        )
        return subject, body

    if template == "RESET_PASSWORD":
        subject = "Reset Kata Sandi TKA TryOut"
        body = (
            f"Halo {full_name},\n\n"
            "Kami menerima permintaan untuk mengatur ulang kata sandi akun Anda.\n"
            "Gunakan tautan sekali pakai berikut (berlaku 45 menit):\n"
            f"{action_url}\n\n"
            "Jika Anda tidak meminta reset kata sandi, abaikan email ini.\n"
        )
        return subject, body

    if template == "ORG_APPLICATION_APPROVED":
        org_name = (context.get("org_name") or "Organisasi Anda").strip()
        join_code = (context.get("join_code") or "-").strip()
        subject = f"Pengajuan Organisasi Disetujui — {org_name}"
        body = (
            f"Halo {full_name},\n\n"
            f"Selamat! Pengajuan organisasi \"{org_name}\" telah disetujui.\n"
            f"Kode gabung awal organisasi: {join_code}\n"
            f"Masuk ke portal pengelola di: {action_url}\n"
        )
        return subject, body

    if template == "ORG_APPLICATION_REJECTED":
        org_name = (context.get("org_name") or "Organisasi").strip()
        reason = (context.get("reason") or "-").strip()
        subject = f"Status Pengajuan Organisasi — {org_name}"
        body = (
            f"Halo {full_name},\n\n"
            f"Mohon maaf, pengajuan organisasi \"{org_name}\" belum dapat disetujui.\n"
            f"Alasan: {reason}\n\n"
            "Anda dapat memperbarui pengajuan atau menghubungi tim kami jika ada pertanyaan.\n"
        )
        return subject, body

    if template == "ORG_INVITE":
        org_name = (context.get("org_name") or "Organisasi").strip()
        role_label = (context.get("role") or "Anggota").strip()
        subject = f"Undangan Bergabung ke {org_name} ({role_label})"
        body = (
            f"Halo {full_name},\n\n"
            f"Anda diundang bergabung ke \"{org_name}\" sebagai {role_label}.\n"
            f"Buka tautan berikut untuk menerima undangan:\n{action_url}\n"
        )
        return subject, body

    if template == "ORG_APP_SUBMITTED":
        org_name = context.get("org_name") or "Organisasi"
        applicant_name = context.get("applicant_name") or "-"
        applicant_email = context.get("applicant_email") or "-"
        city = context.get("city") or "-"
        whatsapp = context.get("whatsapp") or "-"
        action_url = context.get("action_url") or f"{config.APP_BASE_URL}/organizations"
        subject = f"[TKA Tryout] Pengajuan Organisasi Baru: {org_name}"
        body = (
            "Halo Super Admin,\n\n"
            f"Ada pengajuan organisasi baru yang menunggu tinjauan:\n"
            f"- Nama Organisasi: {org_name}\n"
            f"- Pemohon: {applicant_name} ({applicant_email})\n"
            f"- Kota: {city}\n"
            f"- WhatsApp: {whatsapp}\n\n"
            f"Buka halaman moderasi untuk menyetujui atau menolak:\n{action_url}\n"
        )
        return subject, body

    raise ValueError(f"Template email tidak dikenal: {template}")


def _sent_today_count(db: Session) -> int:
    since = utc_now() - timedelta(hours=24)
    return (
        db.query(func.count(EmailOutbox.id))
        .filter(
            EmailOutbox.status == "SENT",
            EmailOutbox.sent_at >= since,
        )
        .scalar()
        or 0
    )


def _deliver_smtp(to_email: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = config.MAIL_FROM or config.SMTP_USER
    msg["To"] = to_email
    msg.set_content(body)

    context = ssl.create_default_context()
    with smtplib.SMTP(
        config.SMTP_HOST,
        config.SMTP_PORT,
        timeout=config.SMTP_TIMEOUT_SECONDS,
    ) as server:
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()
        server.login(config.SMTP_USER, config.SMTP_PASSWORD)
        server.send_message(msg)


def _attempt_outbox_delivery(db: Session, entry: EmailOutbox) -> None:
    if not config.SMTP_USER or not config.SMTP_PASSWORD:
        entry.status = "PENDING"
        entry.last_error = "SMTP_USER/SMTP_PASSWORD belum dikonfigurasi"
        return

    if _sent_today_count(db) >= config.SMTP_DAILY_LIMIT:
        entry.status = "RETRY"
        entry.last_error = "Batas kirim email harian tercapai"
        return

    entry.attempts = (entry.attempts or 0) + 1
    try:
        subject, body = _render_email(entry.template, entry.payload or {})
        _deliver_smtp(entry.to_email, subject, body)
        entry.status = "SENT"
        entry.sent_at = utc_now()
        entry.last_error = None
    except Exception as exc:
        logger.warning("Gagal mengirim email outbox #%s: %s", entry.id, exc)
        entry.last_error = str(exc)[:500]
        entry.status = "FAILED" if entry.attempts >= MAX_OUTBOX_ATTEMPTS else "RETRY"


def send_email(
    db: Session,
    to_email: str,
    template: str,
    context: dict,
) -> EmailOutbox:
    """Catat email ke `t_email_outbox` dan coba kirim sinkron dengan timeout pendek."""
    entry = EmailOutbox(
        to_email=to_email.strip().lower(),
        template=template,
        payload=context,
        status="PENDING",
        attempts=0,
    )
    db.add(entry)
    db.flush()

    _attempt_outbox_delivery(db, entry)
    return entry


def process_pending_outbox(db: Session, limit: int = 20) -> int:
    """Proses ulang antrean `PENDING`/`RETRY` saat startup atau cron."""
    if not config.SMTP_USER or not config.SMTP_PASSWORD:
        return 0

    pending = (
        db.query(EmailOutbox)
        .filter(
            EmailOutbox.status.in_(["PENDING", "RETRY"]),
            EmailOutbox.attempts < MAX_OUTBOX_ATTEMPTS,
        )
        .order_by(EmailOutbox.created_at.asc())
        .limit(limit)
        .all()
    )
    sent = 0
    for entry in pending:
        _attempt_outbox_delivery(db, entry)
        if entry.status == "SENT":
            sent += 1
    if pending:
        db.commit()
    return sent
