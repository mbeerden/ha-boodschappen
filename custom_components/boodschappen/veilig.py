"""Webpagina's ophalen zonder dat dat een weg naar het eigen netwerk wordt.

Links komen van gebruikers en van andermans websites (sitemaps, doorverwijzingen). Alleen openbare adressen mogen.
"""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urljoin, urlsplit

import aiohttp
from aiohttp.abc import AbstractResolver

MAX_DOORVERWIJZINGEN = 5
TOEGESTAAN: set[str] = set()  # alleen voor de tests: lokale nepsites
INTERN = "Adressen in je eigen netwerk worden niet opgehaald"


def is_openbaar(adres: str) -> bool:
    try:
        return ipaddress.ip_address(adres.split("%")[0]).is_global
    except ValueError:
        return False


def controleer_url(url: str) -> None:
    """Alleen http(s), en geen letterlijk intern IP-adres (namen controleert de resolver bij het verbinden)."""
    p = urlsplit(url)
    host = (p.hostname or "").rstrip(".").lower()
    if p.scheme.lower() not in ("http", "https") or not host:
        raise ValueError("Dat is geen geldig webadres")
    if host in TOEGESTAAN:
        return
    try:
        ipaddress.ip_address(host.split("%")[0])
    except ValueError:
        return  # een naam
    if not is_openbaar(host):
        raise ValueError(INTERN)


class OpenbareResolver(AbstractResolver):
    """Weigert namen die naar een intern adres wijzen, op het moment van verbinden."""

    def __init__(self) -> None:
        self._echt = aiohttp.ThreadedResolver()

    async def resolve(self, host: str, port: int = 0, family: socket.AddressFamily = socket.AF_INET):
        gevonden = await self._echt.resolve(host, port, family)
        if host.lower() not in TOEGESTAAN and not all(is_openbaar(g["host"]) for g in gevonden):
            raise OSError(INTERN)
        return gevonden

    async def close(self) -> None:
        await self._echt.close()


async def haal_tekst(session: aiohttp.ClientSession, url: str, max_bytes: int, headers: dict, tijd: float = 25) -> str:
    """Pagina ophalen: elke doorverwijzing opnieuw gecontroleerd, en nooit meer dan max_bytes in het geheugen."""
    for _ in range(MAX_DOORVERWIJZINGEN + 1):
        controleer_url(url)
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=tijd), headers=headers,
                               allow_redirects=False) as resp:
            if resp.status in (301, 302, 303, 307, 308) and resp.headers.get("Location"):
                url = urljoin(url, resp.headers["Location"])
                continue
            if resp.status >= 400:
                raise ValueError(f"Niet bereikbaar (HTTP {resp.status})")
            data = bytearray()
            async for stuk in resp.content.iter_chunked(65536):
                data += stuk
                if len(data) >= max_bytes:
                    break
            tekenset = resp.charset or "utf-8"
        try:
            return bytes(data[:max_bytes]).decode(tekenset, errors="replace")
        except LookupError:  # onbekende tekenset opgegeven door de site
            return bytes(data[:max_bytes]).decode("utf-8", errors="replace")
    raise ValueError("Te veel doorverwijzingen")
