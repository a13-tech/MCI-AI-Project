"""Kartu Apex (21 Des 2026): logika murni tanpa Flask/DB supaya bisa dites sendiri.

Anggota menulis kartu tanya-jawab dengan kata-kata sendiri untuk melatih model "1.0 Apex".
CEO memeriksa, menyetujui atau menolak, lalu mengekspor kartu yang disetujui jadi CSV.
Penanda otomatis (flag) dan persentase tempel HANYA petunjuk untuk pemeriksa, bukan bukti.
"""
import csv
import io
import re
import unicodedata
from datetime import datetime

import pytz

WIB = pytz.timezone("Asia/Jakarta")   # server Render memakai UTC; batas waktu selalu dihitung di zona WIB


def lokal(d):
    """Tempelkan zona WIB ke datetime tanpa zona (pytz wajib lewat localize; tzinfo= langsung memberi offset LMT yang salah)."""
    return WIB.localize(d) if hasattr(WIB, "localize") else d.replace(tzinfo=WIB)


KATEGORI = {
    "coding": "Coding",
    "elektronika": "Elektronika",
    "skematik": "Skematik",
    "model_3d": "Model 3D",
    "panduan_rakit": "Panduan rakit",
    "steam": "STEAM",
    "umum": "Umum",
}
STATUS = ("baru", "disetujui", "ditolak")

TARGET = 10            # kartu disetujui yang dituju tiap anggota
MAKS_KARTU = 30        # kartu tersimpan per penulis (semua status, termasuk ditolak; yang dihapus sendiri tidak dihitung)
AMBANG_SP_BAWAAN = 3   # kartu ditolak karena disalin / asal-asalan sebelum masuk daftar bantu "kandidat SP 2"
P_MIN, P_MAKS = 10, 500
J_MIN, J_MAKS = 40, 3000
PIKIRAN_MAKS = 1000
ALASAN_MAKS = 300

BATAS_BAWAAN = lokal(datetime(2026, 12, 23, 23, 59, 59))   # Rabu 23 Des 2026 pukul 23.59 WIB

ALASAN_CEPAT = ["disalin dari AI/web", "asal-asalan", "dobel", "data pribadi", "jawaban salah"]
ALASAN_SP = ("disalin", "asal-asalan")   # alasan tolak yang dihitung untuk daftar bantu kandidat SP 2

ATURAN = [
    "Tulis pakai kata-kata sendiri.",
    "Dilarang copy-paste dari AI apa pun.",
    "Dilarang salin mentah dari Google, buku, atau web.",
    "Jawaban harus benar. Nggak yakin? Jangan ditulis.",
    "Dilarang data pribadi: nama lengkap orang, nomor HP, alamat, password.",
    "Dilarang asal-asalan (\"asdf\", \"tes\", ngawur, dobel).",
]
SANKSI = ("Yang ketahuan asal-asalan atau curang langsung SP 2. Salah karena belum tahu itu wajar. "
          "Yang bertanya tidak dihukum.")

# ---------- waktu ----------


def sekarang():
    return datetime.now(WIB)


def baca_batas(teks):
    """ISO 8601 -> datetime WIB. Tanpa zona dianggap WIB. Kosong/rusak -> batas bawaan."""
    if not teks:
        return BATAS_BAWAAN
    try:
        d = datetime.fromisoformat(str(teks).strip())
    except ValueError:
        return BATAS_BAWAAN
    return lokal(d) if d.tzinfo is None else d.astimezone(WIB)


def buka(batas, kini=None):
    kini = kini or sekarang()
    return kini <= batas


def sisa_detik(batas, kini=None):
    kini = kini or sekarang()
    return max(0, int((batas - kini).total_seconds()))


# ---------- teks ----------


def normal(s):
    """Normalisasi untuk cek dobel: huruf kecil, tanpa aksen/tanda baca, spasi tunggal."""
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", " ", s.lower())
    return " ".join(s.split())


def bersih(s, maks):
    """Rapikan input: buang karakter kontrol (kecuali baris baru & tab), samakan baris baru, potong spasi pinggir."""
    s = str(s or "").replace("\r\n", "\n").replace("\r", "\n")
    s = "".join(ch for ch in s if ch in "\n\t" or unicodedata.category(ch)[0] != "C")
    return s.strip()[: maks + 1]   # +1 supaya teks kepanjangan tetap ketahuan oleh validasi


def angka(v, lo, hi):
    try:
        x = int(round(float(v)))
    except (TypeError, ValueError):
        return lo
    return max(lo, min(hi, x))


# ---------- validasi (server; jangan percaya klien) ----------


def validasi(d):
    """d = json dari klien. Hasil: (data_bersih, None) atau (None, pesan_galat)."""
    if not isinstance(d, dict):
        return None, "Data kartu tidak terbaca."
    kat = str(d.get("kategori") or "").strip()
    if kat not in KATEGORI:
        return None, "Kategori tidak valid. Pilih salah satu: " + ", ".join(KATEGORI.values()) + "."
    p = bersih(d.get("pertanyaan"), P_MAKS)
    j = bersih(d.get("jawaban"), J_MAKS)
    if len(p) < P_MIN:
        return None, f"Pertanyaan terlalu pendek: {len(p)} karakter, minimal {P_MIN}."
    if len(p) > P_MAKS:
        return None, f"Pertanyaan terlalu panjang: maksimal {P_MAKS} karakter."
    if len(j) < J_MIN:
        return None, f"Jawaban terlalu pendek: {len(j)} karakter, minimal {J_MIN}."
    if len(j) > J_MAKS:
        return None, f"Jawaban terlalu panjang: maksimal {J_MAKS} karakter."
    return {"kategori": kat, "pertanyaan": p, "jawaban": j,
            "ditempel_persen": angka(d.get("ditempel_persen"), 0, 100),
            "detik_menulis": angka(d.get("detik_menulis"), 0, 86400)}, None


# ---------- penanda otomatis (petunjuk, bukan bukti) ----------

_HP = re.compile(r"(?<!\d)(?:\+?62|0)[\s.-]?8\d{1,3}(?:[\s.-]?\d){6,10}(?!\d)")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_URL = re.compile(r"(?:https?://|www\.)\S+|\b[\w-]+\.(?:com|id|net|org|io|co|ly|me|app|dev|xyz|info)(?:/\S*)?\b", re.I)
_SAMPAH_KERAS = re.compile(r"asdf|qwer|zxcv|hjkl|jkl;|lorem ipsum|sdfg|dfgh", re.I)   # pola ketik asal
_SAMPAH_KATA = {"tes", "test", "testing", "coba", "cobacoba", "aaa", "aaaa", "abc", "abcd", "xxx", "zzz", "dummy", "blabla", "bla", "wkwk", "wkwkwk", "hehe", "haha"}
_ULANG = re.compile(r"(.)\1{5,}")   # satu karakter berulang 6x atau lebih: "aaaaaa", "!!!!!!"


def _asal(teks):
    t = teks.strip()
    if not t:
        return True
    if _SAMPAH_KERAS.search(t) or _ULANG.search(t):
        return True
    if len(t) >= 25 and " " not in t:   # teks panjang tanpa spasi sama sekali
        return True
    if any(len(w) > 40 and not _URL.fullmatch(w) for w in t.split()):   # "kata" super panjang = ketikan asal
        return True
    kata = normal(t).split()
    if kata and sum(w in _SAMPAH_KATA for w in kata) / len(kata) >= 0.5:   # setengah isinya kata sampah
        return True
    huruf = [c for c in t.lower() if c.isalpha()]
    if len(huruf) >= 30 and len(set(huruf)) < 6:   # variasi huruf terlalu sedikit
        return True
    return False


def flag_otomatis(pertanyaan, jawaban, norm_lain):
    """norm_lain = set pertanyaan (sudah dinormalisasi) milik kartu lain yang belum ditolak, dari penulis mana pun."""
    f = []
    if normal(pertanyaan) in norm_lain:
        f.append("dobel")
    if len(pertanyaan) < 20 or len(jawaban) < 80 or len(normal(jawaban).split()) < 10:
        f.append("pendek")
    if _asal(pertanyaan) or _asal(jawaban):
        f.append("asal")
    gabung = pertanyaan + "\n" + jawaban
    if _HP.search(gabung) or _EMAIL.search(gabung) or _URL.search(gabung):
        f.append("data_pribadi")
    return ",".join(f)


# ---------- rekap & ekspor ----------


def alasan_sp(alasan):
    a = str(alasan or "").lower()
    return any(k in a for k in ALASAN_SP)


def rekap(kartu, nama_of, dikecualikan, ambang):
    """kartu = list dict (penulis_id, status, alasan_tolak). Hasil: (baris rekap, kandidat SP 2).
    Kandidat SP 2 hanya DAFTAR BANTU untuk CEO. Tidak ada notifikasi atau sanksi otomatis dari sini."""
    r = {}
    for k in kartu:
        e = r.setdefault(k["penulis_id"], {"penulis_id": k["penulis_id"], "nama": nama_of(k["penulis_id"]),
                                           "baru": 0, "disetujui": 0, "ditolak": 0, "ditolak_curang": 0})
        e[k["status"]] = e.get(k["status"], 0) + 1
        if k["status"] == "ditolak" and alasan_sp(k.get("alasan_tolak")):
            e["ditolak_curang"] += 1
    baris = sorted(r.values(), key=lambda e: e["nama"].lower())
    for e in baris:
        e["sisa"] = max(0, TARGET - e["disetujui"])
        e["total"] = e["baru"] + e["disetujui"] + e["ditolak"]
    kandidat = [e for e in baris if e["penulis_id"] not in dikecualikan and e["ditolak_curang"] >= ambang]
    return baris, kandidat


KOLOM_CSV = ["kategori", "pertanyaan", "pikiran_singkat", "jawaban", "penulis"]


def csv_bytes(baris):
    """baris = list dict berkolom KOLOM_CSV. UTF-8 dengan BOM; koma, kutip, dan baris baru di-quote dengan benar."""
    buf = io.StringIO(newline="")
    w = csv.writer(buf, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    w.writerow(KOLOM_CSV)
    for b in baris:
        w.writerow([str(b.get(k) or "") for k in KOLOM_CSV])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")
