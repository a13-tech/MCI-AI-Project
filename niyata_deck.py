"""NIYATA V2 — MCI Control Deck (14 Des 2026).

Halaman publik: /niyataalazhar27
- Dashboard absensi & kedisiplinan RFID untuk proyek STEAM Niyata (Kelompok 1).
- Semua logika jalan di browser: Web Bluetooth ke ESP32 (Nordic UART Service), mode simulasi,
  log dan kunci kartu disimpan di localStorage perangkat masing-masing. Server tidak menyimpan apa pun.
- Web Bluetooth hanya jalan di HTTPS (mci-ai.my.id sudah HTTPS) dan di browser Chrome/Edge Android/desktop.
- noindex: halaman tugas sekolah, tidak perlu muncul di mesin pencari.
"""
import hashlib
import os

from flask import Blueprint, Response, redirect, request

bp = Blueprint("niyata_deck", __name__)

_BERKAS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "niyata-v2.html")
_CACHE = {}


def _halaman():
    if not _CACHE:
        raw = open(_BERKAS, "rb").read()
        _CACHE.update(raw=raw, etag='"' + hashlib.md5(raw).hexdigest()[:16] + '"')
    return _CACHE


@bp.route("/niyataalazhar27")
def halaman():
    p = _halaman()
    if request.headers.get("If-None-Match") == p["etag"]:
        return Response(status=304, headers={"ETag": p["etag"]})
    return Response(p["raw"], mimetype="text/html",
                    headers={"Cache-Control": "public, max-age=300", "ETag": p["etag"],
                             "X-Robots-Tag": "noindex, nofollow"})


@bp.route("/niyataalazhar27/")
def halaman_garis_miring():
    return redirect("/niyataalazhar27", code=301)
