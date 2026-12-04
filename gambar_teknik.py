"""Gambar Teknik MCI: baca model STL, hitung ukuran utama & hidrostatik, gambar tampak (SVG),
diagram satu garis dari daftar sambungan, dan lembar A3 berkop ISO 7200.

Murni Python (tanpa numpy) supaya jalan di server Render tanpa dependensi tambahan.
Satuan di dalam: mm (setelah dikali faktor skala). Massa: kg.
"""
import math
import re
import struct
from html import escape as _esc

MAKS_SEGITIGA = 400_000


# ---------------------------------------------------------------- STL
def baca_stl(data: bytes):
    """Kembalikan daftar segitiga [((x,y,z),(x,y,z),(x,y,z)), ...]. ValueError kalau bukan STL."""
    if len(data) < 84:
        raise ValueError("File STL terlalu kecil")
    n = struct.unpack_from("<I", data, 80)[0]
    if 84 + n * 50 == len(data) and n > 0:
        if n > MAKS_SEGITIGA:
            raise ValueError(f"Model terlalu detail ({n:,} segitiga, maksimal {MAKS_SEGITIGA:,}). Kurangi detailnya dulu.")
        tri = []
        for i in range(n):
            v = struct.unpack_from("<12f", data, 84 + i * 50)
            tri.append(((v[3], v[4], v[5]), (v[6], v[7], v[8]), (v[9], v[10], v[11])))
        return tri
    try:
        teks = data.decode("utf-8", "ignore")
    except Exception:
        raise ValueError("Format STL tidak dikenal")
    if "vertex" not in teks:
        raise ValueError("Format STL tidak dikenal (bukan STL biner maupun ASCII)")
    angka = re.findall(r"vertex\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)", teks)
    if len(angka) < 3:
        raise ValueError("STL tidak berisi segitiga")
    pts = [(float(a), float(b), float(c)) for a, b, c in angka]
    tri = [tuple(pts[i:i + 3]) for i in range(0, len(pts) - 2, 3)]
    if len(tri) > MAKS_SEGITIGA:
        raise ValueError(f"Model terlalu detail (maksimal {MAKS_SEGITIGA:,} segitiga)")
    return tri


def _sumbu(tri, naik="z", balik=False, faktor=1.0):
    """Ubah ke koordinat kapal: x = panjang (0 di buritan/AP), y = lebar (0 di garis tengah), z = tinggi (0 di garis dasar)."""
    idx = {"x": 0, "y": 1, "z": 2}
    iz = idx.get(naik, 2)
    lain = [i for i in range(3) if i != iz]
    mn = [min(min(v[i] for v in t) for t in tri) for i in range(3)]
    mx = [max(max(v[i] for v in t) for t in tri) for i in range(3)]
    ex = [mx[i] - mn[i] for i in range(3)]
    ix, iy = (lain[0], lain[1]) if ex[lain[0]] >= ex[lain[1]] else (lain[1], lain[0])
    cy = (mn[iy] + mx[iy]) / 2
    out = []
    for t in tri:
        q = []
        for v in t:
            x = (v[ix] - mn[ix]) * faktor
            if balik:
                x = ex[ix] * faktor - x
            q.append((x, (v[iy] - cy) * faktor, (v[iz] - mn[iz]) * faktor))
        out.append(tuple(q))
    return out, ex[ix] * faktor, ex[iy] * faktor, ex[iz] * faktor


# ---------------------------------------------------------------- hidrostatik
def _kolom(tri, L, B, nx=180, ny=60):
    """Tembak sinar tegak di grid (x,y): z terendah & tertinggi lambung di tiap kolom."""
    dx, dy = L / nx, B / ny
    lo = [[None] * ny for _ in range(nx)]
    hi = [[None] * ny for _ in range(nx)]
    y0 = -B / 2
    for (a, b, c) in tri:
        x1, x2 = min(a[0], b[0], c[0]), max(a[0], b[0], c[0])
        y1, y2 = min(a[1], b[1], c[1]), max(a[1], b[1], c[1])
        i1, i2 = max(0, int((x1) / dx - 0.5)), min(nx - 1, int((x2) / dx + 0.5))
        j1, j2 = max(0, int((y1 - y0) / dy - 0.5)), min(ny - 1, int((y2 - y0) / dy + 0.5))
        det = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(det) < 1e-12:
            continue   # segitiga tegak, tidak memotong sinar tegak
        for i in range(i1, i2 + 1):
            px = (i + 0.5) * dx
            for j in range(j1, j2 + 1):
                py = y0 + (j + 0.5) * dy
                l1 = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) / det
                l2 = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) / det
                l3 = 1 - l1 - l2
                if l1 < -1e-9 or l2 < -1e-9 or l3 < -1e-9:
                    continue
                z = l1 * a[2] + l2 * b[2] + l3 * c[2]
                if lo[i][j] is None or z < lo[i][j]:
                    lo[i][j] = z
                if hi[i][j] is None or z > hi[i][j]:
                    hi[i][j] = z
    _selubung(hi, lo)
    return lo, hi, dx, dy, y0


def _selubung(hi, lo):
    """Ruang terbuka di atas (palka tanpa tutup) tetap menolak air selama dikelilingi dinding:
    tinggi efektif tiap kolom = dinding terendah yang mengurungnya, dilihat melintang dan memanjang (seperti air hujan terperangkap)."""
    nx, ny = len(hi), len(hi[0])

    def sapu(get, n):
        pre, cur = [None] * n, None
        for k in range(n):
            v = get(k)
            if v is not None:
                cur = v if cur is None else max(cur, v)
            pre[k] = cur
        suf, cur = [None] * n, None
        for k in range(n - 1, -1, -1):
            v = get(k)
            if v is not None:
                cur = v if cur is None else max(cur, v)
            suf[k] = cur
        return [min(a, b) if a is not None and b is not None else None for a, b in zip(pre, suf)]

    ey = [sapu(lambda j, i=i: hi[i][j], ny) for i in range(nx)]
    ex = [sapu(lambda i, j=j: hi[i][j], nx) for j in range(ny)]
    for i in range(nx):
        for j in range(ny):
            if lo[i][j] is None:
                continue
            a, b = ey[i][j], ex[j][i]
            env = min(a, b) if a is not None and b is not None else hi[i][j]
            if env > hi[i][j]:
                hi[i][j] = env


def _hidro_satu(T, lo, hi, dx, dy, y0, rho):
    nx, ny = len(lo), len(lo[0])
    dA = dx * dy
    V = mx = mz = 0.0
    Aw = It = 0.0
    xs, ys = [], []
    for i in range(nx):
        x = (i + 0.5) * dx
        for j in range(ny):
            a = lo[i][j]
            if a is None or a >= T:
                continue
            top = min(T, hi[i][j])
            h = top - a
            if h <= 0:
                continue
            V += h * dA
            mx += x * h * dA
            mz += (a + top) / 2 * h * dA
            if hi[i][j] > T:   # kolom memotong bidang air
                y = y0 + (j + 0.5) * dy
                Aw += dA
                It += (y * y + dy * dy / 12) * dA
                xs.append(x)
                ys.append(y)
    if V <= 0:
        return None
    KB, LCB = mz / V, mx / V
    BM = It / V if V else 0
    Lwl = (max(xs) - min(xs) + dx) if xs else 0
    Bwl = (max(ys) - min(ys) + dy) if ys else 0
    Cb = V / (Lwl * Bwl * T) if Lwl and Bwl and T else 0
    m3 = V * 1e-9
    return {"T": T, "V": V, "tawar": m3 * rho[0], "laut": m3 * rho[1], "KB": KB, "KM": KB + BM, "LCB": LCB, "Aw": Aw,
            "Lwl": Lwl, "Bwl": Bwl, "Cb": Cb, "TPC": Aw * 1e-6 * rho[0] / 1000}   # TPC: kg per mm sarat (air tawar)


def analisis(data: bytes, naik="z", haluan="auto", faktor=1.0, berat=None, kg=None, sarat=None):
    """Hasil lengkap dari file STL. haluan: auto | kanan | kiri (letak haluan di model asli, sepanjang sumbu terpanjang).
    berat (kg) -> sarat rancangan dicari; kg (mm) -> GM & stabilitas. Hasil selalu digambar dengan haluan di kanan (AP = Fr 0 di kiri)."""
    tri = baca_stl(data)
    tri, L, B, D = _sumbu(tri, naik, haluan == "kiri", faktor)
    if min(L, B, D) <= 0:
        raise ValueError("Model datar/kosong")
    lo, hi, dx, dy, y0 = _kolom(tri, L, B)
    if haluan == "auto":   # haluan = ujung yang lebih ramping di dekat geladak; kalau ada di kiri, balik
        nx, k = len(lo), max(1, len(lo) // 25)
        lebar = lambda i: sum(1 for v in lo[i] if v is not None)
        if lebar(k) < lebar(nx - 1 - k):
            tri = [tuple((L - v[0], v[1], v[2]) for v in t) for t in tri]
            lo, hi, dx, dy, y0 = _kolom(tri, L, B)
    rho = (1000.0, 1025.0)
    langkah = _bulat_langkah(D / 12)
    tab = []
    T = langkah
    while T < D * 0.95:
        h = _hidro_satu(T, lo, hi, dx, dy, y0, rho)
        if h:
            tab.append(h)
        T += langkah
    dwl = None
    if sarat:
        dwl = _hidro_satu(float(sarat), lo, hi, dx, dy, y0, rho)
    elif berat and tab:
        a, b = 0.0, D * 0.98
        for _ in range(40):   # cari sarat yang memberi displasemen = berat (air tawar)
            m = (a + b) / 2
            h = _hidro_satu(m, lo, hi, dx, dy, y0, rho)
            if h and h["tawar"] < berat:
                a = m
            else:
                b = m
        dwl = _hidro_satu(round((a + b) / 2, 1), lo, hi, dx, dy, y0, rho)
    if dwl and not any(abs(r["T"] - dwl["T"]) < 1e-6 for r in tab):
        tab.append(dwl)
        tab.sort(key=lambda r: r["T"])
    stab = None
    if dwl and kg is not None:
        GM = dwl["KM"] - float(kg)
        RM10 = dwl["tawar"] * 9.81 * (GM / 1000) * math.sin(math.radians(10))
        Lwl_m = dwl["Lwl"] / 1000
        stab = {"KG": float(kg), "GM": GM, "RM10": RM10, "stabil": GM > 0, "v_fn04": 0.4 * math.sqrt(9.81 * Lwl_m) if Lwl_m else 0}
    return {"L": L, "B": B, "D": D, "segitiga": len(tri), "hidro": tab, "dwl": dwl, "stab": stab, "_tri": tri, "faktor": faktor}


def _bulat_langkah(x):
    if x <= 0:
        return 1
    p = 10 ** math.floor(math.log10(x))
    for k in (1, 2, 5, 10):
        if x <= k * p:
            return k * p
    return 10 * p


# ---------------------------------------------------------------- tampak (SVG)
def _f(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def _siluet(polys, w_garis):
    """Garis luar bersih dari kumpulan segitiga: gambar tebal hitam lalu tutup dengan isi putih."""
    rapi = []
    for a, b, c in polys:   # samakan arah putaran semua segitiga, kalau tidak isian saling meniadakan (nonzero)
        luas = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(luas) < 1e-9:
            continue
        rapi.append((a, b, c) if luas > 0 else (a, c, b))
    d = "".join(f"M{_f(a[0])} {_f(a[1])}L{_f(b[0])} {_f(b[1])}L{_f(c[0])} {_f(c[1])}Z" for a, b, c in rapi)
    return (f'<path d="{d}" fill="#000" stroke="#000" stroke-width="{_f(w_garis * 2)}" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="#fff" stroke="#fff" stroke-width="{_f(w_garis * 0.5)}" stroke-linejoin="round"/>')


def _ukuran(x1, y1, x2, y2, teks, s, sisi=1, tegak=False):
    """Garis ukuran dengan panah dan angka."""
    p = s * 0.9
    if not tegak:
        y = y1
        return (f'<g class="uk"><line x1="{_f(x1)}" y1="{_f(y)}" x2="{_f(x2)}" y2="{_f(y)}"/>'
                f'<path d="M{_f(x1)} {_f(y)}l{_f(p)} {_f(-p / 3)}v{_f(p * 2 / 3)}zM{_f(x2)} {_f(y)}l{_f(-p)} {_f(-p / 3)}v{_f(p * 2 / 3)}z"/>'
                f'<line x1="{_f(x1)}" y1="{_f(y - p)}" x2="{_f(x1)}" y2="{_f(y + p)}"/><line x1="{_f(x2)}" y1="{_f(y - p)}" x2="{_f(x2)}" y2="{_f(y + p)}"/>'
                f'<text x="{_f((x1 + x2) / 2)}" y="{_f(y - p * 0.6 * sisi)}" text-anchor="middle" font-size="{_f(s * 1.5)}">{_esc(teks)}</text></g>')
    x = x1
    return (f'<g class="uk"><line x1="{_f(x)}" y1="{_f(y1)}" x2="{_f(x)}" y2="{_f(y2)}"/>'
            f'<path d="M{_f(x)} {_f(y1)}l{_f(-p / 3)} {_f(p)}h{_f(p * 2 / 3)}zM{_f(x)} {_f(y2)}l{_f(-p / 3)} {_f(-p)}h{_f(p * 2 / 3)}z"/>'
            f'<text x="{_f(x + p * 0.8 * sisi)}" y="{_f((y1 + y2) / 2)}" text-anchor="middle" font-size="{_f(s * 1.5)}" '
            f'transform="rotate(-90 {_f(x + p * 0.8 * sisi)} {_f((y1 + y2) / 2)})">{_esc(teks)}</text></g>')


GAYA_SVG = ("<style>.uk line{stroke:#000;stroke-width:VAR}.uk path{fill:#000}.uk text,.lb{font-family:Arial,sans-serif;fill:#000}"
            ".cl{stroke:#000;stroke-width:VAR;stroke-dasharray:VAR3 VAR1 VAR05 VAR1}.dwl{stroke:#1F5FA8;stroke-width:VAR}.dwlt{fill:#1F5FA8;font-family:Arial,sans-serif}</style>")


def _normal(t):
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t
    ux, uy, uz, vx, vy, vz = bx - ax, by - ay, bz - az, cx - ax, cy - ay, cz - az
    n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
    m = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1
    return (n[0] / m, n[1] / m, n[2] / m)


def _rusuk(tri):
    """Rusuk tajam (sudut antar bidang > 35 derajat) dan rusuk tepi: garis detail di tiap tampak."""
    nor = [_normal(t) for t in tri]
    kunci = lambda v: (round(v[0], 2), round(v[1], 2), round(v[2], 2))
    peta = {}
    for k, t in enumerate(tri):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            ka, kb = kunci(a), kunci(b)
            if ka == kb:
                continue
            e = (ka, kb) if ka < kb else (kb, ka)
            peta.setdefault(e, [a, b, []])[2].append(k)
    out = []
    batas = math.cos(math.radians(35))
    for a, b, fs in peta.values():
        if len(fs) == 1:
            out.append((a, b, nor[fs[0]], nor[fs[0]]))
        elif len(fs) == 2:
            n1, n2 = nor[fs[0]], nor[fs[1]]
            if n1[0] * n2[0] + n1[1] * n2[1] + n1[2] * n2[2] < batas:
                out.append((a, b, n1, n2))
    return out


def _garis_detail(rusuk, proyeksi, arah, w):
    """Rusuk yang setidaknya satu bidangnya menghadap pengamat (arah = vektor ke pengamat)."""
    d = []
    for a, b, n1, n2 in rusuk:
        if max(n1[0] * arah[0] + n1[1] * arah[1] + n1[2] * arah[2], n2[0] * arah[0] + n2[1] * arah[1] + n2[2] * arah[2]) <= 0.05:
            continue
        p, q = proyeksi(a), proyeksi(b)
        if abs(p[0] - q[0]) + abs(p[1] - q[1]) < 1e-6:
            continue
        d.append(f"M{_f(p[0])} {_f(p[1])}L{_f(q[0])} {_f(q[1])}")
    return f'<path d="{"".join(d)}" fill="none" stroke="#3A3A3A" stroke-width="{_f(w * 0.45)}" stroke-linecap="round"/>' if d else ""


def tampak(hasil):
    """Tiga tampak: samping (profil), atas (denah), depan (potongan lebar). Dikembalikan sebagai dict nama -> svg."""
    tri, L, B, D = hasil["_tri"], hasil["L"], hasil["B"], hasil["D"]
    s = max(L, B, D) / 110   # satuan huruf & panah
    w = s * 0.18
    gaya = GAYA_SVG.replace("VAR3", _f(s * 3)).replace("VAR1", _f(s)).replace("VAR05", _f(s * 0.5)).replace("VAR", _f(w * 0.6))
    T = hasil["dwl"]["T"] if hasil.get("dwl") else None
    m = s * 5
    out = {}
    rus = _rusuk(tri)
    # samping: x ke kanan, z ke atas
    poly = [((a[0], D - a[2]), (b[0], D - b[2]), (c[0], D - c[2])) for a, b, c in tri]
    isi = _siluet(poly, w) + _garis_detail(rus, lambda v: (v[0], D - v[2]), (0, -1, 0), w)
    if T:
        yy = D - T
        isi += f'<line class="dwl" x1="{_f(-m * 0.4)}" y1="{_f(yy)}" x2="{_f(L + m * 0.4)}" y2="{_f(yy)}"/><text class="dwlt" x="{_f(L + m * 0.5)}" y="{_f(yy + s * 0.5)}" font-size="{_f(s * 1.4)}">DWL</text>'
    isi += f'<line class="cl" x1="{_f(-m * 0.4)}" y1="{_f(D)}" x2="{_f(L + m * 0.4)}" y2="{_f(D)}"/><text class="lb" x="{_f(L + m * 0.5)}" y="{_f(D + s * 0.5)}" font-size="{_f(s * 1.4)}">BL</text>'
    isi += _ukuran(0, D + m * 0.9, L, D + m * 0.9, f"LOA {_f(L)}", s)
    isi += _ukuran(-m * 0.7, 0, -m * 0.7, D, f"D {_f(D)}", s, -1, True)
    out["samping"] = _svg(isi + gaya, -m * 1.5, -m * 0.6, L + m * 3.2, D + m * 2.2)
    # atas: x ke kanan, y (kiri kapal di atas)
    poly = [((a[0], -a[1]), (b[0], -b[1]), (c[0], -c[1])) for a, b, c in tri]
    isi = _siluet(poly, w) + _garis_detail(rus, lambda v: (v[0], -v[1]), (0, 0, 1), w)
    isi += f'<line class="cl" x1="{_f(-m * 0.5)}" y1="0" x2="{_f(L + m * 0.5)}" y2="0"/><text class="lb" x="{_f(-m * 0.6)}" y="{_f(s * 0.5)}" text-anchor="end" font-size="{_f(s * 1.4)}">CL</text>'
    isi += _ukuran(L + m * 0.8, -B / 2, L + m * 0.8, B / 2, f"B {_f(B)}", s, 1, True)
    out["atas"] = _svg(isi + gaya, -m * 1.6, -B / 2 - m * 0.6, L + m * 3.2, B + m * 1.2)
    # depan: y ke kanan, z ke atas
    poly = [((a[1], D - a[2]), (b[1], D - b[2]), (c[1], D - c[2])) for a, b, c in tri]
    isi = _siluet(poly, w) + _garis_detail(rus, lambda v: (v[1], D - v[2]), (1, 0, 0), w)
    if T:
        isi += f'<line class="dwl" x1="{_f(-B / 2 - m * 0.3)}" y1="{_f(D - T)}" x2="{_f(B / 2 + m * 0.3)}" y2="{_f(D - T)}"/>'
    isi += f'<line class="cl" x1="0" y1="{_f(-m * 0.4)}" x2="0" y2="{_f(D + m * 0.4)}"/>'
    isi += _ukuran(-B / 2, D + m * 0.9, B / 2, D + m * 0.9, f"{_f(B)}", s)
    out["depan"] = _svg(isi + gaya, -B / 2 - m * 0.8, -m * 0.6, B + m * 1.6, D + m * 2.2)
    return out


def _svg(isi, x, y, w, h):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{_f(x)} {_f(y)} {_f(w)} {_f(h)}" preserveAspectRatio="xMidYMid meet">{isi}</svg>'


# ---------------------------------------------------------------- daftar & diagram
JENIS_KABEL = {"daya": ("#D62828", "", "Daya DC (+/-)"), "sinyal": ("#2B59C3", "", "Sinyal kontrol (PWM)"),
               "data": ("#7B3FA0", "5 3", "Data / tether"), "tether": ("#7B3FA0", "5 3", "Tether / kabel data"),
               "mekanis": ("#2A9D55", "", "Mekanis (tuas/poros)"), "ac": ("#E07A1F", "", "Daya AC")}


def baca_komponen(teks):
    """Baris 'E1 | Servo kemudi | Fr 0.4 | keterangan' -> daftar dict."""
    out = []
    for ln in str(teks or "").splitlines():
        p = [x.strip() for x in ln.split("|")]
        if not p or not p[0]:
            continue
        out.append({"kode": p[0][:12], "nama": (p[1] if len(p) > 1 else "")[:60], "posisi": (p[2] if len(p) > 2 else "")[:24],
                    "ket": (p[3] if len(p) > 3 else "")[:60]})
    return out[:60]


def baca_sambungan(teks):
    """Baris 'E3 > SEKRING > E6 : daya' -> daftar (dari, ke, jenis)."""
    out = []
    for ln in str(teks or "").splitlines():
        if not ln.strip():
            continue
        jenis = "daya"
        if ":" in ln:
            ln, j = ln.rsplit(":", 1)
            jenis = j.strip().lower() or "daya"
        simpul = [x.strip()[:24] for x in re.split(r"\s*(?:->|>|—|-{1,2}|,)\s*", ln) if x.strip()]
        for a, b in zip(simpul, simpul[1:]):
            out.append((a, b, jenis if jenis in JENIS_KABEL else "daya"))
    return out[:120]


def diagram(komponen, sambungan):
    """Diagram satu garis berlapis (dari sumber ke beban). SVG dalam satuan mm."""
    if not sambungan:
        return ""
    nama = {k["kode"]: k["nama"] for k in komponen}
    simpul = []
    for a, b, _ in sambungan:
        for x in (a, b):
            if x not in simpul:
                simpul.append(x)
    keluar = {x: [] for x in simpul}
    masuk = {x: 0 for x in simpul}
    for a, b, _ in sambungan:
        keluar[a].append(b)
        masuk[b] += 1
    lapis = {x: 0 for x in simpul}
    for _ in range(len(simpul)):   # jalur terpanjang, aman dari siklus karena dibatasi
        ubah = False
        for a, b, _ in sambungan:
            if lapis[b] < lapis[a] + 1 and lapis[a] + 1 < len(simpul):
                lapis[b] = lapis[a] + 1
                ubah = True
        if not ubah:
            break
    baris = {}
    for x in simpul:
        baris.setdefault(lapis[x], []).append(x)
    bw, bh, gx, gy = 34.0, 12.0, 12.0, 6.0   # lapisan = kolom (kiri ke kanan), cocok untuk lembar lanskap
    tinggi = max(len(v) for v in baris.values()) * (bh + gy)
    pos = {}
    for l, xs in baris.items():
        tot = len(xs) * (bh + gy) - gy
        y0b = (tinggi - gy - tot) / 2
        for k, x in enumerate(xs):
            pos[x] = (l * (bw + gx), y0b + k * (bh + gy))
    lebar = (max(baris) + 1) * (bw + gx)
    isi = []
    for a, b, j in sambungan:
        warna, putus, _ = JENIS_KABEL[j]
        (x1, y1), (x2, y2) = pos[a], pos[b]
        da = f' stroke-dasharray="{putus}"' if putus else ""
        if abs(x1 - x2) < 1e-6:   # satu lapisan: sambung tegak di sisi kanan
            xa = x1 + bw
            ya, yb = y1 + bh / 2, y2 + bh / 2
            isi.append(f'<path d="M{_f(xa)} {_f(ya)}h{_f(gx / 3)}V{_f(yb)}H{_f(xa)}" stroke="{warna}" fill="none" stroke-width="0.5"{da}/>')
        else:
            ax, ay, bx, by = x1 + bw, y1 + bh / 2, x2, y2 + bh / 2
            if bx < ax:   # mundur (siklus): lewat bawah
                yy = max(y1, y2) + bh + gy / 2
                isi.append(f'<path d="M{_f(x1 + bw / 2)} {_f(y1 + bh)}V{_f(yy)}H{_f(x2 + bw / 2)}V{_f(y2 + bh)}" stroke="{warna}" fill="none" stroke-width="0.5"{da}/>')
            else:
                mid = ax + gx / 2
                isi.append(f'<path d="M{_f(ax)} {_f(ay)}H{_f(mid)}V{_f(by)}H{_f(bx)}" stroke="{warna}" fill="none" stroke-width="0.5"{da}/>')
    for x in simpul:
        px, py = pos[x]
        ada = x in nama
        judul = f"{x} {nama[x]}".upper() if ada and nama[x] else x.upper()
        isi.append(f'<rect x="{_f(px)}" y="{_f(py)}" width="{_f(bw)}" height="{_f(bh)}" fill="{"#FFF6D6" if ada else "#fff"}" stroke="#000" stroke-width="0.35"/>')
        for k, bar in enumerate(_pecah(judul, 22)[:2]):
            isi.append(f'<text x="{_f(px + bw / 2)}" y="{_f(py + bh / 2 + (k - 0.35) * 3.3 + (0 if len(_pecah(judul, 22)) > 1 else 1.4))}" text-anchor="middle" '
                       f'font-family="Arial,sans-serif" font-size="2.6" font-weight="700">{_esc(bar)}</text>')
    w, h = lebar + 8 - gx, tinggi + 8 - gy + bh
    return _svg("".join(isi), -4, -4, w, h).replace("<svg ", f'<svg style="width:{_f(w * 1.15)}mm;max-width:100%;max-height:150mm" ', 1)


def _pecah(t, n):
    kata, out, cur = t.split(), [], ""
    for k in kata:
        if len(cur) + len(k) + 1 > n and cur:
            out.append(cur)
            cur = k
        else:
            cur = (cur + " " + k).strip()
    if cur:
        out.append(cur)
    return out or [t]


def legenda(sambungan):
    jenis = []
    for _, _, j in sambungan:
        if j not in jenis:
            jenis.append(j)
    return jenis


# ---------------------------------------------------------------- lembar A3
JENIS_GAMBAR = {"GA": "Rencana Umum / General Arrangement", "EL": "Tata letak kelistrikan / Electrical layout", "ST": "Struktur / Structure",
                "ME": "Mesin / Machinery", "LN": "Rencana garis / Lines plan", "DT": "Gambar detail / Detail drawing", "AS": "Gambar rakitan / Assembly",
                "SK": "Skema / Schematic", "LL": "Lainnya / Other"}


def _tabel(judul, kepala, baris, sorot=None, rata=None):
    th = "".join(f"<th>{_esc(str(h))}</th>" for h in kepala) if kepala else ""
    tr = ""
    for k, b in enumerate(baris):
        cls = ' class="sor"' if sorot is not None and k == sorot else ""
        tr += f"<tr{cls}>" + "".join(f'<td{" class=r" if (rata and i in rata) else ""}>{_esc(str(x))}</td>' for i, x in enumerate(b)) + "</tr>"
    return f'<div class="tb"><h4>{_esc(judul)}</h4><table>{("<thead><tr>" + th + "</tr></thead>") if th else ""}<tbody>{tr}</tbody></table></div>'


def _n(v, d=1):
    try:
        return f"{float(v):.{d}f}"
    except (TypeError, ValueError):
        return "-"


def lembar(g, gambar_url, hasil=None, views=None, qr=None):
    """HTML satu lembar A3 lanskap. g = dict gambar (nomor, judul, data, ...). gambar_url(id) -> url berkas gambar.
    qr = {"periksa": (url, nama, tgl) | None, "setuju": (...)}"""
    d = g.get("data") or {}
    e = _esc
    blok = []   # panel kiri
    for v_nama, v_judul in (("samping", "PROFIL / SIDE VIEW"), ("atas", "DENAH / TOP VIEW"), ("depan", "TAMPAK DEPAN / FRONT VIEW")):
        if views and views.get(v_nama) and d.get("tampak", {}).get(v_nama, True):
            blok.append(f'<figure class="vw vw-{v_nama}">{views[v_nama]}<figcaption>{e(v_judul)} <span>(skala {e(g.get("skala") or "-")})</span></figcaption></figure>')
    for gb in d.get("gambar") or []:
        blok.append(f'<figure class="vw vw-img"><img src="{e(gambar_url(gb["id"]))}" alt="{e(gb.get("judul") or "")}"><figcaption>{e(gb.get("judul") or "")}</figcaption></figure>')
    komp = baca_komponen(d.get("komponen"))
    samb = baca_sambungan(d.get("sambungan"))
    dg = diagram(komp, samb)
    if dg:
        blok.append(f'<figure class="vw vw-dg">{dg}<figcaption>DIAGRAM SATU GARIS / SINGLE-LINE DIAGRAM <span>(tanpa skala)</span></figcaption></figure>')
    kanan = []
    ut = []
    if hasil:
        ut += [("Panjang keseluruhan / LOA", f"{_n(hasil['L'], 0)} mm"), ("Lebar / Breadth B", f"{_n(hasil['B'], 0)} mm"), ("Tinggi / Depth D", f"{_n(hasil['D'], 0)} mm")]
        w = hasil.get("dwl")
        if w:
            ut += [("Sarat rancangan / Draft T", f"{_n(w['T'], 0)} mm"), ("Lambung timbul / Freeboard", f"{_n(hasil['D'] - w['T'], 0)} mm"),
                   ("Panjang garis air / Lwl", f"{_n(w['Lwl'], 0)} mm"), ("Displasemen (tawar / laut)", f"{_n(w['tawar'])} / {_n(w['laut'])} kg"),
                   ("Koefisien blok / Cb", _n(w["Cb"], 2))]
    for ln in str(d.get("ukuran") or "").splitlines():
        if "|" in ln:
            a, b = ln.split("|", 1)
            ut.append((a.strip()[:48], b.strip()[:30]))
    if ut:
        kanan.append(_tabel("UKURAN UTAMA / PRINCIPAL PARTICULARS", None, ut, rata={1}))
    if hasil and hasil.get("hidro"):
        dw = hasil.get("dwl")
        rows, sor = [], None
        for k, r in enumerate(hasil["hidro"][:14]):
            if dw and abs(r["T"] - dw["T"]) < 1e-6:
                sor = k
            rows.append([_n(r["T"], 0), _n(r["tawar"]), _n(r["laut"]), _n(r["KB"], 0), _n(r["KM"], 0), _n(r["LCB"], 0), _n(r["TPC"], 2)])
        kanan.append(_tabel("HIDROSTATIK / HYDROSTATICS", ["T mm", "Δ tawar kg", "Δ laut kg", "KB mm", "KM mm", "LCB mm", "kg/mm"], rows, sorot=sor, rata=set(range(7))))
        cat = []
        if dw:
            cat.append(f"Baris biru = DWL (T {_n(dw['T'], 0)} mm).")
        st = hasil.get("stab")
        if st:
            cat.append(f"KG {_n(st['KG'], 0)} mm → GM = KM − KG = {_n(st['GM'], 0)} mm ({'stabil' if st['stabil'] else 'TIDAK STABIL'}).")
            cat.append(f"Momen pengembali oleng 10°: {_n(st['RM10'], 2)} N·m. Kecepatan lambung (Fn 0,4) ≈ {_n(st['v_fn04'], 2)} m/s.")
        cat.append("Air tawar ρ=1000, laut ρ=1025 kg/m³. LCB diukur dari AP (Fr 0). Dihitung otomatis dari model 3D.")
        kanan.append('<p class="kecil">' + "<br>".join(e(x) for x in cat) + "</p>")
    if komp:
        kanan.append(_tabel("DAFTAR KOMPONEN / EQUIPMENT LIST", ["Kode", "Nama", "Posisi"], [[k["kode"], k["nama"] + (f" ({k['ket']})" if k["ket"] else ""), k["posisi"]] for k in komp]))
    if samb:
        lg = "".join(f'<li><i style="border-top:2px {"dashed" if JENIS_KABEL[j][1] else "solid"} {JENIS_KABEL[j][0]}"></i>{e(JENIS_KABEL[j][2])}</li>' for j in legenda(samb))
        kanan.append(f'<div class="tb"><h4>LEGENDA KABEL / CABLE LEGEND</h4><ul class="lg">{lg}</ul></div>')
    catatan = [x.strip() for x in str(d.get("catatan") or "").splitlines() if x.strip()]
    cat_html = ("<div class='cat'><h4>CATATAN / NOTES</h4><ol>" + "".join(f"<li>{e(x)}</li>" for x in catatan[:12]) + "</ol></div>") if catatan else "<div class='cat'></div>"

    def ttd(kunci, label, nama, tgl):
        q = (qr or {}).get(kunci)
        isi = f'<div class="qr" data-qr="{e(q[0])}"></div>' if q else ""
        return f'<div class="c ttd"><small>{label}</small><b>{e(nama or "-")}</b>{f"<em>{e(tgl)}</em>" if tgl else ""}{isi}</div>'

    zona = "".join(f"<span>{i}</span>" for i in range(1, 9))
    zh = "".join(f"<span>{c}</span>" for c in "ABCDEF")
    jenis = JENIS_GAMBAR.get(g.get("kode"), g.get("jenis_dok") or "")
    status = {"draf": "Draf / Draft", "periksa": "Untuk diperiksa / For checking", "diperiksa": "Sudah diperiksa / Checked", "disetujui": "Disetujui / Approved"}.get(g.get("status"), "Untuk tinjauan / For review")
    kop = f"""<div class="kop">
<div class="c c2"><small>Pemilik sah / Legal owner</small><b class="bs">Mahardika Cakrawala Indonesia</b></div><div class="c c2"><small>Jenis dokumen / Document type</small><b>{e(jenis)}</b></div>
<div class="c"><small>Dibuat oleh / Created by</small><b>{e(g.get("dibuat_nama") or "-")}</b></div>
{ttd("periksa", "Diperiksa / Checked by", g.get("pemeriksa_nama") if g.get("periksa_at") else (g.get("pemeriksa_nama") or "-") + (" (belum)" if g.get("pemeriksa_nama") else ""), (g.get("periksa_at") or "")[:10])}
{ttd("setuju", "Disetujui / Approved by", g.get("penyetuju_nama") if g.get("setuju_at") else (g.get("penyetuju_nama") or "-") + (" (belum)" if g.get("penyetuju_nama") else ""), (g.get("setuju_at") or "")[:10])}
<div class="c c2"><small>Status dokumen / Document status</small><b>{e(status)}</b></div>
<div class="c c3 jd"><small>Judul / Title</small><strong>{e(g.get("judul") or "")}</strong><span>{e(g.get("sub") or "")}</span></div>
<div class="c nr"><small>No. identifikasi / Identification no.</small><b class="bs">{e(g.get("nomor") or "")}</b></div><div class="c rv"><small>Rev.</small><b class="bs">{e(g.get("rev") or "A")}</b></div><div class="c lm"><small>Lembar / Sheet</small><b class="bs">{e(g.get("lembar") or "1/1")}</b></div>
<div class="c"><small>Tgl terbit / Date of issue</small><b>{e(g.get("tanggal") or "")}</b></div><div class="c"><small>Bahasa</small><b>{e(g.get("bahasa") or "id/en")}</b></div><div class="c"><small>Skala / Scale</small><b class="bs">{e(g.get("skala") or "-")}</b></div>
<div class="c"><small>Proyeksi</small><svg viewBox="0 0 40 16" class="pry"><path d="M2 4 L14 1 V15 L2 12 Z" fill="none" stroke="#000" stroke-width="0.8"/><circle cx="28" cy="8" r="6.5" fill="none" stroke="#000" stroke-width="0.8"/><circle cx="28" cy="8" r="3" fill="none" stroke="#000" stroke-width="0.8"/><path d="M0 8H40" stroke="#000" stroke-width="0.4" stroke-dasharray="3 1 1 1"/></svg></div>
</div>"""
    riw = d.get("riwayat") or []
    riw_html = ""
    if riw:
        riw_html = "<table class='riw'><tr><th>Rev</th><th>Tanggal</th><th>Keterangan</th></tr>" + "".join(
            f"<tr><td>{e(r.get('rev'))}</td><td>{e(r.get('tgl'))}</td><td>{e(r.get('ket'))}</td></tr>" for r in riw[-4:]) + "</table>"
    return f"""<div class="a3"><div class="zn zt">{zona}</div><div class="zn zb">{zona}</div><div class="zv zl">{zh}</div><div class="zv zr">{zh}</div>
<div class="tk"></div><div class="tk tk2"></div><div class="tk tk3"></div><div class="tk tk4"></div>
<div class="dlm"><img class="lg-mci" src="/aset/mci-wordmark.png" alt="MCI">
<div class="isi-k{' satu' if not kanan else ''}"><div class="kiri">{"".join(blok) or '<p class="kosong">Belum ada tampak. Unggah model STL atau gambar.</p>'}</div>{('<div class="kanan">' + "".join(kanan) + "</div>") if kanan else ""}</div>
<div class="bawah">{cat_html}<div class="kopw">{riw_html}{kop}</div></div></div></div>"""


LEMBAR_CSS = """@page{size:A3 landscape;margin:0}*{box-sizing:border-box}html,body{margin:0}
body{background:#C9CED6;font-family:"DejaVu Sans",Arial,"Liberation Sans",sans-serif;color:#000;padding:14px}
.a3{position:relative;width:420mm;height:297mm;background:#fff;margin:0 auto 14px;box-shadow:0 4px 22px rgba(0,0,0,.2);overflow:hidden;page-break-after:always}
.zn{position:absolute;left:10mm;right:10mm;height:5mm;display:grid;grid-template-columns:repeat(8,1fr);font-size:7pt;border:.35mm solid #000}.zt{top:5mm}.zb{bottom:5mm}
.zn span,.zv span{display:grid;place-items:center;border-right:.25mm solid #000}.zn span:last-child,.zv span:last-child{border:0}
.zv{position:absolute;top:10mm;bottom:10mm;width:5mm;display:grid;grid-template-rows:repeat(6,1fr);font-size:7pt;border:.35mm solid #000}.zl{left:5mm}.zr{right:5mm}.zv span{border-right:0;border-bottom:.25mm solid #000}
.tk{position:absolute;left:50%;top:0;width:.5mm;height:10mm;background:#000}.tk2{top:auto;bottom:0}.tk3{left:0;top:50%;width:10mm;height:.5mm}.tk4{left:auto;right:0;top:50%;width:10mm;height:.5mm}
.dlm{position:absolute;inset:10mm;border:.7mm solid #000;display:flex;flex-direction:column;padding:4mm 5mm 0}
.lg-mci{position:absolute;left:5mm;top:4mm;height:11mm}
.isi-k{flex:1;min-height:0;display:grid;grid-template-columns:1fr 112mm;gap:7mm;padding-top:14mm}.isi-k.satu{grid-template-columns:1fr}
.kiri{display:flex;flex-wrap:wrap;align-content:flex-start;gap:4mm 8mm;min-height:0;overflow:hidden}
.vw{margin:0;display:flex;flex-direction:column;min-width:0}.vw svg,.vw img{width:100%;height:auto;max-height:92mm;display:block;object-fit:contain}
.vw figcaption{font-weight:700;font-size:10pt;margin-top:1.5mm}.vw figcaption span{font-weight:400;font-size:8pt}
.vw-samping,.vw-img,.vw-dg{flex:1 1 100%}.vw-dg svg{height:auto;max-height:150mm}.vw-atas{flex:1 1 62%}.vw-depan{flex:0 1 28%}
.kanan{display:flex;flex-direction:column;gap:4mm;min-height:0;overflow:hidden}
.tb h4,.cat h4{margin:0 0 1.2mm;font-size:9pt}.tb table{width:100%;border-collapse:collapse;font-size:7pt}
.tb th,.tb td{border:.25mm solid #000;padding:.6mm 1.2mm;text-align:left}.tb th{background:#E8EBEF;font-size:6.6pt}.tb td.r{text-align:right}.tb tr.sor td{background:#D6E6F5;font-weight:700}
.kecil{font-size:6.6pt;line-height:1.45;margin:-1.5mm 0 0}
.lg{list-style:none;margin:0;padding:0;font-size:7pt}.lg li{display:flex;align-items:center;gap:2mm;margin:.8mm 0}.lg i{display:inline-block;width:10mm}
.bawah{display:grid;grid-template-columns:1fr 198mm;gap:6mm;align-items:end;margin-top:3mm}
.cat{font-size:7pt;padding-bottom:3mm}.cat ol{margin:0;padding-left:4mm;line-height:1.5}
.kopw{display:flex;flex-direction:column;align-items:stretch}
.kop{display:grid;grid-template-columns:repeat(6,1fr);border:.5mm solid #000;border-bottom:0;border-right:0;margin-right:-5mm}
.c{border-right:.35mm solid #000;border-bottom:.35mm solid #000;padding:.8mm 1.5mm;min-height:10mm;display:flex;flex-direction:column;position:relative}
.c small{font-size:5.6pt;color:#222}.c b{font-size:8.5pt;font-weight:400;margin-top:auto}.c b.bs{font-weight:700;font-size:11pt}
.c2{grid-column:span 3}.c3{grid-column:span 3;grid-row:span 2;align-items:center;text-align:center}.jd strong{font-size:24pt;margin-top:2mm;letter-spacing:.5pt}.jd span{font-size:8.5pt;margin-top:auto}
.nr{grid-column:span 1}.ttd em{font-size:6pt;font-style:normal}.ttd .qr{position:absolute;right:1mm;top:1mm;width:11mm;height:11mm}.ttd .qr svg{width:100%;height:100%;display:block}
.ttd{padding-right:13mm}.pry{width:16mm;margin-top:auto}
.riw{border-collapse:collapse;font-size:6.2pt;margin:0 -5mm 1.5mm 0;align-self:flex-end;width:100%}.riw td,.riw th{border:.25mm solid #000;padding:.4mm 1mm;text-align:left}
.kosong{font-size:10pt;color:#666}
.alat{text-align:center;margin:0 0 20px}.alat button{font:700 15px system-ui,sans-serif;padding:11px 18px;border-radius:10px;border:1.5px solid #14213D;background:#fff;color:#14213D;cursor:pointer}
@media print{body{background:#fff;padding:0}.a3{box-shadow:none;margin:0}.alat{display:none}.bingkai{zoom:1!important}*{-webkit-print-color-adjust:exact;print-color-adjust:exact}}"""
