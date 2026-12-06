/* Papan & pemutar ulang Adu Catur MCI (dipakai web MCI HQ dan MCI Cakra). Tanpa pustaka luar. */
(function () {
  const BIDAK = { K: "♔", Q: "♕", R: "♖", B: "♗", N: "♘", P: "♙", k: "♚", q: "♛", r: "♜", b: "♝", n: "♞", p: "♟" };
  const NAMA = { K: "raja", Q: "ratu", R: "benteng", B: "gajah", N: "kuda", P: "pion" };
  const AWAL = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
  if (!document.getElementById("mci-catur-css")) {
    const st = document.createElement("style"); st.id = "mci-catur-css";
    st.textContent = `.mc-papan{display:grid;grid-template-columns:repeat(8,1fr);grid-template-rows:repeat(8,1fr);aspect-ratio:1;width:100%;max-width:520px;border-radius:10px;overflow:hidden;box-shadow:0 0 0 2px rgba(56,214,255,.35),0 10px 30px rgba(0,0,0,.35);user-select:none}
.mc-k{position:relative;display:grid;place-items:center;aspect-ratio:1;min-width:0;font-size:clamp(20px,5.4vw,46px);line-height:1}
.mc-k.mc-t{background:#EDE3CC}.mc-k.mc-g{background:#7C9CCB}.mc-k.akhir.mc-t{background:#BFE6F5}.mc-k.akhir.mc-g{background:#4FA6D3}
.mc-k .bp{color:#0B1830;text-shadow:0 1px 0 rgba(255,255,255,.55)}.mc-k .bp.mc-w{color:#fff;text-shadow:0 0 2px #000,0 1px 2px #000}
.mc-k .ko{position:absolute;font:600 10px/1 system-ui,sans-serif;opacity:.6}.mc-k .ko.r{left:3px;top:3px}.mc-k .ko.f{right:3px;bottom:2px}
.mc-k.mc-t .ko{color:#4A6894}.mc-k.mc-g .ko{color:#F3ECDC}
.mc-nav{display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-top:10px}
.mc-nav button{min-width:40px;min-height:36px;border-radius:9px;border:1px solid currentColor;background:transparent;color:inherit;font:inherit;cursor:pointer;opacity:.9}
.mc-daftar{display:flex;flex-wrap:wrap;gap:4px 10px;font:14px/1.6 ui-monospace,Menlo,monospace;max-height:220px;overflow:auto;padding:4px 0}
.mc-daftar span{cursor:pointer;border-radius:5px;padding:0 4px}.mc-daftar span.on{background:rgba(56,214,255,.25);outline:1px solid rgba(56,214,255,.6)}
.mc-daftar span.acak{text-decoration:underline dotted}.mc-daftar b{opacity:.55;font-weight:400}`;
    document.head.appendChild(st);
  }
  function kotak(n) { return (+n[1] - 1) * 8 + "abcdefgh".indexOf(n[0]); }
  function papanDari(fen) {
    const out = Array(64).fill("."); const baris = (fen || AWAL).split(" ")[0].split("/");
    baris.forEach((isi, r) => { let k = 0; for (const ch of isi) { if (/\d/.test(ch)) k += +ch; else { out[(7 - r) * 8 + k] = ch; k++; } } });
    return out;
  }
  function gambar(el, fen, opt = {}) {
    const p = papanDari(fen), akhir = opt.uci ? [kotak(opt.uci.slice(0, 2)), kotak(opt.uci.slice(2, 4))] : [];
    let h = "";
    for (let r = 7; r >= 0; r--) for (let k = 0; k < 8; k++) {
      const i = r * 8 + k, ch = p[i], terang = (r + k) % 2 === 1;
      const label = ch === "." ? "kosong" : (ch === ch.toUpperCase() ? "putih " : "hitam ") + NAMA[ch.toUpperCase()];
      h += `<div class="mc-k ${terang ? "mc-t" : "mc-g"}${akhir.includes(i) ? " akhir" : ""}" role="gridcell" aria-label="${"abcdefgh"[k]}${r + 1} ${label}">`
        + (k === 0 ? `<span class="ko r">${r + 1}</span>` : "") + (r === 0 ? `<span class="ko f">${"abcdefgh"[k]}</span>` : "")
        + (ch === "." ? "" : `<span class="bp ${ch === ch.toUpperCase() ? "mc-w" : "mc-b"}">${BIDAK[ch]}</span>`) + `</div>`;
    }
    el.classList.add("mc-papan"); el.setAttribute("role", "grid"); el.innerHTML = h;
  }
  /* Pemutar: langkah = [{uci, san, fen, acak}], posisi 0 = awal. */
  function pemutar(wadah, langkah, opt = {}) {
    let i = opt.ke == null ? langkah.length : opt.ke, timer = null;
    wadah.innerHTML = `<div class="mc-b"></div><div class="mc-nav"><button type="button" data-a="0" aria-label="Ke awal">⏮</button><button type="button" data-a="-1" aria-label="Langkah sebelumnya">◀</button>
      <button type="button" data-a="main" aria-label="Putar">▶︎ Putar</button><button type="button" data-a="1" aria-label="Langkah berikutnya">▶</button><button type="button" data-a="9" aria-label="Ke akhir">⏭</button>
      <span class="mc-info" style="opacity:.75;font-size:14px"></span></div><div class="mc-daftar" aria-label="Daftar langkah"></div>`;
    const b = wadah.querySelector(".mc-b"), info = wadah.querySelector(".mc-info"), daftar = wadah.querySelector(".mc-daftar");
    function tampil() {
      const x = langkah[i - 1];
      gambar(b, x ? x.fen : (opt.awal || AWAL), { uci: x && x.uci });
      info.textContent = i ? `Langkah ${Math.ceil(i / 2)}${i % 2 ? " putih" : " hitam"}: ${x.san}${x.acak ? " (acak, jawaban mesin tidak sah)" : ""}` : "Posisi awal";
      daftar.innerHTML = langkah.map((y, j) => (j % 2 === 0 ? `<b>${j / 2 + 1}.</b>` : "") + `<span data-j="${j + 1}" class="${j + 1 === i ? "on" : ""}${y.acak ? " acak" : ""}">${y.san}</span>`).join("");
      const on = daftar.querySelector(".on"); if (on && opt.gulir !== false) on.scrollIntoView({ block: "nearest" });
    }
    function ke(n) { i = Math.max(0, Math.min(langkah.length, n)); tampil(); }
    wadah.querySelector(".mc-nav").onclick = e => { const a = e.target.closest("button"); if (!a) return; const v = a.dataset.a;
      if (v === "main") { if (timer) { clearInterval(timer); timer = null; a.textContent = "▶︎ Putar"; return; } if (i >= langkah.length) i = 0; a.textContent = "⏸ Jeda";
        timer = setInterval(() => { if (i >= langkah.length) { clearInterval(timer); timer = null; a.textContent = "▶︎ Putar"; return; } ke(i + 1); }, 700); return; }
      ke(v === "0" ? 0 : v === "9" ? langkah.length : i + +v); };
    daftar.onclick = e => { const s = e.target.closest("[data-j]"); if (s) ke(+s.dataset.j); };
    tampil();
    return { perbarui(L) { const diAkhir = i === langkah.length; langkah = L; if (diAkhir) i = L.length; tampil(); }, ke, berhenti() { if (timer) clearInterval(timer); } };
  }
  window.MCICatur = { gambar, pemutar, AWAL };
})();
