"""Aturan catur lengkap tanpa pustaka luar (dipakai Adu Catur MCI, 6 Des 2026).

Posisi disimpan sebagai 64 kotak: indeks = baris * 8 + kolom, baris 0 = baris 1 (sisi putih), kolom 0 = a.
Bidak putih huruf besar (PNBRQK), bidak hitam huruf kecil, kotak kosong '.'.
Langkah ditulis UCI (e2e4, e7e8q) dan diterjemahkan ke SAN (e4, Nf3, O-O, exd8=Q+) untuk tampilan.
"""
import random
import re

KOLOM = "abcdefgh"
AWAL = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
_KUDA = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)]
_RAJA = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
_LURUS = [(1, 0), (-1, 0), (0, 1), (0, -1)]
_SERONG = [(1, 1), (1, -1), (-1, 1), (-1, -1)]


def nama_kotak(i):
    return KOLOM[i % 8] + str(i // 8 + 1)


def kotak(nama):
    return (int(nama[1]) - 1) * 8 + KOLOM.index(nama[0])


def _putih(p):
    return p.isupper()


class Posisi:
    __slots__ = ("papan", "giliran", "rokade", "ep", "setengah", "penuh")

    def __init__(self, fen=AWAL):
        bagian = fen.split()
        if len(bagian) < 4:
            raise ValueError("FEN tidak lengkap")
        baris = bagian[0].split("/")
        if len(baris) != 8:
            raise ValueError("FEN harus 8 baris")
        self.papan = ["."] * 64
        for r, isi in enumerate(baris):
            k = 0
            for ch in isi:
                if ch.isdigit():
                    k += int(ch)
                elif ch in "pnbrqkPNBRQK":
                    if k > 7:
                        raise ValueError("FEN baris terlalu panjang")
                    self.papan[(7 - r) * 8 + k] = ch
                    k += 1
                else:
                    raise ValueError("Huruf FEN tidak dikenal")
            if k != 8:
                raise ValueError("FEN baris tidak 8 kotak")
        if self.papan.count("K") != 1 or self.papan.count("k") != 1:
            raise ValueError("Harus ada tepat satu raja tiap warna")
        self.giliran = "w" if bagian[1] == "w" else "b"
        self.rokade = "".join(c for c in bagian[2] if c in "KQkq")
        self.ep = None if bagian[3] == "-" else kotak(bagian[3])
        self.setengah = int(bagian[4]) if len(bagian) > 4 and bagian[4].isdigit() else 0
        self.penuh = int(bagian[5]) if len(bagian) > 5 and bagian[5].isdigit() else 1

    def salin(self):
        p = Posisi.__new__(Posisi)
        p.papan = self.papan[:]
        p.giliran, p.rokade, p.ep, p.setengah, p.penuh = self.giliran, self.rokade, self.ep, self.setengah, self.penuh
        return p

    def fen(self):
        baris = []
        for r in range(7, -1, -1):
            s, kosong = "", 0
            for k in range(8):
                ch = self.papan[r * 8 + k]
                if ch == ".":
                    kosong += 1
                else:
                    if kosong:
                        s += str(kosong)
                        kosong = 0
                    s += ch
            baris.append(s + (str(kosong) if kosong else ""))
        return f"{'/'.join(baris)} {self.giliran} {self.rokade or '-'} {nama_kotak(self.ep) if self.ep is not None else '-'} {self.setengah} {self.penuh}"

    def kunci_ulang(self):
        """Kunci untuk aturan pengulangan tiga kali (posisi + giliran + hak rokade + en passant)."""
        return " ".join(self.fen().split()[:4])

    # ---------- serangan ----------
    def diserang(self, i, oleh_putih):
        r, k = divmod(i, 8)
        pion = "P" if oleh_putih else "p"
        arah = -1 if oleh_putih else 1   # pion putih menyerang dari baris di bawahnya
        for dk in (-1, 1):
            rr, kk = r + arah, k + dk
            if 0 <= rr < 8 and 0 <= kk < 8 and self.papan[rr * 8 + kk] == pion:
                return True
        kuda, raja = ("N", "K") if oleh_putih else ("n", "k")
        for dk, dr in _KUDA:
            rr, kk = r + dr, k + dk
            if 0 <= rr < 8 and 0 <= kk < 8 and self.papan[rr * 8 + kk] == kuda:
                return True
        for dk, dr in _RAJA:
            rr, kk = r + dr, k + dk
            if 0 <= rr < 8 and 0 <= kk < 8 and self.papan[rr * 8 + kk] == raja:
                return True
        for arahs, bidak in ((_LURUS, "RQ"), (_SERONG, "BQ")):
            cari = bidak if oleh_putih else bidak.lower()
            for dk, dr in arahs:
                rr, kk = r + dr, k + dk
                while 0 <= rr < 8 and 0 <= kk < 8:
                    ch = self.papan[rr * 8 + kk]
                    if ch != ".":
                        if ch in cari:
                            return True
                        break
                    rr += dr
                    kk += dk
        return False

    def skak(self):
        raja = self.papan.index("K" if self.giliran == "w" else "k")
        return self.diserang(raja, self.giliran == "b")

    # ---------- langkah ----------
    def _semu(self):
        """Langkah tanpa memeriksa raja sendiri tetap aman: (dari, ke, promosi)."""
        putih = self.giliran == "w"
        out = []
        for i, ch in enumerate(self.papan):
            if ch == "." or _putih(ch) != putih:
                continue
            r, k = divmod(i, 8)
            t = ch.upper()
            if t == "P":
                maju = 1 if putih else -1
                akhir = 7 if putih else 0
                awal = 1 if putih else 6
                rr = r + maju
                if 0 <= rr < 8 and self.papan[rr * 8 + k] == ".":
                    self._pion(out, i, rr * 8 + k, rr == akhir)
                    if r == awal and self.papan[(r + 2 * maju) * 8 + k] == ".":
                        out.append((i, (r + 2 * maju) * 8 + k, ""))
                for dk in (-1, 1):
                    kk = k + dk
                    if 0 <= rr < 8 and 0 <= kk < 8:
                        j = rr * 8 + kk
                        sasaran = self.papan[j]
                        if (sasaran != "." and _putih(sasaran) != putih) or j == self.ep:
                            self._pion(out, i, j, rr == akhir)
            elif t in "NK":
                for dk, dr in (_KUDA if t == "N" else _RAJA):
                    rr, kk = r + dr, k + dk
                    if 0 <= rr < 8 and 0 <= kk < 8:
                        j = rr * 8 + kk
                        if self.papan[j] == "." or _putih(self.papan[j]) != putih:
                            out.append((i, j, ""))
                if t == "K":
                    self._rokade(out, putih)
            else:
                arahs = _LURUS if t == "R" else _SERONG if t == "B" else _LURUS + _SERONG
                for dk, dr in arahs:
                    rr, kk = r + dr, k + dk
                    while 0 <= rr < 8 and 0 <= kk < 8:
                        j = rr * 8 + kk
                        if self.papan[j] == ".":
                            out.append((i, j, ""))
                        else:
                            if _putih(self.papan[j]) != putih:
                                out.append((i, j, ""))
                            break
                        rr += dr
                        kk += dk
        return out

    @staticmethod
    def _pion(out, i, j, promosi):
        if promosi:
            out.extend((i, j, p) for p in "qrbn")
        else:
            out.append((i, j, ""))

    def _rokade(self, out, putih):
        dasar = 0 if putih else 56
        raja, benteng = ("K", "R") if putih else ("k", "r")
        if self.papan[dasar + 4] != raja or self.diserang(dasar + 4, not putih):
            return
        if (("K" if putih else "k") in self.rokade and self.papan[dasar + 7] == benteng
                and self.papan[dasar + 5] == "." and self.papan[dasar + 6] == "."
                and not self.diserang(dasar + 5, not putih) and not self.diserang(dasar + 6, not putih)):
            out.append((dasar + 4, dasar + 6, ""))
        if (("Q" if putih else "q") in self.rokade and self.papan[dasar] == benteng
                and self.papan[dasar + 1] == "." and self.papan[dasar + 2] == "." and self.papan[dasar + 3] == "."
                and not self.diserang(dasar + 3, not putih) and not self.diserang(dasar + 2, not putih)):
            out.append((dasar + 4, dasar + 2, ""))

    def jalankan(self, lk):
        """Posisi baru setelah langkah (dari, ke, promosi). Tidak memeriksa sah atau tidak."""
        a, b, promo = lk
        p = self.salin()
        ch = p.papan[a]
        putih = _putih(ch)
        makan = p.papan[b] != "."
        if ch.upper() == "P" and b == self.ep and not makan:   # en passant: pion lawan di belakang kotak tujuan
            p.papan[b + (-8 if putih else 8)] = "."
            makan = True
        p.papan[b] = (promo.upper() if putih else promo) if promo else ch
        p.papan[a] = "."
        if ch.upper() == "K" and abs(b - a) == 2:   # rokade: pindahkan benteng
            if b > a:
                p.papan[a + 1], p.papan[a + 3] = p.papan[a + 3], "."
            else:
                p.papan[a - 1], p.papan[a - 4] = p.papan[a - 4], "."
        hak = p.rokade
        if ch == "K":
            hak = hak.replace("K", "").replace("Q", "")
        if ch == "k":
            hak = hak.replace("k", "").replace("q", "")
        for sudut, h in ((7, "K"), (0, "Q"), (63, "k"), (56, "q")):
            if a == sudut or b == sudut:
                hak = hak.replace(h, "")
        p.rokade = hak
        p.ep = (a + b) // 2 if ch.upper() == "P" and abs(b - a) == 16 else None
        p.setengah = 0 if (ch.upper() == "P" or makan) else p.setengah + 1
        if not putih:
            p.penuh += 1
        p.giliran = "b" if putih else "w"
        return p

    def sah(self):
        out = []
        for lk in self._semu():
            q = self.jalankan(lk)
            raja = q.papan.index("K" if self.giliran == "w" else "k")
            if not q.diserang(raja, self.giliran == "b"):
                out.append(lk)
        return out

    # ---------- tulisan langkah ----------
    @staticmethod
    def uci(lk):
        return nama_kotak(lk[0]) + nama_kotak(lk[1]) + lk[2]

    def san(self, lk, semua=None):
        a, b, promo = lk
        ch = self.papan[a]
        t = ch.upper()
        if t == "K" and abs(b - a) == 2:
            s = "O-O" if b > a else "O-O-O"
        else:
            makan = self.papan[b] != "." or (t == "P" and b == self.ep)
            if t == "P":
                s = (KOLOM[a % 8] + "x" if makan else "") + nama_kotak(b) + ("=" + promo.upper() if promo else "")
            else:
                semua = semua if semua is not None else self.sah()
                kembar = [x for x in semua if x[1] == b and x[0] != a and self.papan[x[0]] == ch]
                beda = ""
                if kembar:
                    if all(x[0] % 8 != a % 8 for x in kembar):
                        beda = KOLOM[a % 8]
                    elif all(x[0] // 8 != a // 8 for x in kembar):
                        beda = str(a // 8 + 1)
                    else:
                        beda = nama_kotak(a)
                s = t + beda + ("x" if makan else "") + nama_kotak(b)
        q = self.jalankan(lk)
        if q.skak():
            s += "#" if not q.sah() else "+"
        return s

    def material_kurang(self):
        """Tidak ada yang bisa memaksa skakmat: raja lawan raja, raja+gajah/kuda lawan raja, atau gajah sewarna kotak."""
        sisa = [(i, ch) for i, ch in enumerate(self.papan) if ch not in ".Kk"]
        if not sisa:
            return True
        if len(sisa) == 1 and sisa[0][1].upper() in "BN":
            return True
        if all(ch.upper() == "B" for _, ch in sisa):
            warna = {(i // 8 + i % 8) % 2 for i, _ in sisa}
            return len(warna) == 1
        return False


def papan_teks(pos):
    """Gambar papan sederhana untuk prompt AI (baris 8 di atas)."""
    baris = []
    for r in range(7, -1, -1):
        baris.append(f"{r + 1} " + " ".join(pos.papan[r * 8 + k] for k in range(8)))
    baris.append("  a b c d e f g h")
    return "\n".join(baris)


_RE_UCI = re.compile(r"\b([a-h][1-8][a-h][1-8][qrbn]?)\b", re.I)


def baca_langkah(teks, pos, semua=None):
    """Cari langkah sah di jawaban AI: UCI dulu (e2e4), lalu SAN (Nf3, O-O). None kalau tidak ketemu."""
    semua = semua if semua is not None else pos.sah()
    uci = {Posisi.uci(x): x for x in semua}
    t = str(teks or "")
    for m in _RE_UCI.finditer(t):
        u = m.group(1).lower()
        if u in uci:
            return uci[u]
        if len(u) == 4 and u + "q" in uci:   # promosi tanpa huruf: anggap ratu
            return uci[u + "q"]
    san = {}
    for x in semua:
        s = pos.san(x, semua).rstrip("+#")
        san[s] = x
        san[s.replace("=", "")] = x
    for tok in re.findall(r"[O0]-[O0](?:-[O0])?|[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=?[QRBN])?", t):
        tok = tok.replace("0", "O")
        if tok in san:
            return san[tok]
    return None


class Partai:
    """Satu partai: menyimpan riwayat dan menentukan hasil akhir."""

    def __init__(self, fen=AWAL, batas_langkah=160):
        self.pos = Posisi(fen)
        self.batas = batas_langkah
        self.ulang = {self.pos.kunci_ulang(): 1}
        self.langkah = []   # [{"uci","san","fen"}]

    def main(self, lk):
        semua = self.pos.sah()
        if lk not in semua:
            raise ValueError("Langkah tidak sah")
        san = self.pos.san(lk, semua)
        self.pos = self.pos.jalankan(lk)
        k = self.pos.kunci_ulang()
        self.ulang[k] = self.ulang.get(k, 0) + 1
        self.langkah.append({"uci": Posisi.uci(lk), "san": san, "fen": self.pos.fen()})
        return san

    def hasil(self):
        """(hasil, alasan) atau (None, None) kalau partai masih berjalan."""
        semua = self.pos.sah()
        if not semua:
            if self.pos.skak():
                return ("0-1" if self.pos.giliran == "w" else "1-0"), "skakmat"
            return "1/2-1/2", "pat (tidak ada langkah sah)"
        if self.pos.material_kurang():
            return "1/2-1/2", "bidak tidak cukup untuk skakmat"
        if self.pos.setengah >= 100:
            return "1/2-1/2", "aturan 50 langkah"
        if max(self.ulang.values()) >= 3:
            return "1/2-1/2", "posisi berulang tiga kali"
        if len(self.langkah) >= self.batas:
            return "1/2-1/2", f"batas {self.batas // 2} langkah tercapai"
        return None, None


def acak(pos):
    return random.choice(pos.sah())


def perft(pos, d):
    if d == 0:
        return 1
    return sum(perft(pos.jalankan(x), d - 1) for x in pos.sah())
