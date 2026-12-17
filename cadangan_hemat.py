"""Cadangan hemat: membuat mesin AI cadangan (Groq, Mistral, Cloudflare, Ollama di MCI Node, slot SPARE/Router)
tetap jalan saat Gemini kena batas kuota.

Masalah yang diperbaiki (log Render 14 Des 2026, 02:30 UTC):
  - Groq menolak (413): permintaan terlalu besar untuk batas token per menit paket gratis.
  - Cloudflare Workers AI menolak (413): masukan + keluaran melebihi jendela konteks model.
  - Mistral menolak (403): model tidak termasuk paket langganan.
  - Ollama di MCI Node menolak (500): folder model (~/.ollama/models) tidak bisa dibuka karena HDD tidak terpasang.

Analogi: tiap mesin cadangan itu seperti kendaraan dengan kapasitas bagasi berbeda. Dulu semua kendaraan diberi koper
yang sama besar (seluruh riwayat + isi link + berkas), jadi motor dan mobil kecil menolak. Sekarang koper dikemas ulang
sesuai bagasi tiap kendaraan: barang terpenting (instruksi inti + pertanyaan terakhir) masuk dulu, sisanya menyusul
kalau masih muat.

Modul ini sengaja tidak mengimpor apa pun dari main.py, supaya bisa dites tanpa menyalakan server.
"""
import re

# ---------- 1. Profil batas tiap mesin ----------
# char  = batas total karakter (instruksi sistem + semua pesan) yang dikirim.
# keluar = batas token jawaban (max_tokens).
# Perkiraan kasar: 1 token kira-kira 3 karakter bahasa Indonesia (dibuat hati-hati, sedikit di bawah kenyataan).
PROFIL = {
    "groq": {"char": 15000, "keluar": 1500},        # gpt-oss-120b paket gratis: sekitar 8.000 token per menit (masuk + keluar)
    "cloudflare": {"char": 48000, "keluar": 2000},  # llama-3.3-70b-fp8-fast: jendela konteks sekitar 24.000 token
    "mistral": {"char": 60000, "keluar": 3000},     # model Mistral kecil: jendela konteks 32.000 token atau lebih
    "ollama": {"char": 8000, "keluar": 1000},       # model 3B-4B di MacBook 8 GB: konteks bawaan Ollama kecil
    "lain": {"char": 24000, "keluar": 2000},        # SPARE / Router yang tidak dikenali
}

# Potongan riwayat lama: tiap pesan lama paling panjang segini, supaya ruang dipakai untuk lebih banyak giliran obrolan.
RIWAYAT_PER_PESAN = 1500
SAMBUNG = "\n\n[... sebagian teks dipotong supaya muat di mesin cadangan ...]\n\n"


def profil_mesin(k, penyedia=""):
    """Pilih profil dari kunci mesin (groq, mistral, cloudflare, node_2, spare_1, rt_...) dan nama penyedianya."""
    k, p = str(k or "").lower(), str(penyedia or "").lower()
    if k == "node" or k.startswith("node_") or "ollama" in p:
        return dict(PROFIL["ollama"])
    if k.startswith("groq") or "groq" in p:
        return dict(PROFIL["groq"])
    if k.startswith("mistral") or "mistral" in p:
        return dict(PROFIL["mistral"])
    if k.startswith("cloudflare") or "cloudflare" in p:
        return dict(PROFIL["cloudflare"])
    return dict(PROFIL["lain"])


# ---------- 2. Mengemas ulang prompt ----------
def potong_tengah(teks, n):
    """Pendekkan teks jadi paling panjang n karakter dengan membuang bagian tengah.
    Awal dan akhir disimpan, karena pertanyaan pengguna biasanya di akhir dan konteks utama di awal."""
    teks = str(teks or "")
    if n <= 0:
        return ""
    if len(teks) <= n:
        return teks
    if n <= len(SAMBUNG) + 20:
        return teks[-n:]
    sisa = n - len(SAMBUNG)
    kepala = int(sisa * 0.4)
    ekor = sisa - kepala
    return teks[:kepala] + SAMBUNG + teks[-ekor:]


def perkecil(sistem, pesan, batas):
    """Kemas instruksi sistem + daftar pesan [{"role","content"}] supaya totalnya <= batas karakter.
    Urutan prioritas: (1) instruksi sistem, paling banyak sepertiga ruang; (2) pesan terakhir pengguna;
    (3) riwayat lama dari yang terbaru, tiap pesan dipotong RIWAYAT_PER_PESAN karakter. Balik (sistem_baru, pesan_baru).
    Catatan: instruksi sistem dapat sepertiga ruang, atau sampai 60% kalau pertanyaan terakhir pendek."""
    batas = max(2000, int(batas))
    pesan = [dict(role=str(m.get("role") or "user"), content=str(m.get("content") or "")) for m in (pesan or []) if isinstance(m, dict)]
    terakhir = pesan[-1] if pesan else {"content": ""}
    # Instruksi sistem dapat sepertiga ruang; kalau pertanyaan terakhir pendek, boleh sampai 60% ruang.
    jatah_sis = max(1500, batas // 3, min(int(batas * 0.6), batas - len(terakhir["content"]) - 1000))
    jatah_sis = min(jatah_sis, batas - 1000)   # selalu sisakan paling sedikit 1.000 karakter untuk pertanyaan
    sis = potong_tengah(sistem, jatah_sis)
    if not pesan:
        return sis, []
    ruang_akhir = max(1000, batas - len(sis) - 500)   # sisakan sedikit ruang untuk riwayat
    akhir = {"role": terakhir["role"], "content": potong_tengah(terakhir["content"], ruang_akhir)}
    total = len(sis) + len(akhir["content"])
    lama = []
    for m in reversed(pesan[:-1]):
        isi = potong_tengah(m["content"], RIWAYAT_PER_PESAN)
        if not isi.strip():
            continue
        if total + len(isi) > batas:
            break
        lama.append({"role": m["role"], "content": isi})
        total += len(isi)
    lama.reverse()
    while lama and lama[0]["role"] == "assistant":   # sebagian penyedia minta pesan pertama dari pengguna
        lama.pop(0)
    return sis, lama + [akhir]


def ukuran(sistem, pesan):
    """Jumlah karakter yang akan dikirim (untuk log dan tes)."""
    return len(str(sistem or "")) + sum(len(str(m.get("content") or "")) for m in (pesan or []))


# ---------- 3. Membaca jenis kegagalan ----------
_TANDA_BESAR = ("413", "too large", "request too large", "context length", "context_length", "maximum context",
                "estimated number of input", "reduce the length", "prompt is too long", "too many tokens")
_TANDA_TIER = ("subscription tier", "not available in your", "tier_")
_TANDA_FOLDER_OLLAMA = ("ensure path elements are traversable", ".ollama/models")
_TANDA_MODEL_HILANG = ("not found", "pull model", "no such model")
_TANDA_PENUH = ("429", "rate limit", "rate_limit", "quota", "503", "overloaded", "resource_exhausted", "unavailable")


def jenis_galat(e):
    """Kelompokkan pesan galat jadi satu kata:
    besar = permintaan terlalu besar (kecilkan lalu coba lagi), tier = model tidak ada di paket (coba model lain),
    folder_ollama = folder model Ollama di MacBook rusak/HDD tidak terpasang, model_hilang = model belum di-pull,
    penuh = kena batas kuota/sibuk (istirahatkan), lain = selain itu."""
    t = str(e or "").lower()
    if any(x in t for x in _TANDA_BESAR):
        return "besar"
    if any(x in t for x in _TANDA_TIER) and "403" in t:
        return "tier"
    if any(x in t for x in _TANDA_FOLDER_OLLAMA):
        return "folder_ollama"
    if "model" in t and any(x in t for x in _TANDA_MODEL_HILANG):
        return "model_hilang"
    if any(x in t for x in _TANDA_PENUH):
        return "penuh"
    return "lain"


# Lama istirahat (detik) setelah gagal, per jenis. Tier & folder Ollama tidak akan sembuh sendiri dalam 30 detik.
ISTIRAHAT = {"penuh": 120, "tier": 3600, "folder_ollama": 600, "model_hilang": 600, "besar": 30, "lain": 30}

PESAN_FOLDER_OLLAMA = ("Folder model Ollama di MacBook tidak bisa dibuka. Biasanya HDD tempat model (lihat node/PANDUAN.md Tahap 5) "
                       "belum tercolok atau namanya berubah, jadi jalan pintas ~/.ollama/models putus. Colok HDD, lalu cek dengan: "
                       "ls -la ~/.ollama/models")


def is_node(k):
    return k == "node" or str(k).startswith("node_")


def node_dipakai(nilai_env):
    """Ollama MCI Node (model di HDD MacBook) ikut antrean cadangan hanya kalau CADANGAN_NODE dinyalakan.
    Sejak 17 Des 2026 Alvaro: semua AI di HDD MacBook offline dan tidak dipakai untuk waktu lama, jadi bawaannya mati."""
    return str(nilai_env or "").strip().lower() in ("1", "ya", "nyala", "on", "true", "aktif")


def saring_node(urut, pakai_node):
    """Buang mesin Ollama MCI Node dari antrean kalau tidak dipakai, supaya Cakra tidak menunggu mesin yang mati."""
    return list(urut) if pakai_node else [k for k in urut if not is_node(k)]


# ---------- 4. Antrean cadangan ----------
def jalan_antrean(urut, panggil, sistem, pesan, maks=4000, profil=None, model_lain=None, ganti_model=None,
                  saat_gagal=None, saat_berhasil=None):
    """Coba mesin satu per satu sesuai `urut`. Balik (teks, kunci_mesin).

    panggil(k, sistem, pesan, maks) -> teks jawaban (boleh melempar galat).
    profil(k) -> {"char", "keluar"}; bawaan profil_mesin(k).
    model_lain(k) -> daftar model pengganti kalau paket menolak model sekarang (Mistral).
    ganti_model(k, model) -> pasang model pengganti (di memori).
    saat_gagal(k, e, jenis) dan saat_berhasil(k) -> dipakai main.py untuk statistik, istirahat, dan log.

    Aturan per mesin:
      - Galat "besar": kecilkan setengah lalu coba sekali lagi (paling banyak 2 kali).
      - Galat "tier": coba model pengganti yang belum dicoba.
      - Galat Ollama selain "model belum di-pull": model Ollama lain di laptop yang sama dilewati (pasti gagal juga).
    """
    profil = profil or (lambda k: profil_mesin(k))
    last = None
    node_mati = False
    for k in urut:
        if node_mati and is_node(k):
            continue
        pr = profil(k)
        batas, keluar = int(pr["char"]), int(pr["keluar"])
        kecilkan = 0
        dicoba = set()
        while True:
            s2, p2 = perkecil(sistem, pesan, batas)
            try:
                out = panggil(k, s2, p2, max(256, min(int(maks), keluar)))
                if not str(out or "").strip():
                    raise RuntimeError("jawaban kosong")
            except Exception as e:
                jenis = jenis_galat(e)
                if jenis == "besar" and kecilkan < 2:
                    kecilkan += 1
                    batas = max(2000, batas // 2)
                    keluar = max(512, keluar // 2)
                    continue
                if jenis == "tier" and model_lain and ganti_model:
                    calon = [m for m in (model_lain(k) or []) if m and m not in dicoba]
                    if calon:
                        dicoba.add(calon[0])
                        ganti_model(k, calon[0])
                        continue
                last = e
                if saat_gagal:
                    saat_gagal(k, e, jenis)
                if is_node(k) and jenis != "model_hilang":
                    node_mati = True
                break
            if saat_berhasil:
                saat_berhasil(k)
            return out, k
    raise last or RuntimeError("Semua AI cadangan gagal")


def mistral_model_lain(sekarang, daftar_env=""):
    """Urutan model Mistral pengganti kalau paket menolak model sekarang. Bisa diatur lewat env MISTRAL_MODEL_LAIN (pisah koma)."""
    bawaan = "mistral-small-latest, ministral-8b-latest, open-mistral-nemo, ministral-3b-latest"
    L = [x.strip() for x in re.split(r"[,\n]", daftar_env or bawaan) if x.strip()]
    return [m for m in dict.fromkeys(L) if m != sekarang]
