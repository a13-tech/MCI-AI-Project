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
        for nama in cf.KUOTA:
            self.assertEqual(cf.tingkat_batas(nama, 0), 0, nama)
            self.assertGreater(cf.tingkat_batas(nama, 1), 0, nama)
            self.assertGreaterEqual(cf.tingkat_batas(nama, 2), cf.tingkat_batas(nama, 1), nama)

    def test_tingkat_di_luar_rentang_aman(self):
        self.assertEqual(cf.tingkat_batas("debat", -3), 0)
        self.assertEqual(cf.tingkat_batas("debat", 9), cf.KUOTA["debat"][2])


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
