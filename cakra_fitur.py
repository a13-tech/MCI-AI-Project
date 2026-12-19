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


# ---------- 10. SMART ROUTER (pilih mesin seri MCI otomatis, tanpa memanggil AI) ----------
# Urutan mesin dari yang terkuat. Router menilai kerumitan soal dengan aturan sederhana, lalu memilih mesin yang cukup kuat
# tanpa membuang daya mesin besar untuk soal ringan. Analogi: resepsionis rumah sakit yang mengarahkan pasien ke dokter umum
# atau spesialis dari keluhan yang ditulis, tanpa harus memeriksa sendiri.
ROUTER_TINGKAT = (   # (skor minimal, id mesin yang dituju, label kerumitan)
    (6.0, "zahravi", "rumit"),
    (3.5, "kairo", "sedang"),
    (1.5, "aether", "ringan"),
    (-99, "vortex", "sangat ringan"),
)
_RT_RUMIT = re.compile(r"\b(analisis|analisa|bandingkan|perbandingan|evaluasi|rancang|merancang|desain|hitung|menghitung|buktikan|turunan|integral|"
                       r"algoritma|debug|error|galat|kode|program|skema|skematik|rangkaian|arsitektur|strategi|riset|penelitian|jurnal|optimasi|"
                       r"mengapa|kenapa|bagaimana\s+cara|langkah[- ]langkah|kelebihan\s+dan\s+kekurangan|pro\s+dan\s+kontra)\b", re.I)
_RT_TEKNIS = re.compile(r"\b(esp32|esp8266|arduino|raspberry|mikrokontroler|sensor|mqtt|python|javascript|c\+\+|sql|api|pcb|mosfet|transistor|"
                        r"regulator|baterai|motor|servo|firmware|database|server)\b", re.I)
_RT_KINI = re.compile(r"\b(terbaru|hari\s+ini|minggu\s+ini|tahun\s+ini|20[2-3]\d|harga|berita|update|jadwal|skor)\b", re.I)
_RT_RINGAN = re.compile(r"^\s*(halo|hai|hi|hello|pagi|siang|sore|malam|terima\s*kasih|makasih|thanks|apa\s+itu|apa\s+arti|arti\s+kata|siapa|kapan|di\s*mana|sinonim|singkatan)\b", re.I)
_RT_KODE = re.compile(r"```|[{};]\s*$|\bdef \w+\(|\bvoid \w+\(|#include\s*<", re.M)


def router_nilai(pesan, lampiran=0, jenis="riset", mode="seimbang"):
    """Balik (skor, alasan-alasan). Skor makin tinggi = soal makin rumit."""
    t = str(pesan or "")
    skor, alasan = 2.0, []
    if lampiran:
        skor += 5
        alasan.append("membawa lampiran foto/PDF/data yang perlu dibaca teliti")
    if mode == "mendalam":
        skor += 4
        alasan.append("kamu memilih mode Mendalam")
    elif mode in ("kilat", "hemat"):
        skor -= 2
        alasan.append("kamu memilih jawaban kilat")
    if jenis == "suara":
        skor -= 2
        alasan.append("mode suara butuh jawaban cepat")
    elif jenis in ("kode", "rakit"):
        skor += 2
        alasan.append("gaya " + ("Kode" if jenis == "kode" else "Rakit") + " butuh jawaban teknis lengkap")
    elif jenis == "belajar":
        skor += 1
    n = len(t)
    if n > 800:
        skor += 3
        alasan.append("pertanyaannya panjang dan berlapis")
    elif n > 300:
        skor += 1.5
    elif n < 60:
        skor -= 1
    rumit = {m.group(0).lower() for m in _RT_RUMIT.finditer(t)}
    if rumit:
        skor += min(4, len(rumit))
        alasan.append("ada kata kunci soal berat (" + ", ".join(sorted(rumit)[:3]) + ")")
    if _RT_TEKNIS.search(t):
        skor += 1.5
        if not rumit:
            alasan.append("topiknya teknis")
    if _RT_KODE.search(t):
        skor += 2
        alasan.append("berisi potongan kode")
    if _RT_KINI.search(t):
        skor += 0.5
    if _RT_RINGAN.search(t) and n < 120 and not lampiran:
        skor -= 2
        alasan.append("pertanyaan singkat dan umum")
    return skor, alasan


def router_pilih(pesan, mesin, lampiran=0, jenis="riset", mode="seimbang"):
    """mesin: [(id, nama, siap)] dari yang terkuat. Balik {"mesin","nama","alasan","tingkat","skor"} atau None kalau tidak ada yang siap."""
    siap = {a: (nm, ok) for a, nm, ok in mesin}
    urut = [a for a, _, _ in mesin]
    skor, alasan = router_nilai(pesan, lampiran, jenis, mode)
    tujuan, tingkat = next((a, lb) for batas, a, lb in ROUTER_TINGKAT if skor >= batas)
    if tujuan not in siap:
        tujuan = urut[0] if urut else tujuan
    pilih, catatan = None, ""
    if siap.get(tujuan, ("", False))[1]:
        pilih = tujuan
    else:   # mesin tujuan tidak siap: utamakan yang lebih kuat, baru yang lebih ringan
        i = urut.index(tujuan) if tujuan in urut else 0
        for a in list(reversed(urut[:i])) + urut[i + 1:]:
            if siap[a][1]:
                pilih = a
                catatan = f" {siap[tujuan][0] if tujuan in siap else 'Mesin pilihan'} sedang tidak siap, jadi dialihkan."
                break
    if not pilih:
        return None
    nama = siap[pilih][0]
    inti = {"rumit": "Soal ini tergolong rumit", "sedang": "Soal ini tingkat sedang", "ringan": "Soal ini cukup ringan",
            "sangat ringan": "Soal ini singkat dan sederhana"}[tingkat]
    kalimat = f"{inti}" + (f": {'; '.join(alasan[:2])}" if alasan else "") + f". Dijawab {nama}." + catatan
    return {"mesin": pilih, "nama": nama, "alasan": kalimat, "tingkat": tingkat, "skor": round(skor, 1)}
