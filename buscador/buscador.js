/* Buscador de todo el sitio silvia-mov.github.io. Se carga desde cada página con
   <script src="https://silvia-mov.github.io/buscador/buscador.js" defer></script>
   El índice (buscador/indice.json) lo arma buscador/armar_indice.py. */
(function () {
  if (window.__buscadorSitio) return; window.__buscadorSitio = true;
  var URL_INDICE = "https://silvia-mov.github.io/buscador/indice.json";
  var indice = null, cargando = null;
  function norm(t) { return (t || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""); }
  function esc(t) { return t.replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function cargar() {
    if (indice) return Promise.resolve(indice);
    if (!cargando) cargando = fetch(URL_INDICE).then(function (r) { return r.json(); }).then(function (d) {
      indice = d.map(function (e) { e._t = norm(e.t + " " + e.s); e._x = norm(e.x); return e; }); return indice;
    });
    return cargando;
  }
  var st = document.createElement("style");
  st.textContent =
    ".boton-buscar{position:fixed;top:10px;z-index:50;font:600 13px/1 'Public Sans',system-ui,sans-serif;padding:8px 12px;border-radius:99px;border:1px solid var(--line,#ccc);background:var(--panel,#fff);color:var(--text,#222);cursor:pointer;box-shadow:0 1px 4px rgba(0,0,0,.12)}" +
    ".bs-fondo{position:fixed;inset:0;z-index:100;background:rgba(0,0,0,.35);display:none;align-items:flex-start;justify-content:center;padding:6vh 12px}" +
    ".bs-fondo.abierto{display:flex}" +
    ".bs-caja{width:100%;max-width:720px;max-height:86vh;display:flex;flex-direction:column;background:var(--bg,#fcf9f9);color:var(--text,#3a3536);border:1px solid var(--line,#e8dfe0);border-radius:14px;box-shadow:0 8px 30px rgba(0,0,0,.25);font-family:'Public Sans',system-ui,sans-serif}" +
    ".bs-arriba{display:flex;gap:8px;padding:14px;border-bottom:1px solid var(--line,#e8dfe0)}" +
    ".bs-arriba input{flex:1;font:16px 'Public Sans',system-ui,sans-serif;padding:10px 12px;border-radius:10px;border:1px solid var(--line,#ccc);background:var(--panel,#fff);color:inherit}" +
    ".bs-arriba button{font:600 14px 'Public Sans',system-ui,sans-serif;padding:8px 12px;border-radius:10px;border:1px solid var(--line,#ccc);background:var(--panel,#fff);color:inherit;cursor:pointer}" +
    ".bs-info{padding:8px 16px;font-size:13px;color:var(--text2,#6b6264)}" +
    ".bs-lista{overflow:auto;padding:0 8px 10px}" +
    ".bs-res{display:block;padding:10px 10px;border-radius:10px;text-decoration:none;color:inherit}" +
    ".bs-res:hover,.bs-res:focus{background:var(--panel,#f3ecec);outline:none}" +
    ".bs-res .bs-p{font-size:12px;color:#a4546b;font-weight:600}" +
    "[data-theme=dark] .bs-res .bs-p{color:#e0a3b0}" +
    ".bs-res .bs-t{font-weight:600;margin:2px 0}" +
    ".bs-res .bs-x{font-size:14px;line-height:1.45;color:var(--text2,#6b6264)}" +
    ".bs-res mark{background:#f2dde1;color:inherit;border-radius:3px;padding:0 1px}" +
    "[data-theme=dark] .bs-res mark{background:#5b3d45}" +
    "@media print{.boton-buscar,.bs-fondo{display:none!important}}" +
    "@media (max-width:700px){.boton-buscar{top:auto;bottom:14px;right:14px;left:auto!important;font-size:14px;padding:10px 14px}}";
  document.head.appendChild(st);

  var boton = document.createElement("button");
  boton.type = "button"; boton.className = "boton-buscar"; boton.textContent = "Buscar en el sitio";
  boton.title = "Buscar palabras o frases en todas las páginas (atajo: /)";
  var fondo = document.createElement("div"); fondo.className = "bs-fondo";
  fondo.innerHTML = '<div class="bs-caja" role="dialog" aria-label="Buscar en el sitio">' +
    '<div class="bs-arriba"><input type="search" placeholder="Escribí una palabra o una frase, por ejemplo: azúcar, Mercosur–UE, bienes de capital" aria-label="Buscar en el sitio"><button type="button">Cerrar</button></div>' +
    '<div class="bs-info">Busca en todas las páginas del sitio. Para una frase exacta, ponela entre comillas.</div>' +
    '<div class="bs-lista"></div></div>';
  var input = fondo.querySelector("input"), lista = fondo.querySelector(".bs-lista"), info = fondo.querySelector(".bs-info");

  function ubicar() {
    if (matchMedia("(max-width:700px)").matches) { boton.style.left = ""; return; }
    var ini = document.querySelector(".boton-inicio");
    boton.style.left = ini ? (ini.getBoundingClientRect().right + 8) + "px" : "12px";
    var aviso = document.querySelector(".aviso-top");
    if (aviso) { var px = Math.ceil(boton.getBoundingClientRect().right + 16) + "px"; aviso.style.setProperty("padding-left", px, "important"); aviso.style.setProperty("padding-right", px, "important"); }
  }
  function abrir() { fondo.classList.add("abierto"); input.focus(); input.select(); cargar(); }
  function cerrar() { fondo.classList.remove("abierto"); }
  boton.addEventListener("click", abrir);
  fondo.querySelector(".bs-arriba button").addEventListener("click", cerrar);
  fondo.addEventListener("click", function (e) { if (e.target === fondo) cerrar(); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") cerrar();
    var a = document.activeElement;
    if (e.key === "/" && !(a && (a.tagName === "INPUT" || a.tagName === "TEXTAREA" || a.isContentEditable))) { e.preventDefault(); abrir(); }
  });

  function terminos(q) {
    var frases = [], resto = q.replace(/"([^"]+)"|«([^»]+)»/g, function (_, a, b) { frases.push(norm(a || b).trim()); return " "; });
    var palabras = norm(resto).split(/[^a-z0-9ñ./-]+/).filter(function (w) { return w.length > 1; });
    return { frases: frases.filter(Boolean), palabras: palabras };
  }
  function fragmento(e, todos) {
    var x = e.x, nx = e._x, pos = -1;
    for (var i = 0; i < todos.length; i++) { var p = nx.indexOf(todos[i]); if (p >= 0 && (pos < 0 || p < pos)) pos = p; }
    var ini = Math.max(0, pos - 80), fin = Math.min(x.length, ini + 260);
    var t = (ini > 0 ? "… " : "") + x.slice(ini, fin) + (fin < x.length ? " …" : "");
    var h = esc(t), nh = norm(h);
    todos.slice().sort(function (a, b) { return b.length - a.length; }).forEach(function (w) {
      var out = "", k = 0, j;
      while ((j = nh.indexOf(w, k)) >= 0) { out += h.slice(k, j) + "\u0001" + h.slice(j, j + w.length) + "\u0002"; k = j + w.length; }
      h = out + h.slice(k); nh = norm(h);
    });
    return h.replace(/\u0001/g, "<mark>").replace(/\u0002/g, "</mark>");
  }
  function buscar() {
    var q = input.value.trim();
    if (q.length < 2) { lista.innerHTML = ""; info.textContent = "Busca en todas las páginas del sitio. Para una frase exacta, ponela entre comillas."; return; }
    cargar().then(function (d) {
      var tm = terminos(q), todos = tm.frases.concat(tm.palabras);
      if (!todos.length) return;
      var res = [];
      d.forEach(function (e) {
        var pts = 0;
        for (var i = 0; i < todos.length; i++) {
          var w = todos[i], enT = e._t.indexOf(w) >= 0, enX = e._x.indexOf(w) >= 0;
          if (!enT && !enX) return;
          pts += (enT ? 6 : 0) + (enX ? 1 + Math.min(4, e._x.split(w).length - 2) : 0);
        }
        res.push([pts, e]);
      });
      res.sort(function (a, b) { return b[0] - a[0]; });
      info.textContent = res.length ? (res.length + (res.length === 1 ? " resultado" : " resultados") + (res.length > 40 ? " (se muestran los 40 primeros)" : "")) : "No encontré resultados en las páginas del sitio. Probá con otra palabra.";
      lista.innerHTML = res.slice(0, 40).map(function (r) {
        var e = r[1];
        return '<a class="bs-res" href="' + esc(e.u) + '"><div class="bs-p">' + esc(e.p) + '</div><div class="bs-t">' + esc(e.t) + (e.s ? " · " + esc(e.s) : "") + '</div><div class="bs-x">' + fragmento(e, todos) + "</div></a>";
      }).join("");
    }).catch(function () { info.textContent = "No se pudo cargar el índice de búsqueda. Probá de nuevo en un rato."; });
  }
  var demora; input.addEventListener("input", function () { clearTimeout(demora); demora = setTimeout(buscar, 150); });
  lista.addEventListener("click", function (e) { var a = e.target.closest("a"); if (a && a.href.split("#")[0] === location.href.split("#")[0]) cerrar(); });

  function poner() { document.body.appendChild(boton); document.body.appendChild(fondo); ubicar(); setTimeout(ubicar, 300); }
  addEventListener("resize", ubicar);
  if (document.body) poner(); else document.addEventListener("DOMContentLoaded", poner);
})();
