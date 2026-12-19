"""Tes 11 fitur baru MCI Cakra (cakra_fitur.py).

Jalankan dari folder utama repo:  python -m unittest tests.test_cakra_fitur -v
Tidak butuh internet, kunci API, Flask, atau paket tambahan. Analogi: mencicipi masakan di dapur sebelum disajikan ke tamu.
"""
import os
import sys
import unittest
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cakra_fitur as cf  # noqa: E402


class TesKuota(unittest.TestCase):
    def test_fitur_boros_token_tidak_ada_di_gratis(self):
        for nama in cf.KUOTA_BULAN:
            self.assertEqual(cf.tingkat_batas(nama, "gratis"), 0, nama)
            self.assertEqual(cf.tingkat_batas(nama, 0), 0, nama)
            self.assertGreater(cf.tingkat_batas(nama, "plus"), 0, nama)
            self.assertGreaterEqual(cf.tingkat_batas(nama, "pro"), cf.tingkat_batas(nama, "plus"), nama)
            self.assertGreaterEqual(cf.tingkat_batas(nama, "startup"), cf.tingkat_batas(nama, "select"), nama)

    def test_tingkat_di_luar_rentang_aman(self):
        self.assertEqual(cf.tingkat_batas("debat", -3), 0)
        self.assertEqual(cf.tingkat_batas("debat", 9), cf.KUOTA_BULAN["debat"]["pro"])
        self.assertEqual(cf.tingkat_batas("debat", "ceo-palsu"), 0)

    def test_tetap_untung_walau_kuota_dihabiskan(self):
        e = cf.ekonomi()
        for t, x in e.items():
            self.assertGreaterEqual(x["margin_terburuk"], 55, t)     # biaya terburuk fitur baru <= 45% harga paket
            self.assertGreater(x["untung_wajar"], x["untung_maks_terburuk"], t)

    def test_biaya_per_pakai_masuk_akal(self):
        for n in cf.KUOTA_BULAN:
            self.assertTrue(200 <= cf.biaya_per_pakai(n) <= 2000, (n, cf.biaya_per_pakai(n)))


class TesEksporMd(unittest.TestCase):
    PESAN = [
        {"role": "user", "text": "Apa itu ESP32?"},
        {"role": "model", "text": "ESP32 adalah mikrokontroler WiFi [1][2].", "sumber": [
            {"judul": "Espressif", "url": "https://www.espressif.com/esp32"},
            {"judul": "Wiki [ESP32]", "url": "https://id.wikipedia.org/wiki/ESP32"}]},
        {"role": "user", "text": "Berapa tegangan pinnya?"},
        {"role": "model", "text": "3,3 V [1].", "sumber": [{"judul": "Espressif", "url": "https://www.espressif.com/esp32"},
                                                         {"judul": "Jahat", "url": "javascript:alert(1)"}]},
        {"role": "model", "galat": "Mesin sibuk", "text": "x"},
    ]

    def test_struktur_lengkap(self):
        md = cf.ekspor_md("Riset # ESP32", self.PESAN, waktu=datetime(2026, 12, 19, 19, 30, tzinfo=cf.WIB))
        self.assertTrue(md.startswith("---\njudul: \"Riset  ESP32\""))
        self.assertIn("diekspor: 2026-12-19 19:30 WIB", md)
        self.assertIn("## Pertanyaan 1\n\nApa itu ESP32?", md)
        self.assertIn("### Jawaban 2", md)
        self.assertIn("1. [Espressif](https://www.espressif.com/esp32)", md)
        self.assertIn("[Wiki (ESP32)](https://id.wikipedia.org/wiki/ESP32)", md)
        self.assertNotIn("javascript:", md)
        self.assertNotIn("Mesin sibuk", md)
        semua = md.split("## Semua sumber")[1]
        self.assertEqual(semua.count("espressif.com"), 1)   # sumber yang sama tidak diulang

    def test_satu_jawaban_tanpa_pertanyaan(self):
        md = cf.ekspor_md("", [{"role": "model", "text": "Isi saja"}])
        self.assertIn("# Riset MCI Cakra", md)
        self.assertIn("### Jawaban\n\nIsi saja", md)
        self.assertNotIn("## Semua sumber", md)


if __name__ == "__main__":
    unittest.main()


MESIN = [("zahravi", "7.5 Cipher", True), ("kairo", "7 Cipher", True), ("aether", "4.9 Vertex", True),
         ("vortex", "1 Genesis", True), ("helix", "1 Genesis Lite", True)]


class TesRouter(unittest.TestCase):
    def test_sapaan_ke_mesin_ringan(self):
        r = cf.router_pilih("halo, apa kabar?", MESIN)
        self.assertEqual(r["mesin"], "vortex")
        self.assertEqual(r["tingkat"], "sangat ringan")
        self.assertIn("1 Genesis", r["alasan"])

    def test_lampiran_ke_mesin_terkuat(self):
        r = cf.router_pilih("tolong baca ini", MESIN, lampiran=1)
        self.assertEqual(r["mesin"], "zahravi")
        self.assertIn("lampiran", r["alasan"])

    def test_soal_teknis_panjang_ke_terkuat(self):
        soal = "Bandingkan dan analisis rangkaian buck converter ini, lalu hitung efisiensinya. " * 12
        self.assertEqual(cf.router_pilih(soal, MESIN, jenis="rakit")["mesin"], "zahravi")

    def test_soal_sedang(self):
        r = cf.router_pilih("Kenapa langit berwarna biru dan bagaimana cara menjelaskannya ke anak SD dengan percobaan sederhana?", MESIN)
        self.assertIn(r["mesin"], ("kairo", "aether"))

    def test_mesin_tidak_siap_dialihkan_ke_yang_lebih_kuat(self):
        m = [(a, n, a != "vortex") for a, n, _ in MESIN]
        r = cf.router_pilih("halo", m)
        self.assertEqual(r["mesin"], "aether")
        self.assertIn("tidak siap", r["alasan"])

    def test_semua_mati(self):
        self.assertIsNone(cf.router_pilih("halo", [(a, n, False) for a, n, _ in MESIN]))

    def test_tidak_menyebut_nama_asli(self):
        r = cf.router_pilih("debug kode python ini: def f(x): return x;", MESIN, jenis="kode")
        self.assertNotRegex(r["alasan"].lower(), r"gemini|groq|mistral|cloudflare|llama")


class TesSnapshot(unittest.TestCase):
    def test_bahan_ambil_akhir_obrolan_dan_buang_rujukan(self):
        ob = [{"judul": "Baterai JD1", "waktu": "2026-12-18T10:00", "pesan": [
            {"role": "user", "text": "awal " + "a" * 5000},
            {"role": "model", "text": "jawaban awal " + "b" * 5000},
            {"role": "user", "text": "Jadi pakai 18650 3S?"},
            {"role": "model", "text": "Ya, 3S 18650 dengan BMS [1][2]."},
            {"role": "model", "galat": "sibuk", "text": "x"}]}]
        teks, n = cf.snapshot_bahan(ob, maks=2600)
        self.assertEqual(n, 1)
        self.assertIn("### Obrolan: Baterai JD1 (2026-12-18)", teks)
        self.assertIn("Jawab: Ya, 3S 18650 dengan BMS.", teks)
        self.assertNotIn("[1]", teks)
        self.assertLessEqual(len(teks), 2700)
        self.assertLess(teks.index("Jadi pakai 18650"), teks.index("Ya, 3S"))   # urutan asli tetap

    def test_bahan_kosong(self):
        self.assertEqual(cf.snapshot_bahan([]), ("", 0))
        self.assertEqual(cf.snapshot_bahan([{"judul": "x", "pesan": []}]), ("", 0))

    def test_banyak_obrolan_dibatasi(self):
        ob = [{"judul": f"O{i}", "pesan": [{"role": "user", "text": "t" * 3000}, {"role": "model", "text": "j" * 3000}]} for i in range(40)]
        teks, n = cf.snapshot_bahan(ob, maks=40000)
        self.assertLessEqual(len(teks), 40000 + 200)
        self.assertLessEqual(n, 30)

    def test_bersih(self):
        js = {"ringkasan": "Proyek di tahap uji.", "keputusan": ["Pakai ESP32", {"isi": "Baterai 3S", "dari": "Baterai JD1"}, {"isi": ""}],
              "kendala": "bukan daftar", "langkah": [{"isi": "Uji GPS", "prioritas": "mendesak"}], "pertanyaan_terbuka": ["Casing?", 3]}
        b = cf.snapshot_bersih(js)
        self.assertEqual([x["isi"] for x in b["keputusan"]], ["Pakai ESP32", "Baterai 3S"])
        self.assertEqual(b["kendala"], [])
        self.assertEqual(b["langkah"][0]["prioritas"], "sedang")
        self.assertEqual(b["pertanyaan_terbuka"], ["Casing?"])
        self.assertIsNone(cf.snapshot_bersih({"ringkasan": "", "keputusan": []}))
        self.assertIsNone(cf.snapshot_bersih("teks"))


class TesKepastian(unittest.TestCase):
    SUMBER = [{"judul": "espressif.com", "url": "https://vertexaisearch.cloud.google.com/grounding-api-redirect/abc"},
              {"judul": "Wikipedia", "url": "https://id.wikipedia.org/wiki/ESP32"},
              {"judul": "Docs Espressif", "url": "https://docs.espressif.com/x"}]

    def test_tiga_label(self):
        teks = ("## Ringkasan\n"
                "ESP32 memakai tegangan logika 3,3 volt pada semua pin GPIO.[1][2] "
                "Arus maksimal per pin sekitar 40 mA menurut lembar data.[1][2]\n"
                "- Pin GPIO6 sampai GPIO11 dipakai flash internal dan jangan disambung.[1][3]\n"
                "Modul ini sangat populer di kalangan pelajar Indonesia karena murah.\n"
                "Ibaratnya, ESP32 adalah otak kecil yang bisa berbicara lewat WiFi.\n"
                "| Pin | Fungsi |\n|---|---|\n| 6 | flash |\n"
                "```cpp\nvoid setup() { pinMode(2, OUTPUT); }\n```\n"
                "Mau aku buatkan contoh kodenya?")
        p = cf.peta_kepastian(teks, self.SUMBER)
        lb = [(k["label"], k["teks"][:20]) for k in p["klaim"]]
        self.assertEqual(lb[0][0], "kuat")            # espressif.com + wikipedia.org
        self.assertEqual(lb[1][0], "verifikasi")      # ada 'sekitar'
        self.assertEqual(lb[2][0], "verifikasi")      # [1]=espressif.com, [3]=docs.espressif.com -> situs sama
        self.assertEqual(lb[3][0], "asumsi")
        self.assertEqual(len(lb), 4)                  # perumpamaan, tabel, kode, dan pertanyaan dilewati
        self.assertEqual(p["jumlah"], {"kuat": 1, "verifikasi": 2, "asumsi": 1})
        self.assertNotIn("[1]", p["klaim"][0]["teks"])
        self.assertEqual(p["klaim"][0]["nama_label"], "Konsensus Kuat")

    def test_desimal_tidak_dipotong(self):
        p = cf.peta_kepastian("Tegangan baterai Li-ion penuh adalah 4.2 volt per sel menurut produsen.[1]", self.SUMBER)
        self.assertEqual(len(p["klaim"]), 1)
        self.assertIn("4.2 volt", p["klaim"][0]["teks"])

    def test_rujukan_di_luar_daftar_diabaikan(self):
        p = cf.peta_kepastian("Kalimat panjang yang merujuk sumber yang tidak ada di daftar.[9]", self.SUMBER)
        self.assertEqual(p["klaim"][0]["label"], "asumsi")

    def test_tanpa_sumber(self):
        p = cf.peta_kepastian("Kalimat panjang tanpa sumber apa pun di dalamnya ya.", [])
        self.assertIn("tidak membawa sumber", p["catatan"])


class TesBom(unittest.TestCase):
    def test_kenali_komponen(self):
        self.assertEqual(cf.daya_cari("ESP32 DevKit V4")["baku"], "ESP32 DevKit")
        self.assertEqual(cf.daya_cari("ESP32-CAM AI Thinker")["baku"], "ESP32-CAM")
        self.assertEqual(cf.daya_cari("Servo SG90")["baku"], "Servo mikro SG90")
        self.assertEqual(cf.daya_cari("LED merah 5mm")["baku"], "LED (dengan resistor)")
        self.assertEqual(cf.daya_cari("Resistor 220 ohm"), "pasif")
        self.assertEqual(cf.daya_cari("Baterai 18650"), "sumber")
        self.assertIsNone(cf.daya_cari("Komponen misterius XYZ"))

    def test_hitung_proyek_radar(self):
        items = [{"nama": "Arduino Nano", "jumlah": 1}, {"nama": "HC-SR04", "jumlah": 1}, {"nama": "Servo SG90", "jumlah": 1},
                 {"nama": "LED", "jumlah": 3}, {"nama": "Buzzer aktif", "jumlah": 1}, {"nama": "LCD 16x2 I2C", "jumlah": 1},
                 {"nama": "Resistor 220", "jumlah": 3}, {"nama": "Kabel jumper", "jumlah": 20}]
        h = cf.bom_hitung(items, jam=4)
        v5 = next(j for j in h["jalur"] if j["volt"] == 5.0)
        self.assertAlmostEqual(v5["tipikal"], 20 + 15 + 150 + 45 + 30 + 25, places=1)
        self.assertAlmostEqual(v5["puncak"], 50 + 30 + 700 + 60 + 35 + 35, places=1)
        self.assertEqual(h["adaptor"]["volt"], 5.0)
        self.assertEqual(h["adaptor"]["arus_saran"], 2)        # 0,91 A puncak x 1,25 / 0,85 = 1,34 A -> adaptor 2 A
        self.assertEqual([b["nama"] for b in h["baterai"]], ["Li-ion 1S (3,7 V)", "Li-ion 2S (7,4 V)"])
        self.assertGreater(h["baterai"][0]["mah"], 1000)
        self.assertIn("multimeter", h["peringatan"])

    def test_isi_manual_dan_tak_dikenal(self):
        h = cf.bom_hitung([{"nama": "Sensor ajaib", "jumlah": 2}, {"nama": "Modul X", "jumlah": 1, "ma": "120", "volt": "3,3"}])
        self.assertEqual(h["baris"][0]["jenis"], "tidak_dikenal")
        self.assertTrue(any("Sensor ajaib" in c for c in h["catatan"]))
        self.assertEqual(h["baris"][1]["total_tipikal"], 120)
        self.assertEqual(h["jalur"][0]["volt"], 3.3)

    def test_beban_12v_dan_peringatan(self):
        h = cf.bom_hitung([{"nama": "ESP32", "jumlah": 1}, {"nama": "Stepper NEMA 17", "jumlah": 2}, {"nama": "OLED", "jumlah": 1},
                           {"nama": "SIM800L", "jumlah": 1}])
        self.assertEqual(h["adaptor"]["volt"], 12.0)
        self.assertEqual([b["nama"] for b in h["baterai"]], ["Li-ion 3S (11,1 V)"])
        self.assertTrue(any("SIM800L" in c for c in h["catatan"]))
        self.assertTrue(any("catu terpisah" in c for c in h["catatan"]))

    def test_kosong(self):
        h = cf.bom_hitung([])
        self.assertIsNone(h["adaptor"])
        self.assertEqual(h["watt_puncak"], 0)

    def test_dari_tabel_markdown(self):
        teks = ("Berikut daftarnya:\n\n| No | Komponen | Jumlah | Harga |\n|---|---|---|---|\n| 1 | **ESP32 DevKit** | 1 pcs | Rp60.000 |\n"
                "| 2 | Sensor DHT22 | 2 | Rp35.000 |\n| | Total | | Rp95.000 |\n\nSelesai.")
        self.assertEqual(cf.bom_dari_md(teks), [{"nama": "ESP32 DevKit", "jumlah": 1}, {"nama": "Sensor DHT22", "jumlah": 2}])
        self.assertEqual(cf.bom_dari_md("tidak ada tabel"), [])


class TesCaturGaya(unittest.TestCase):
    def partai(self, uci):
        import catur as ct
        P = ct.Partai()
        for u in uci:
            P.main(ct.baca_langkah(u, P.pos))
        return P

    def test_skakmat_kilat(self):   # skakmat 4 langkah (scholar's mate)
        P = self.partai(["e2e4", "e7e5", "f1c4", "b8c6", "d1h5", "g8f6", "h5f7"])
        L = [dict(x, detik=1.0) for x in P.langkah]
        L[2]["acak"] = True
        g = cf.catur_gaya(L, "7.5 Cipher", "1 Genesis", *P.hasil())
        self.assertEqual(g["hasil"], "1-0")
        self.assertEqual(g["jumlah_langkah"], 4)
        self.assertEqual(g["putih"]["makan"], 1)
        self.assertEqual(g["putih"]["skak"], 1)
        self.assertEqual(g["putih"]["acak"], 1)
        self.assertIn("Sering Bingung", [s["judul"] for s in g["putih"]["sifat"]])
        self.assertIn("Kilat", [s["judul"] for s in g["hitam"]["sifat"]])
        self.assertTrue(any("Skakmat: 4. Qxf7#" in m for m in g["momen"]))
        self.assertIn("7.5 Cipher bermain sebagai", g["ringkasan"])
        self.assertIn("Putih menang (skakmat) setelah 4 langkah", g["ringkasan"])
        self.assertEqual(g["material"]["putih"], 39)
        self.assertEqual(g["material"]["hitam"], 38)

    def test_partai_acak_panjang(self):
        import random
        import catur as ct
        random.seed(7)
        P = ct.Partai(batas_langkah=120)
        while not P.hasil()[0]:
            P.main(ct.acak(P.pos))
        g = cf.catur_gaya(P.langkah, "A", "B", *P.hasil())
        for sisi in ("putih", "hitam"):
            self.assertTrue(1 <= len(g[sisi]["sifat"]) <= 3)
            self.assertTrue(g[sisi]["karakter"])
        self.assertTrue(g["fen_akhir"])

    def test_terlalu_pendek(self):
        self.assertIsNone(cf.catur_gaya([{"san": "e4"}]))
        self.assertIsNone(cf.catur_gaya(None))


class TesResepMcp(unittest.TestCase):
    def test_semua_resep_aman_dan_berisian(self):
        for r in cf.resep_mcp():
            self.assertTrue(r["isian"], r["id"])
            self.assertRegex(r["prompt"], r"[Jj]angan|[Hh]anya baca|[Hh]anya tampilkan", r["id"])   # resep hanya membaca / menyusun draf
        self.assertEqual(len({r["id"] for r in cf.resep_mcp()}), len(cf.RESEP_MCP))

    def test_tandai_server_tersambung(self):
        L = cf.resep_mcp([{"nama": "Repo kantor", "host": "api.githubcopilot.com"}])
        self.assertEqual([r["id"] for r in L[:2]], ["gh-issue", "gh-pr"])
        self.assertTrue(L[0]["tersambung"])
        self.assertFalse(L[-1]["tersambung"])
        self.assertFalse(any(r["tersambung"] for r in cf.resep_mcp([])))


class TesDebat(unittest.TestCase):
    SB = [{"judul": "BMKG", "url": "https://bmkg.go.id/x"}, {"judul": "Kemendikbud", "url": "https://kemdikbud.go.id/y"}]

    def test_prompt_pihak_berisi_fakta_dan_sumber(self):
        p = cf.debat_prompt_pihak("Sekolah 4 hari", "kontra", "- Fakta A [1]", self.SB)
        self.assertIn("tim KONTRA", p)
        self.assertIn("[2] Kemendikbud", p)
        self.assertIn("- Fakta A [1]", p)
        self.assertIn("jangan mengarang", p)

    def test_buang_rujukan_karangan(self):
        t, n = cf.debat_cek_rujukan("Argumen satu [1]. Argumen dua [7]. Argumen tiga [2][1].", 2)
        self.assertEqual(t, "Argumen satu [1]. Argumen dua . Argumen tiga [2][1].")
        self.assertEqual(n, 2)

    def test_md(self):
        md = cf.debat_md({"topik": "AI di kelas", "pro": "Bagus [1]", "kontra": "Buruk [2]", "penengah": "Tengah", "sumber": self.SB,
                          "nama_pro": "7 Cipher", "nama_kontra": "4.9 Vertex", "nama_penengah": "7.5 Cipher"})
        self.assertIn("## Pro (7 Cipher)", md)
        self.assertIn("2. [Kemendikbud](https://kemdikbud.go.id/y)", md)
        self.assertIn("## Penengah (7.5 Cipher)", md)

    def test_penengah_tidak_menyatakan_pemenang(self):
        self.assertIn("Jangan menyatakan pemenang", cf.debat_prompt_penengah("x", "a", "b", "P", "K"))


class TesCircuitGuard(unittest.TestCase):
    def jawaban(self, **ubah):
        js = {"papan": "esp32", "papan_nama": "ESP32 DevKit V4", "terbaca": "jelas", "catu": {"sumber": "USB", "tegangan": 5},
              "kantong": [{"nama": "Sensor", "komponen": [{"id": "hcsr04", "nama": "HC-SR04", "jumlah": 1, "pin": [
                  {"nama": "VCC", "jenis": "daya", "tegangan": "5"}, {"nama": "GND", "jenis": "gnd"},
                  {"nama": "TRIG", "jenis": "sinyal", "arah": "masuk", "level": 5}, {"nama": "ECHO", "jenis": "sinyal", "arah": "keluar", "level": 5}]}]}],
              "langkah": [{"sambungan": [{"dari": "PAPAN:5V", "ke": "hcsr04:VCC"}, {"dari": "PAPAN:GND", "ke": "hcsr04:GND"},
                                         {"dari": "PAPAN:GPIO5", "ke": "hcsr04:TRIG"}, {"dari": "PAPAN:GPIO18", "ke": "hcsr04:ECHO"}]}],
              "temuan": [{"tingkat": "peringatan", "kategori": "pin", "judul": "Kabel ECHO terlihat longgar", "yakin": "rendah"}],
              "tidak_terbaca": []}
        js.update(ubah)
        return js

    def test_echo_5v_ke_esp32_terdeteksi_aturan(self):
        resep, temuan, info = cf.guard_bersih(self.jawaban())
        h = cf.guard_periksa(resep, temuan, info)
        self.assertEqual(h["status"], "bahaya")
        self.assertTrue(h["aturan_jalan"])
        bahaya = [t for t in h["temuan"] if t["tingkat"] == "bahaya"]
        self.assertTrue(any("3,3V" in t["detail"] and t["asal"] == "aturan" for t in bahaya))
        self.assertEqual(h["temuan"][0]["tingkat"], "bahaya")
        self.assertTrue(any(t["judul"] == "Kabel ECHO terlihat longgar" for t in h["temuan"]))
        self.assertIn("bukan jaminan", h["penafian"])
        self.assertFalse(any("Kode Arduino" in t["detail"] for t in h["temuan"]))

    def test_tidak_pernah_bilang_aman(self):
        js = self.jawaban(kantong=[], langkah=[], temuan=[], papan="lain", terbaca="buram")
        h = cf.guard_periksa(*cf.guard_bersih(js))
        self.assertEqual(h["status"], "periksa")
        self.assertIn("belum berarti aman", h["judul"])
        self.assertFalse(h["aturan_jalan"])
        self.assertEqual(len(h["catatan"]), 2)

    def test_listrik_pln_dan_catu_tinggi(self):
        js = self.jawaban(catu={"sumber": "adaptor", "tegangan": 24})
        h = cf.guard_periksa(*cf.guard_bersih(js), catatan_pengguna="lampu 220V lewat relay")
        judul = [t["judul"] for t in h["temuan"] if t["tingkat"] == "bahaya"]
        self.assertIn("Menyentuh listrik PLN/220 V", judul)
        self.assertTrue(any("24 V" in j for j in judul))

    def test_jawaban_rusak(self):
        self.assertIsNone(cf.guard_bersih("bukan json"))
        resep, temuan, info = cf.guard_bersih({"papan": "ARDUINO??", "temuan": [{"tingkat": "kiamat", "judul": "x"}]})
        self.assertEqual(resep["papan"], "lain")
        self.assertEqual(temuan[0]["tingkat"], "peringatan")


class TesRekayasa(unittest.TestCase):
    LANDING = """<!doctype html><html><head><title>KopiKita - Kopi Nusantara</title>
      <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5/dist/css/bootstrap.min.css"><script src="/_next/static/app.js"></script></head>
      <body><header class="navbar navbar-expand-lg"><nav><a href="/">KopiKita</a><a href="/menu">Menu</a><a href="/kontak">Kontak</a></nav></header>
      <section class="hero"><h1>Kopi terbaik dari Aceh</h1><img src="a.jpg"><button>Pesan</button></section>
      <section id="features"><h2>Kenapa kami</h2><div class="col-md-4"><img src="1.jpg"></div><div class="col-md-4"><img src="2.jpg"></div><div class="col-md-4"><img src="3.jpg"></div></section>
      <section><h2>Harga paket</h2><ul><li>A</li><li>B</li></ul></section>
      <section><h2>Kontak</h2><form action="https://kopikita.id/kirim"><input type="email" name="email"><button>Kirim</button></form></section>
      <footer>© KopiKita</footer></body></html>"""

    def test_kerangka_landing(self):
        s = cf.rekayasa_struktur(self.LANDING, "https://kopikita.id")
        peran = [b["peran"] for b in s["bagian"]]
        self.assertEqual(peran, ["navigasi", "hero", "fitur", "harga", "kontak", "kaki"])
        self.assertEqual(s["bagian"][2]["img"], 3)
        self.assertIn("Bootstrap", s["teknologi"])
        self.assertIn("Next.js", s["teknologi"])
        self.assertEqual(s["tolak"], "")
        p = cf.rekayasa_prompt(s)
        self.assertNotIn("Aceh", p)          # teks isi halaman tidak dikirim ke mesin
        self.assertNotIn("KopiKita", p)
        self.assertIn("3 gambar", p)

    def test_tolak_halaman_masuk_dan_bayar(self):
        login = "<html><head><title>Masuk</title></head><body><form><input name='u'><input type='password' name='p'></form></body></html>"
        self.assertIn("kata sandi", cf.rekayasa_struktur(login)["tolak"])
        bayar = "<form><input autocomplete='cc-number'><input name='cvv'></form>"
        self.assertIn("kartu", cf.rekayasa_struktur(bayar)["tolak"])

    def test_tolak_url(self):
        self.assertTrue(cf.rekayasa_cek_url("https://www.klikbca.com/"))
        self.assertTrue(cf.rekayasa_cek_url("https://djponline.pajak.go.id/"))
        self.assertTrue(cf.rekayasa_cek_url("https://contoh.com/login"))
        self.assertTrue(cf.rekayasa_cek_url("https://accounts.google.com/x"))
        self.assertTrue(cf.rekayasa_cek_url("ftp://x"))
        self.assertEqual(cf.rekayasa_cek_url("https://kopikita.id/"), "")
        self.assertEqual(cf.rekayasa_cek_url("https://blog.contoh.com/artikel/belajar-css"), "")

    def test_bersih_html(self):
        h = ("```html\n<!doctype html><html><head><link rel='stylesheet' href='https://x.com/a.css'><script src='https://kopikita.id/a.js'></script>"
             "<style>@import url('https://fonts.googleapis.com/x'); .h{background:url(https://kopikita.id/b.jpg)}</style></head>"
             "<body><h1>KopiKita</h1><a href='https://kopikita.id/menu'>Menu</a><form action='https://kopikita.id/kirim'><input type='password'></form>"
             "<iframe src='https://evil.com'></iframe></body></html>\n```")
        b = cf.rekayasa_bersih_html(h, "kopikita.id")
        for buruk in ("kopikita", "KopiKita", "<script src", "<link", "@import", "password", "action=", "iframe", "https://"):
            self.assertNotIn(buruk, b)
        self.assertIn("Nama Situs", b)
        self.assertIn("Bukan salinan", b)
        self.assertEqual(cf.rekayasa_bersih_html("teks saja"), "")

    def test_bersih_tolak_dari_mesin(self):
        self.assertEqual(cf.rekayasa_bersih({"tolak": "Ini halaman bank"})["tolak"], "Ini halaman bank")
        self.assertIsNone(cf.rekayasa_bersih({"html": ""}))
