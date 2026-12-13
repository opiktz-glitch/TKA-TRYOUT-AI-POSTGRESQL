"""Verifikasi token Cloudflare Turnstile untuk endpoint publik."""

import logging

import config
from fastapi import HTTPException, status
import httpx

logger = logging.getLogger(__name__)

TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


async def verify_turnstile_token(token: str | None, remote_ip: str | None = None) -> None:
    """Validasi token Turnstile bila `TURNSTILE_SECRET_KEY` dikonfigurasi.

    Di lingkungan dev/test tanpa `TURNSTILE_SECRET_KEY`, pemeriksaan dilewati.
    """
    if not config.TURNSTILE_SECRET_KEY:
        return

    clean_token = (token or "").strip()
    if not clean_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verifikasi keamanan (Turnstile) wajib diselesaikan.",
        )

    payload = {
        "secret": config.TURNSTILE_SECRET_KEY,
        "response": clean_token,
    }
    if remote_ip and remote_ip != "unknown":
        payload["remoteip"] = remote_ip

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(TURNSTILE_VERIFY_URL, data=payload)
            data = resp.json()
    except Exception as exc:
        logger.warning("Gagal menghubungi Cloudflare Turnstile: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Layanan verifikasi keamanan sedang sibuk. Coba lagi sebentar.",
        ) from exc

    if not data.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verifikasi keamanan tidak valid atau kedaluwarsa. Muat ulang tantangan.",
        )
