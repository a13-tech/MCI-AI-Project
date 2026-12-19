"""Logika 11 fitur baru MCI Cakra (CEO 19 Des 2026), tanpa Flask dan tanpa mesin AI.

Semua yang bisa dihitung tanpa AI ada di sini, supaya bisa dites tanpa internet dan tanpa kunci API
(jalankan: python -m unittest tests.test_cakra_fitur -v). main.py hanya memanggil fungsi-fungsi ini dari endpoint-nya.

Analogi: main.py itu kasir di depan toko, modul ini dapurnya. Kasir menerima pesanan dan mengecek kartu anggota,
dapur yang memasak. Dapur bisa dicoba sendiri tanpa membuka toko.

Fitur yang tidak memakai token AI sama sekali: ekspor .md, Smart Router, Peta Kepastian Fakta, analisis Adu Catur,
resep MCP, kalkulator BOM & daya. Fitur yang memakai AI (Snapshot, Debat, Circuit Guard, kuis dari PDF, Reverse Engineering)
hanya menyimpan prompt dan pembersih jawabannya di sini.
"""
import re
from datetime import datetime, timedelta, timezone

WIB = timezone(timedelta(hours=7))

# ---------- Rilis & kuota ----------
# Nama fitur (dipakai UI dan saklar rilis). Semua tersembunyi untuk akun umum sampai CEO membukanya.
FITUR = ("ekspor_md", "router", "snapshot", "kepastian", "bom", "catur_gaya", "resep_mcp", "kuis_pdf", "debat", "guard", "rekayasa")

# Fitur yang memakai banyak token: tidak ada di Paket Gratis (CEO 19 Des 2026: "yang makan token banyak jangan sediain di free").
# Per hari (WIB): (gratis, Plus/Startup/Select, Professional). 0 = tidak tersedia di paket itu.
KUOTA = {
    "snapshot": (0, 5, 20),    # membaca seluruh obrolan dalam satu folder
    "kuis_pdf": (0, 5, 20),    # membaca seluruh isi PDF
    "debat": (0, 3, 10),       # 4 panggilan mesin: kumpulkan sumber, pro, kontra, penengah
    "guard": (0, 5, 20),       # membaca foto/skematik rangkaian
    "rekayasa": (0, 3, 10),    # membaca foto papan sirkuit
}
NAMA_KUOTA = {"snapshot": "Project Snapshot", "kuis_pdf": "kuis dari PDF", "debat": "Debat Terstruktur", "guard": "Circuit Guard",
              "rekayasa": "Reverse Engineering"}


def tingkat_batas(nama, tingkat):
    """tingkat: 0 gratis, 1 Plus/tim, 2 Professional. Balik batas harian (0 = terkunci)."""
    return KUOTA[nama][max(0, min(2, int(tingkat)))]


def _bersih_baris(t, maks=200):
    return re.sub(r"\s+", " ", str(t or "")).strip()[:maks]


def _sumber_bersih(sumber, maks=40):
    out = []
    for s in (sumber if isinstance(sumber, list) else [])[:maks]:
        if not isinstance(s, dict):
            continue
        url = str(s.get("url") or "").strip()
        if url and not re.match(r"^https?://", url, re.I):
            url = ""
        out.append({"judul": _bersih_baris(s.get("judul") or url or "Sumber", 200), "url": url[:600]})
    return out


# ---------- 9. EKSPOR LAPORAN .md ----------
def _md_judul(t):
    return _bersih_baris(t, 110).replace("#", "").strip() or "Riset MCI Cakra"


def _md_tautan(s):
    j = s["judul"].replace("[", "(").replace("]", ")")
    return f"[{j}]({s['url']})" if s["url"] else j


def ekspor_md(judul, pesan, waktu=None):
    """Satu obrolan (atau satu jawaban) -> Markdown terstruktur: front matter, tanya-jawab bernomor, sumber per jawaban,
    dan daftar semua sumber di akhir. Penanda rujukan [n] di teks jawaban dibiarkan, dan merujuk ke daftar sumber jawaban itu.
    pesan: [{"role": "user"|"model", "text": str, "sumber": [{"judul","url"}]}]."""
    waktu = waktu or datetime.now(WIB)
    jd = _md_judul(judul)
    baris = ["---", f"judul: \"{jd.replace(chr(34), chr(39))}\"", "dibuat_dengan: MCI Cakra", f"diekspor: {waktu.strftime('%Y-%m-%d %H:%M')} WIB", "---", "",
             f"# {jd}", ""]
    semua, urut, n = {}, [], 0
    for m in (pesan if isinstance(pesan, list) else []):
        if not isinstance(m, dict):
            continue
        teks = str(m.get("text") or "").strip()
        if not teks:
            continue
        if m.get("role") == "user":
            n += 1
            baris += [f"## Pertanyaan {n}", "", teks, ""]
            continue
        if m.get("galat"):
            continue
        baris += [f"### Jawaban{(' ' + str(n)) if n else ''}", "", teks, ""]
        sb = _sumber_bersih(m.get("sumber"))
        if sb:
            baris += [f"#### Sumber jawaban{(' ' + str(n)) if n else ''}", ""]
            for i, s in enumerate(sb, 1):
                baris.append(f"{i}. {_md_tautan(s)}")
                kunci = s["url"] or s["judul"]
                if kunci not in semua:
                    semua[kunci] = s
                    urut.append(kunci)
            baris.append("")
    if urut:
        baris += ["## Semua sumber", ""] + [f"- {_md_tautan(semua[k])}" for k in urut] + [""]
    baris += ["---", "", "_Diekspor dari MCI Cakra. Periksa ulang angka dan kutipan penting di sumber aslinya._", ""]
    return "\n".join(baris)
