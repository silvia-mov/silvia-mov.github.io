"""Arma buscador/indice.json con el texto visible de todas las páginas del sitio.

Uso: python buscador/armar_indice.py <carpeta con los repositorios> buscador/indice.json
Cada entrada es una sección de una página (título de la página, título de la sección, enlace con ancla y texto).
"""
import json, re, subprocess, sys
from pathlib import Path
from bs4 import BeautifulSoup

BASE = "https://silvia-mov.github.io/"
# (repositorio, carpeta publicada, proyecto que se muestra en el resultado)
SITIOS = [
    ("silvia-mov.github.io", "", "Página principal"),
    ("comercio-exterior-paraguay-acuerdos", "docs", "Comercio exterior por acuerdo"),
    ("nomenclaturas-y-correlaciones-del-mercosur", "docs", "Nomenclaturas y correlaciones"),
    ("textos-acuerdos-paraguay", "docs", "Textos de los acuerdos"),
    ("normativa-mercosur", "docs", "Normas MERCOSUR"),
    ("paraguay-exports-industrial-policy", "docs", "Políticas industriales y exportaciones"),
    ("productos-estrella-paraguay", "", "Productos estrella"),
]
SALTAR = {"prueba.html"}
MAX_TEXTO = 1200

def limpio(t):
    return re.sub(r"\s+", " ", t).strip()

def leer(repo_dir, rel):
    if repo_dir.name == "normativa-mercosur":  # se publica la rama main, no la de revisión
        return subprocess.run(["git", "-C", str(repo_dir), "show", f"origin/main:{rel}"],
                              capture_output=True, check=True).stdout.decode("utf-8")
    return (repo_dir / rel).read_text(encoding="utf-8")

def archivos(repo_dir, carpeta):
    if repo_dir.name == "normativa-mercosur":
        out = subprocess.run(["git", "-C", str(repo_dir), "ls-tree", "-r", "--name-only", "origin/main", carpeta],
                             capture_output=True, check=True, text=True).stdout.split()
        return [p for p in out if p.endswith(".html")]
    raiz = repo_dir / carpeta if carpeta else repo_dir
    return [str(p.relative_to(repo_dir)) for p in raiz.rglob("*.html")
            if "node_modules" not in p.parts and not any(x.startswith(".") for x in p.parts)]

def secciones(html):
    s = BeautifulSoup(html, "lxml")
    for t in s(["script", "style", "noscript", "svg", "template", "iframe", "footer"]):
        t.decompose()
    for t in s.select(".aviso-top, .boton-tema, .boton-inicio, .banderas"):
        t.decompose()
    titulo = limpio(s.title.get_text()) if s.title else ""
    h1 = s.find("h1")
    pagina = limpio(h1.get_text()) if h1 else titulo
    res, actual = [], {"seccion": pagina, "ancla": "", "texto": []}
    for el in (s.body or s).find_all(True):
        if el.name in ("h1", "h2", "h3"):
            if actual["texto"]:
                res.append(actual)
            ancla = el.get("id") or ""
            if not ancla:
                sec = el.find_parent(attrs={"id": True})
                ancla = sec["id"] if sec and sec.name not in ("body", "html") else ""
            actual = {"seccion": limpio(el.get_text()), "ancla": ancla, "texto": []}
        elif el.name in ("p", "li", "summary", "figcaption", "dd", "dt", "th", "blockquote"):
            if el.find(["p", "li"]):  # el texto lo toma el hijo
                continue
            t = limpio(el.get_text(" "))
            if len(t) > 2:
                actual["texto"].append(t)
    if actual["texto"]:
        res.append(actual)
    return pagina, res

def main(base, salida):
    base = Path(base)
    indice = []
    for repo, carpeta, proyecto in SITIOS:
        d = base / repo
        for rel in sorted(archivos(d, carpeta)):
            if Path(rel).name in SALTAR:
                continue
            sub = rel[len(carpeta) + 1:] if carpeta else rel
            url = BASE + ("" if repo == "silvia-mov.github.io" else repo + "/") + re.sub(r"(^|/)index\.html$", r"\1", sub)
            pagina, secs = secciones(leer(d, rel))
            for x in secs:
                texto = " ".join(x["texto"])
                if len(texto) > MAX_TEXTO:
                    texto = texto[:MAX_TEXTO].rsplit(" ", 1)[0] + " …"
                indice.append({"p": proyecto, "t": pagina, "s": x["seccion"] if x["seccion"] != pagina else "",
                               "u": url + ("#" + x["ancla"] if x["ancla"] else ""), "x": texto})
    Path(salida).write_text(json.dumps(indice, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(indice)} secciones, {Path(salida).stat().st_size // 1024} KB")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
