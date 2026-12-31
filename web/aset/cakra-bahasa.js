/* Pilihan bahasa MCI Cakra (31 Des 2026): dimuat di <head> semua halaman Cakra.
   Urutan: ?lang=en|id di alamat, lalu pilihan pengguna (cookie), lalu tebakan awal. Tebakan awal: Indonesia untuk zona waktu atau browser berbahasa Indonesia/Melayu
   dan untuk mesin pencari; pengunjung lain mendapat bahasa Inggris. Cookie dipakai supaya server ikut menjawab dalam bahasa itu. */
(function () {
  "use strict";
  var V = "1", q = (location.search.match(/[?&]lang=(en|id)\b/) || [])[1], c = (document.cookie.match(/(?:^|; )cakra_bahasa=(en|id)/) || [])[1], b = q || c;
  if (!b) {
    var z = "", l = String(navigator.language || "");
    try { z = Intl.DateTimeFormat().resolvedOptions().timeZone || ""; } catch (e) {}
    b = /^Asia\/(Jakarta|Pontianak|Makassar|Ujung_Pandang|Jayapura)$/.test(z) || /^(id|in|ms|jv|su)\b/i.test(l) || /bot|crawl|spider|slurp/i.test(navigator.userAgent) ? "id" : "en";
  }
  function simpan(x) { document.cookie = "cakra_bahasa=" + x + "; path=/; max-age=31536000; SameSite=Lax" + (location.protocol === "https:" ? "; Secure" : ""); }
  if (b !== c) simpan(b);
  window.CK_EN = b === "en"; window.CK_SUARA = CK_EN ? "en-US" : "id-ID"; window.CK_T = function (x) { return x; };
  window.ckBahasa = function (x) {
    simpan(x === "en" ? "en" : "id"); var u = new URL(location.href); u.searchParams.delete("lang"); u.searchParams.delete("keluar");
    if (u.href === location.href) location.reload(); else { history.replaceState(null, "", u.href); location.reload(); }
  };
  document.addEventListener("click", function (e) {
    var t = e.target.closest && e.target.closest("[data-bahasa]"); if (!t) return; e.preventDefault(); ckBahasa(t.getAttribute("data-bahasa") || (CK_EN ? "id" : "en"));
  });
  function tombol() { document.querySelectorAll("[data-bahasa-label]").forEach(function (e) { e.textContent = e.getAttribute("data-bahasa-label") === "pendek" ? (CK_EN ? "ID" : "EN") : (CK_EN ? "Bahasa Indonesia" : "English"); }); }
  document.addEventListener("DOMContentLoaded", tombol);
  if (CK_EN) document.write('<script src="/aset/cakra-en.js?v=' + V + '"><\/script>');
})();
