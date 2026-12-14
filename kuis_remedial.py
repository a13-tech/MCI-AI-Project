"""Kuis Remedial Evaluasi Anggota MCI (14 Des 2026).

Halaman publik: /kuisremedial
- Ujian susulan untuk Kuis Rapat Evaluasi (/kuisrapatevaluasi): materi dan pembagian bagian sama
  (6 soal Wawasan MCI, 4 soal STEAM, 10 soal Electrical & Aerospace Engineering), tetapi 20 soalnya baru.
- Batas lulus 70: skor 70 ke atas "Lulus", di bawah 70 "Belum lulus".
- Urutan pilihan A-C diacak setiap kali halaman dibuka; "Enggak tau" selalu di posisi terakhir.
- Kunci jawaban HANYA ada di server. Halaman cuma menerima ID pilihan (hash teks), jadi kode sumber halaman
  tidak membocorkan jawaban mana yang benar.
- Penilaian di POST /api/kuisremedial/nilai. Yang dikirim balik hanya skor total, status lulus, dan jumlah benar
  per bagian, bukan jawaban benar per nomor.
"""
import hashlib
import json
import random

from flask import Blueprint, Response, jsonify, request

bp = Blueprint("kuis_remedial", __name__)

BATAS_LULUS = 70

BAGIAN = [
    "Bagian 1: Pemahaman Internal MCI",
    "Bagian 2: Konsep STEAM & Pengembangan Proyek",
    "Bagian 3: Electrical & Aerospace Engineering",
]

# (bagian, soal, {huruf: teks})  -> pilihan D "Enggak tau" ditambahkan otomatis
SOAL = [
    (0, "Selain singkatan MCI, nama lain apa yang juga dipakai oleh organisasi Mahardika Cakrawala Indonesia?",
     {"A": "3 Serangkai Production", "B": "Trio Teknik Nusantara", "C": "Cakrawala Muda Studio"}),
    (0, "Apa arti semboyan MCI \"Trimatra Vijaya Mahe\"?",
     {"A": "Bersatu Kita Teguh", "B": "Di Tiga Bidang Kita Berjaya", "C": "Berkarya Tanpa Batas"}),
    (0, "Dari tiga pilar MCI (Engineering, Researching & Evolving), pilar mana yang menekankan kegiatan penelitian untuk menemukan pengetahuan baru?",
     {"A": "Engineering", "B": "Evolving", "C": "Researching"}),
    (0, "MCI adalah organisasi yang bergerak di bidang apa?",
     {"A": "Riset dan pengembangan teknologi (roket, elektronika, IoT, robotika, dan AI)",
      "B": "Kuliner dan pariwisata daerah",
      "C": "Perbankan dan asuransi"}),
    (0, "Seorang anggota mendapat nilai KPI 6. Menurut aturan baru dalam rapat evaluasi, apa yang terjadi pada anggota tersebut?",
     {"A": "Tetap aman karena nilainya sudah di atas batas minimal",
      "B": "Langsung naik jabatan",
      "C": "Masuk daftar tinjau ulang dan berpotensi dikeluarkan"}),
    (0, "Berapa lama seorang anggota tidak memberikan kontribusi sama sekali sampai ia otomatis dikeluarkan dari MCI?",
     {"A": "Satu bulan", "B": "Satu minggu", "C": "Satu tahun"}),
    (1, "Huruf 'M' dalam singkatan STEAM merujuk pada bidang apa?",
     {"A": "Mechanics", "B": "Mathematics", "C": "Manufacturing"}),
    (1, "Dalam merancang perangkat keras, apa yang dimaksud dengan ergonomi?",
     {"A": "Teknik menghemat daya baterai",
      "B": "Cara menulis kode program agar berjalan lebih cepat",
      "C": "Penyesuaian bentuk dan cara pakai alat agar nyaman dan aman bagi penggunanya"}),
    (1, "Dalam Engineering Design Process, jika hasil pengujian menunjukkan kinerja prototipe belum sesuai target, apa langkah yang paling tepat?",
     {"A": "Memperbaiki rancangan lalu menguji ulang prototipe (iterasi)",
      "B": "Menghentikan proyek dan membubarkan tim",
      "C": "Tetap memproduksi secara massal karena prototipe sudah jadi"}),
    (1, "Dalam proyek robot, tim mekanik, elektronik, dan pemrograman sudah menyelesaikan bagiannya masing-masing. Tahap apa yang dilakukan berikutnya agar robot bekerja sebagai satu kesatuan?",
     {"A": "Membongkar ulang semua bagian dari awal",
      "B": "System Integration: menggabungkan semua subsistem lalu mengujinya bersama",
      "C": "Membuat materi promosi sebelum robotnya diuji"}),
    (2, "Sebuah resistor 100 ohm diberi tegangan 5 volt. Menurut Hukum Ohm, berapa arus yang mengalir?",
     {"A": "500 A", "B": "20 A", "C": "0,05 A (50 mA)"}),
    (2, "Komponen elektronika apa yang berfungsi menyimpan muatan listrik untuk sementara dan sering dipakai untuk meratakan tegangan pada catu daya?",
     {"A": "Kapasitor", "B": "Resistor", "C": "Dioda"}),
    (2, "Pada papan mikrokontroler seperti ESP32 atau Arduino, apa fungsi utama pin ADC (Analog to Digital Converter)?",
     {"A": "Mengatur kecerahan LED dengan memanipulasi lebar pulsa",
      "B": "Membaca tegangan analog, misalnya dari sensor atau potensiometer, lalu mengubahnya menjadi angka digital",
      "C": "Menyimpan data program secara permanen saat daya dimatikan"}),
    (2, "Charger HP mengubah listrik AC dari stopkontak PLN menjadi listrik DC untuk mengisi baterai. Rangkaian apa di dalam charger yang mengubah AC menjadi DC?",
     {"A": "Inverter", "B": "Penyearah (rectifier)", "C": "Saklar"}),
    (2, "Protokol komunikasi serial yang memakai jalur TX dan RX, seperti saat Arduino mengirim data ke Serial Monitor di laptop, adalah?",
     {"A": "I2C", "B": "SPI", "C": "UART"}),
    (2, "Gaya aerodinamika yang arahnya berlawanan dengan arah gerak wahana terbang dan menghambat lajunya disebut apa?",
     {"A": "Drag", "B": "Lift", "C": "Thrust"}),
    (2, "Menurut Prinsip Bernoulli, apa yang terjadi pada tekanan udara ketika kecepatan aliran udaranya bertambah?",
     {"A": "Tekanannya naik", "B": "Tekanannya turun", "C": "Tekanannya tetap sama"}),
    (2, "Gerakan rotasi pesawat atau roket yang menaikkan dan menurunkan hidung wahana pada sumbu lateral (sumbu sayap) disebut apa?",
     {"A": "Roll", "B": "Yaw", "C": "Pitch"}),
    (2, "Roket menyemburkan gas panas ke bawah lewat nozzle, lalu roket terdorong ke atas. Hukum apa yang menjelaskan peristiwa ini?",
     {"A": "Hukum III Newton (aksi-reaksi)", "B": "Hukum I Newton (kelembaman)", "C": "Hukum Ohm"}),
    (2, "Apa fungsi utama stasiun darat (ground station) pada sistem roket atau kendaraan nirawak (UAV)?",
     {"A": "Mengisi bahan bakar wahana selama terbang",
      "B": "Menerima data telemetri dari wahana dan memantaunya secara real-time",
      "C": "Mengubah arah angin di sekitar lokasi peluncuran"}),
]

# Kunci jawaban (khusus evaluator) -- TIDAK PERNAH dikirim ke browser.
_KUNCI = "ABCACABCABCABBCABCAB"

ENGGAK_TAU = "Enggak tau"


def _id(no, teks):
    """ID pilihan = hash pendek dari nomor + teks. Tidak memberi petunjuk apa pun soal benar/salah."""
    return hashlib.sha1(f"remedial|{no}|{teks}".encode("utf-8")).hexdigest()[:10]


# peta ID -> huruf asli, per nomor soal
_PETA = []
for _no, (_b, _s, _op) in enumerate(SOAL, 1):
    _p = {_id(_no, t): h for h, t in _op.items()}
    _p[_id(_no, ENGGAK_TAU)] = "D"
    _PETA.append(_p)

assert len(_KUNCI) == len(SOAL) == 20


def _soal_acak():
    """Soal untuk browser: pilihan A-C diacak, 'Enggak tau' tetap terakhir, tanpa kunci."""
    keluar = []
    for no, (b, s, op) in enumerate(SOAL, 1):
        pilihan = [{"id": _id(no, t), "teks": t} for t in op.values()]
        random.shuffle(pilihan)
        pilihan.append({"id": _id(no, ENGGAK_TAU), "teks": ENGGAK_TAU})
        keluar.append({"no": no, "bagian": b, "soal": s, "pilihan": pilihan})
    return keluar


@bp.route("/api/kuisremedial/nilai", methods=["POST"])
def nilai():
    data = request.get_json(silent=True) or {}
    jwb = data.get("jawaban") or {}
    if not isinstance(jwb, dict):
        return jsonify({"ok": False, "pesan": "Format jawaban tidak dikenali."}), 400
    benar, tidak_tau, terjawab = 0, 0, 0
    per_bagian = [{"nama": n, "benar": 0, "total": 0} for n in BAGIAN]
    for i, (b, _s, _op) in enumerate(SOAL):
        per_bagian[b]["total"] += 1
        pid = jwb.get(str(i + 1))
        huruf = _PETA[i].get(pid) if isinstance(pid, str) else None
        if huruf is None:
            continue
        terjawab += 1
        if huruf == "D":
            tidak_tau += 1
        if huruf == _KUNCI[i]:
            benar += 1
            per_bagian[b]["benar"] += 1
    total = len(SOAL)
    skor = round(benar * 100 / total)
    return jsonify({"ok": True, "benar": benar, "total": total, "skor": skor,
                    "lulus": skor >= BATAS_LULUS, "batas": BATAS_LULUS,
                    "terjawab": terjawab, "tidak_tau": tidak_tau, "bagian": per_bagian})


@bp.route("/kuisremedial")
def halaman():
    data = json.dumps({"bagian": BAGIAN, "soal": _soal_acak(), "batas": BATAS_LULUS},
                      ensure_ascii=False).replace("</", "<\\/")
    html = HALAMAN.replace("__DATA__", data)
    return Response(html, mimetype="text/html",
                    headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"})


HALAMAN = """<!doctype html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex,nofollow">
<meta name="theme-color" content="#0B1730">
<title>Kuis Remedial Evaluasi | MCI</title>
<link rel="icon" href="/favicon.ico">
<style>
:root{--n:#0B1730;--n2:#13254A;--e:#2F6BFF;--g:#DCC48E;--g2:#A88A55;--t:#141B2B;--m:#5B6475;--bg:#F5F6F8;--ok:#1E8E5A;--no:#B3261E;--bd:#E3E6EC}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--t);font:16px/1.6 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
header{background:linear-gradient(135deg,var(--n),var(--n2));color:#fff;padding:28px 18px 34px;text-align:center}
header img{width:64px;height:64px;border-radius:14px}
header h1{margin:10px 0 2px;font-size:22px;letter-spacing:.02em}
header p{margin:0;color:#C9D3E6;font-size:14px}
header .mt{margin-top:8px;color:var(--g);font-style:italic;font-weight:600;letter-spacing:.06em;font-size:14px}
main{max-width:760px;margin:-18px auto 40px;padding:0 14px}
.kartu{background:#fff;border:1px solid var(--bd);border-radius:16px;padding:18px;margin-bottom:14px;box-shadow:0 1px 2px rgba(11,23,48,.04)}
.kartu h2{margin:0 0 8px;font-size:17px;color:var(--n)}
.petunjuk{color:var(--m);font-size:14.5px;margin:0}
.id{display:grid;gap:10px;grid-template-columns:1fr 1fr;margin-top:12px}
.id label{display:grid;gap:4px;font-size:13px;color:var(--m)}
.id input{font:inherit;padding:10px 12px;border:1px solid var(--bd);border-radius:10px;background:#FAFBFC}
@media(max-width:520px){.id{grid-template-columns:1fr}}
.bagian{margin:22px 4px 10px;font-size:15px;color:var(--g2);font-weight:700;letter-spacing:.02em}
.soal .no{display:inline-block;min-width:30px;height:30px;line-height:30px;text-align:center;border-radius:9px;background:var(--n);color:var(--g);font-weight:700;font-size:14px;margin-right:8px}
.soal .tanya{font-weight:600;margin:0 0 12px;display:flex;align-items:flex-start}
.soal .tanya span:last-child{flex:1}
.opsi{display:grid;gap:8px}
.opsi button{all:unset;display:flex;gap:10px;align-items:flex-start;padding:11px 13px;border:1.5px solid var(--bd);border-radius:12px;cursor:pointer;background:#fff;transition:border-color .15s,background .15s}
.opsi button:hover{border-color:#B9C6E4}
.opsi button:focus-visible{outline:2px solid var(--e);outline-offset:2px}
.opsi button .h{flex:none;width:26px;height:26px;border-radius:50%;border:1.5px solid #C7CEDB;display:grid;place-items:center;font-size:13px;font-weight:700;color:var(--m)}
.opsi button[aria-checked=true]{border-color:var(--e);background:#EEF3FF}
.opsi button[aria-checked=true] .h{background:var(--e);border-color:var(--e);color:#fff}
.opsi button.tt{color:var(--m)}
.bilah{position:sticky;bottom:0;background:rgba(245,246,248,.96);backdrop-filter:blur(6px);padding:12px 14px calc(12px + env(safe-area-inset-bottom));border-top:1px solid var(--bd)}
.bilah .isi{max-width:760px;margin:0 auto;display:flex;gap:12px;align-items:center}
.prog{flex:1}
.prog small{color:var(--m);font-size:13px}
.prog .jalur{height:8px;background:#E3E6EC;border-radius:8px;overflow:hidden;margin-top:4px}
.prog .jalur i{display:block;height:100%;width:0;background:linear-gradient(90deg,var(--e),var(--g));transition:width .2s}
.tombol{font:inherit;font-weight:700;border:0;border-radius:12px;padding:12px 20px;background:var(--n);color:var(--g);cursor:pointer}
.tombol:disabled{opacity:.45;cursor:not-allowed}
.tombol.lain{background:#fff;color:var(--n);border:1.5px solid var(--n)}
.hasil{text-align:center}
.hasil .skor{font-size:64px;font-weight:800;color:var(--n);line-height:1;margin:8px 0 4px}
.hasil .skor small{font-size:22px;color:var(--m);font-weight:600}
.hasil .status{display:inline-block;margin:10px 0 6px;padding:8px 22px;border-radius:999px;font-weight:800;font-size:18px;letter-spacing:.03em;color:#fff}
.hasil .status.lulus{background:var(--ok)}
.hasil .status.belum{background:var(--no)}
.hasil .batas{color:var(--m);font-size:13.5px;margin:0 0 10px}
.hasil .ket{color:var(--m);margin:0 0 14px}
.hasil .siapa{font-weight:600;margin:0 0 4px}
.rinci{display:grid;gap:8px;text-align:left;margin:14px 0}
.rinci div{display:flex;justify-content:space-between;gap:10px;padding:10px 12px;border:1px solid var(--bd);border-radius:10px;font-size:14.5px}
.rinci b{color:var(--n);white-space:nowrap}
.aksi{display:flex;gap:10px;justify-content:center;flex-wrap:wrap}
.galat{color:#B3261E;font-size:14px;margin:8px 0 0;text-align:center}
.sembunyi{display:none!important}
</style></head>
<body>
<header>
  <img src="/aset/logo-mci-192.webp" alt="Logo MCI" onerror="this.style.display='none'">
  <h1>Kuis Remedial Evaluasi</h1>
  <p>Uji Pemahaman Anggota MCI · Batas lulus 70</p>
  <div class="mt">Trimatra Vijaya Mahe</div>
</header>
<main>
  <section id="awal" class="kartu">
    <h2>Petunjuk Pengerjaan</h2>
    <p class="petunjuk">Kuis ini adalah remedial dari Kuis Rapat Evaluasi. Cakupan materinya sama: Wawasan Internal MCI, Konsep STEAM,
    Electrical Engineering, dan Aerospace Engineering, tetapi soalnya baru.
    Pilih satu jawaban yang paling tepat. Pilih <b>Enggak tau</b> secara jujur apabila kamu belum mengetahui atau memahami materinya.
    Skor muncul setelah semua soal dijawab dan dikirim. Kamu dinyatakan <b>Lulus</b> jika skormu 70 atau lebih.</p>
    <div class="id">
      <label>Nama lengkap<input id="nama" autocomplete="name" maxlength="80" placeholder="Nama kamu"></label>
      <label>Divisi / Tim<input id="divisi" maxlength="60" placeholder="Divisi atau tim"></label>
    </div>
  </section>
  <div id="daftar"></div>
  <section id="hasil" class="kartu hasil sembunyi" aria-live="polite"></section>
</main>
<div class="bilah" id="bilah"><div class="isi">
  <div class="prog"><small id="hitung">0 dari 20 soal terjawab</small><div class="jalur"><i id="isi"></i></div></div>
  <button class="tombol" id="kirim" disabled>Kirim jawaban</button>
</div><p class="galat sembunyi" id="galat"></p></div>
<script>
const DATA = __DATA__;
const jawab = {};
const daftar = document.getElementById("daftar");
const H = "ABCD";
let bagianLalu = -1;
DATA.soal.forEach(s => {
  if (s.bagian !== bagianLalu) {
    bagianLalu = s.bagian;
    const h = document.createElement("h3"); h.className = "bagian"; h.textContent = DATA.bagian[s.bagian]; daftar.appendChild(h);
  }
  const k = document.createElement("section"); k.className = "kartu soal";
  const t = document.createElement("p"); t.className = "tanya";
  const n = document.createElement("span"); n.className = "no"; n.textContent = s.no;
  const q = document.createElement("span"); q.textContent = s.soal; q.id = "q" + s.no;
  t.append(n, q); k.appendChild(t);
  const o = document.createElement("div"); o.className = "opsi"; o.setAttribute("role", "radiogroup"); o.setAttribute("aria-labelledby", "q" + s.no);
  s.pilihan.forEach((p, i) => {
    const b = document.createElement("button"); b.type = "button"; b.setAttribute("role", "radio"); b.setAttribute("aria-checked", "false");
    if (i === 3) b.classList.add("tt");
    const hh = document.createElement("span"); hh.className = "h"; hh.textContent = H[i];
    const tx = document.createElement("span"); tx.textContent = p.teks;
    b.append(hh, tx);
    b.onclick = () => {
      o.querySelectorAll("button").forEach(x => x.setAttribute("aria-checked", "false"));
      b.setAttribute("aria-checked", "true");
      jawab[s.no] = p.id; segarkan();
    };
    o.appendChild(b);
  });
  k.appendChild(o); daftar.appendChild(k);
});
const total = DATA.soal.length;
function segarkan() {
  const n = Object.keys(jawab).length;
  document.getElementById("hitung").textContent = n + " dari " + total + " soal terjawab";
  document.getElementById("isi").style.width = (n * 100 / total) + "%";
  document.getElementById("kirim").disabled = n < total;
}
const galat = document.getElementById("galat");
document.getElementById("kirim").onclick = async () => {
  const btn = document.getElementById("kirim"); btn.disabled = true; btn.textContent = "Menilai...";
  galat.classList.add("sembunyi");
  try {
    const r = await fetch("/api/kuisremedial/nilai", {method: "POST", headers: {"Content-Type": "application/json", "X-MCI": "1"}, body: JSON.stringify({jawaban: jawab})});
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.pesan || "Gagal menilai");
    tampil(d);
  } catch (e) {
    galat.textContent = "Jawaban belum terkirim. Cek koneksi lalu coba lagi.";
    galat.classList.remove("sembunyi");
    btn.textContent = "Kirim jawaban"; btn.disabled = false;
  }
};
function tampil(d) {
  const nama = document.getElementById("nama").value.trim();
  const div = document.getElementById("divisi").value.trim();
  const tgl = new Date().toLocaleDateString("id-ID", {weekday: "long", day: "numeric", month: "long", year: "numeric"});
  const h = document.getElementById("hasil"); h.textContent = "";
  const el = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
  const judul = el("h2", null, "Skor Akhir Remedial"); h.appendChild(judul);
  if (nama || div) h.appendChild(el("p", "siapa", [nama, div].filter(Boolean).join(" · ")));
  const sk = el("div", "skor", String(d.skor)); sk.appendChild(el("small", null, " / 100")); h.appendChild(sk);
  h.appendChild(el("div", "status " + (d.lulus ? "lulus" : "belum"), d.lulus ? "Lulus" : "Belum lulus"));
  h.appendChild(el("p", "batas", "Batas lulus: " + d.batas));
  h.appendChild(el("p", "ket", d.benar + " dari " + d.total + " soal benar" + (d.tidak_tau ? " · " + d.tidak_tau + " dijawab Enggak tau" : "") + " · " + tgl));
  const rinci = el("div", "rinci");
  d.bagian.forEach(b => { const row = el("div"); row.append(el("span", null, b.nama), el("b", null, b.benar + " / " + b.total)); rinci.appendChild(row); });
  h.appendChild(rinci);
  const aksi = el("div", "aksi");
  const ulang = el("button", "tombol lain", "Ulangi kuis"); ulang.onclick = () => location.reload();
  aksi.appendChild(ulang); h.appendChild(aksi);
  document.getElementById("awal").classList.add("sembunyi");
  daftar.classList.add("sembunyi");
  document.getElementById("bilah").classList.add("sembunyi");
  h.classList.remove("sembunyi");
  window.scrollTo({top: 0, behavior: "smooth"});
}
</script>
</body></html>"""
