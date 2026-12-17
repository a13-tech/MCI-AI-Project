"""Tes mesin cadangan Cakra (cadangan_hemat.py).

Jalankan dari folder utama repo:  python -m unittest tests.test_cadangan_hemat -v
Tidak butuh internet, kunci API, atau paket tambahan: tiap mesin diganti "mesin pura-pura" yang meniru
galat asli dari log Render 14 Des 2026. Analogi: latihan pemadam kebakaran pakai asap buatan, bukan api sungguhan.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cadangan_hemat as ch  # noqa: E402

GALAT_GROQ = "Groq menolak (413): {\"error\":{\"message\":\"Request too large for model `openai/gpt-oss-120b` ... Limit 8000\"}}"
GALAT_MISTRAL = "Mistral menolak (403): {\"object\":\"error\",\"message\":\"This model is not available in your subscription tier\",\"type\":\"tier_exceeded\"}"
GALAT_CF = "Cloudflare Workers AI menolak (413): {\"errors\":[{\"message\":\"AiError: Ai: The estimated number of input and maximum output tokens\"}]}"
GALAT_OLLAMA = ("MCI Node · Ollama · gemma3:4b menolak (500): {\"error\":{\"message\":\"mkdir /Users/x/.ollama/models: file exists: "
                "ensure path elements are traversable\"}}")
GALAT_KUOTA = "Groq menolak (429): rate limit reached, please try again"


def pesan_besar():
    """Mirip permintaan Cakra yang gagal: 12 giliran obrolan panjang + isi link panjang di pertanyaan terakhir."""
    riwayat = []
    for i in range(12):
        riwayat.append({"role": "user" if i % 2 == 0 else "assistant", "content": f"giliran {i} " + "x" * 3990})
    riwayat.append({"role": "user", "content": "ISI LINK: " + "y" * 30000 + "\n\nPERTANYAAN: apa kesimpulannya?"})
    return "INTI CAKRA " + "s" * 3000 + " AKHIR INSTRUKSI", riwayat


class MesinPuraPura:
    """Meniru perilaku 4 mesin cadangan pada 14 Des 2026, dengan batas ukuran yang mirip aslinya."""

    def __init__(self, mistral_ok_model="ministral-8b-latest", ollama_rusak=True, groq_penuh=False, cf_penuh=False):
        self.model = {"mistral": "mistral-small-latest"}
        self.mistral_ok_model = mistral_ok_model
        self.ollama_rusak = ollama_rusak
        self.groq_penuh = groq_penuh
        self.cf_penuh = cf_penuh
        self.panggilan = []

    def panggil(self, k, sistem, pesan, maks):
        n = ch.ukuran(sistem, pesan)
        self.panggilan.append((k, n, maks))
        if k == "groq":
            if self.groq_penuh:
                raise RuntimeError(GALAT_GROQ_KUOTA)
            if n + maks * 3 > 24000:   # kira-kira 8.000 token per menit
                raise RuntimeError(GALAT_GROQ)
            return "jawaban groq"
        if k == "mistral":
            if self.model["mistral"] != self.mistral_ok_model:
                raise RuntimeError(GALAT_MISTRAL)
            return "jawaban mistral " + self.model["mistral"]
        if k == "cloudflare":
            if self.cf_penuh:
                raise RuntimeError("Cloudflare Workers AI menolak (429): daily free allocation exceeded, quota")
            if n + maks * 3 > 72000:   # kira-kira 24.000 token
                raise RuntimeError(GALAT_CF)
            return "jawaban cloudflare"
        if ch.is_node(k):
            if self.ollama_rusak:
                raise RuntimeError(GALAT_OLLAMA)
            return "jawaban ollama"
        raise RuntimeError("mesin tidak dikenal")

    def ganti(self, k, model):
        self.model[k] = model


GALAT_GROQ_KUOTA = GALAT_KUOTA


class TesJenisGalat(unittest.TestCase):
    def test_galat_asli_14_des(self):
        self.assertEqual(ch.jenis_galat(GALAT_GROQ), "besar")
        self.assertEqual(ch.jenis_galat(GALAT_CF), "besar")
        self.assertEqual(ch.jenis_galat(GALAT_MISTRAL), "tier")
        self.assertEqual(ch.jenis_galat(GALAT_OLLAMA), "folder_ollama")

    def test_kuota_dan_lainnya(self):
        self.assertEqual(ch.jenis_galat(GALAT_KUOTA), "penuh")
        self.assertEqual(ch.jenis_galat("503 UNAVAILABLE overloaded"), "penuh")
        self.assertEqual(ch.jenis_galat("model 'qwen2.5:3b' not found, try pulling it first"), "model_hilang")
        self.assertEqual(ch.jenis_galat("jawaban kosong"), "lain")

    def test_413_bukan_kuota(self):
        # Dulu kata "Limit" di galat 413 Groq membuat Groq diistirahatkan 2 menit seolah kuota habis.
        self.assertNotEqual(ch.jenis_galat(GALAT_GROQ), "penuh")


class TesPerkecil(unittest.TestCase):
    def test_muat_di_batas_tiap_mesin(self):
        sistem, pesan = pesan_besar()
        for k in ("groq", "cloudflare", "mistral", "node", "spare_1"):
            batas = ch.profil_mesin(k)["char"]
            s2, p2 = ch.perkecil(sistem, pesan, batas)
            self.assertLessEqual(ch.ukuran(s2, p2), batas, k)

    def test_pertanyaan_terakhir_tetap_utuh_ujungnya(self):
        sistem, pesan = pesan_besar()
        s2, p2 = ch.perkecil(sistem, pesan, ch.PROFIL["groq"]["char"])
        self.assertTrue(p2[-1]["content"].endswith("apa kesimpulannya?"))
        self.assertEqual(p2[-1]["role"], "user")
        self.assertTrue(s2.startswith("INTI CAKRA"))
        self.assertTrue(s2.endswith("AKHIR INSTRUKSI"))

    def test_pesan_pertama_dari_pengguna(self):
        sistem, pesan = pesan_besar()
        _s, p2 = ch.perkecil(sistem, pesan, 60000)
        self.assertEqual(p2[0]["role"], "user")

    def test_prompt_kecil_tidak_diubah(self):
        pesan = [{"role": "user", "content": "halo"}, {"role": "assistant", "content": "hai"}, {"role": "user", "content": "apa kabar?"}]
        s2, p2 = ch.perkecil("kamu Cakra", pesan, 15000)
        self.assertEqual(s2, "kamu Cakra")
        self.assertEqual(p2, pesan)

    def test_potong_tengah(self):
        t = "A" * 100 + "B" * 10000 + "C" * 100
        p = ch.potong_tengah(t, 1000)
        self.assertLessEqual(len(p), 1000)
        self.assertTrue(p.startswith("A") and p.endswith("C"))


class TesAntrean(unittest.TestCase):
    def jalan(self, mesin, urut, sistem=None, pesan=None):
        gagal = []
        if sistem is None:
            sistem, pesan = pesan_besar()
        out, k = ch.jalan_antrean(
            urut, mesin.panggil, sistem, pesan, 3000,
            model_lain=lambda kk: ch.mistral_model_lain(mesin.model.get(kk, "")) if kk == "mistral" else [],
            ganti_model=mesin.ganti,
            saat_gagal=lambda kk, e, j: gagal.append((kk, j)))
        return out, k, gagal

    def test_kasus_14_des_sekarang_dijawab_groq(self):
        mesin = MesinPuraPura()
        out, k, gagal = self.jalan(mesin, ["groq", "mistral", "cloudflare", "node", "node_2"])
        self.assertEqual(k, "groq")
        self.assertEqual(out, "jawaban groq")
        self.assertEqual(gagal, [])

    def test_groq_kuota_habis_lanjut_mistral_dengan_model_pengganti(self):
        mesin = MesinPuraPura(groq_penuh=True)
        out, k, gagal = self.jalan(mesin, ["groq", "mistral", "cloudflare", "node"])
        self.assertEqual(k, "mistral")
        self.assertEqual(mesin.model["mistral"], "ministral-8b-latest")
        self.assertEqual(gagal, [("groq", "penuh")])

    def test_cloudflare_dijawab_setelah_dikecilkan(self):
        mesin = MesinPuraPura(groq_penuh=True, mistral_ok_model="tidak-ada")
        # profil Cloudflare sengaja dibesarkan supaya percobaan pertama ditolak 413, lalu dikecilkan
        profil = lambda kk: {"char": 200000, "keluar": 2000} if kk == "cloudflare" else ch.profil_mesin(kk)
        sistem, pesan = pesan_besar()
        pesan[-1]["content"] = "z" * 150000 + " pertanyaan?"
        out, k = ch.jalan_antrean(["groq", "mistral", "cloudflare"], mesin.panggil, sistem, pesan, 3000, profil=profil,
                                  model_lain=lambda kk: ch.mistral_model_lain(mesin.model["mistral"]) if kk == "mistral" else [],
                                  ganti_model=mesin.ganti)
        self.assertEqual(k, "cloudflare")
        cf = [p for p in mesin.panggilan if p[0] == "cloudflare"]
        self.assertGreaterEqual(len(cf), 2)   # ditolak sekali, lalu berhasil setelah dikecilkan

    def test_ollama_rusak_model_lain_di_laptop_sama_dilewati(self):
        mesin = MesinPuraPura(groq_penuh=True, mistral_ok_model="tidak-ada", cf_penuh=True)
        with self.assertRaises(RuntimeError) as ctx:
            ch.jalan_antrean(["groq", "mistral", "cloudflare", "node", "node_2", "node_3"], mesin.panggil, *pesan_besar(), 3000)
        self.assertIn("ensure path elements", str(ctx.exception))
        node = [p for p in mesin.panggilan if ch.is_node(p[0])]
        self.assertEqual([p[0] for p in node], ["node"])   # node_2 dan node_3 tidak dipanggil

    def test_ollama_sehat_jadi_cadangan_terakhir(self):
        mesin = MesinPuraPura(groq_penuh=True, mistral_ok_model="tidak-ada", ollama_rusak=False, cf_penuh=True)
        out, k = ch.jalan_antrean(["groq", "mistral", "cloudflare", "node"], mesin.panggil, *pesan_besar(), 3000)
        self.assertEqual(k, "node")
        ukuran_node = [p[1] for p in mesin.panggilan if p[0] == "node"][0]
        self.assertLessEqual(ukuran_node, ch.PROFIL["ollama"]["char"])

    def test_maks_token_mengikuti_profil(self):
        mesin = MesinPuraPura()
        self.jalan(mesin, ["groq"])
        self.assertLessEqual(mesin.panggilan[0][2], ch.PROFIL["groq"]["keluar"])

    def test_jawaban_kosong_pindah_mesin(self):
        urutan = []

        def panggil(k, s, p, m):
            urutan.append(k)
            return "" if k == "groq" else "ok"
        out, k = ch.jalan_antrean(["groq", "mistral"], panggil, "s", [{"role": "user", "content": "q"}], 1000)
        self.assertEqual((out, k), ("ok", "mistral"))

    def test_tanpa_mesin(self):
        with self.assertRaises(RuntimeError):
            ch.jalan_antrean([], lambda *a: "x", "s", [], 100)


class TesProfil(unittest.TestCase):
    def test_pengenalan(self):
        self.assertEqual(ch.profil_mesin("groq"), ch.PROFIL["groq"])
        self.assertEqual(ch.profil_mesin("spare_2", "Groq"), ch.PROFIL["groq"])
        self.assertEqual(ch.profil_mesin("node_3"), ch.PROFIL["ollama"])
        self.assertEqual(ch.profil_mesin("mistral_besar"), ch.PROFIL["mistral"])
        self.assertEqual(ch.profil_mesin("rt_xyz", "Router"), ch.PROFIL["lain"])

    def test_model_mistral_pengganti(self):
        L = ch.mistral_model_lain("mistral-small-latest")
        self.assertNotIn("mistral-small-latest", L)
        self.assertEqual(ch.mistral_model_lain("a", "a, b, b, c"), ["b", "c"])



class TesNodeMati(unittest.TestCase):
    def test_bawaan_node_tidak_dipakai(self):
        self.assertFalse(ch.node_dipakai(""))
        self.assertFalse(ch.node_dipakai(None))
        self.assertTrue(ch.node_dipakai("nyala"))
        self.assertTrue(ch.node_dipakai(" 1 "))

    def test_saring_node_membuang_ollama(self):
        urut = ["groq", "mistral", "cloudflare", "node", "node_2"]
        self.assertEqual(ch.saring_node(urut, False), ["groq", "mistral", "cloudflare"])
        self.assertEqual(ch.saring_node(urut, True), urut)

if __name__ == "__main__":
    unittest.main()
