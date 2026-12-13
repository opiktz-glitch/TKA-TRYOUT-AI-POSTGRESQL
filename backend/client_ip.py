"""Ekstraksi IP klien yang aman dari spoofing header proxy."""

import ipaddress
from functools import lru_cache

from fastapi import Request

import config


@lru_cache(maxsize=1)
def _trusted_proxy_networks() -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    networks = []
    for raw in config.TRUSTED_PROXIES:
        try:
            networks.append(ipaddress.ip_network(raw, strict=False))
        except ValueError:
            continue
    return tuple(networks)


def _is_trusted_proxy(host: str | None) -> bool:
    if not host:
        return False
    try:
        addr = ipaddress.ip_address(host.strip())
    except ValueError:
        return False
    return any(addr in net for net in _trusted_proxy_networks())


def get_client_ip(request: Request) -> str:
    """Ambil IP klien; hanya percayai header proxy bila peer termasuk TRUSTED_PROXIES."""
    peer_host = request.client.host if request.client and request.client.host else ""
    if _is_trusted_proxy(peer_host):
        cf_ip = request.headers.get("cf-connecting-ip", "").strip()
        if cf_ip:
            return cf_ip
        real_ip = request.headers.get("x-real-ip", "").strip()
        if real_ip:
            return real_ip
        forwarded_for = request.headers.get("x-forwarded-for", "").strip()
        if forwarded_for:
            first_ip = forwarded_for.split(",")[0].strip()
            if first_ip:
                return first_ip
    return peer_host or "unknown"
