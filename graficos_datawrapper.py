"""Gráficos de Datawrapper de la página «Gráficos de comercio exterior» (graficos/index.html).

Uso: python graficos_datawrapper.py <carpeta docs/datos del repositorio comercio-exterior-paraguay-acuerdos>
Crea o actualiza cada gráfico (números en graficos/datawrapper_ids.json) y guarda los datos de cada uno en
graficos/datos/ (CSV y Excel). Necesita acceso a api.datawrapper.de con la clave configurada.
"""
import json
import os
import sys
from pathlib import Path

import gettext

import pandas as pd
import pycountry
import requests


# Desde el 26/12/2026 los Excel anuales de la DNIT tienen columnas limpias (PAIS_PROC_DESTINO, FOB_USD...).
# Esta función los lee con los nombres de antes, para que este programa siga igual. El país vuelve como «CO - COLOMBIA».
_DNIT_NUEVO = {"AÑO": "ANIO", "MEDIO TRANSPORTE": "MEDIO_TRANSPORTE", "UNIDAD MEDIDA ESTADISTICA": "UNIDAD_ESTADISTICA",
               "CANTIDAD ESTADISTICA": "CANTIDAD_ESTADISTICA", "KILO NETO": "KILO_NETO", "FOB DOLAR": "FOB_USD",
               "FLETE DOLAR": "FLETE_USD", "SEGURO DOLAR": "SEGURO_USD", "IMPONIBLE DOLAR": "IMPONIBLE_USD",
               "IMPONIBLE GS": "IMPONIBLE_GS", "DERECHO": "DERECHO_GS", "ISC": "ISC_GS", "SERVICIO": "SERVICIO_GS",
               "RENTA": "RENTA_GS", "IVA": "IVA_GS", "OTROS": "OTROS_GS", "PAIS ORIGEN": "PAIS_ORIGEN",
               "PAIS PROCEDENCIA/DESTINO": "PAIS_PROC_DESTINO", "DESC CAPITULO": "DESC_CAPITULO",
               "DESC PARTIDA": "DESC_PARTIDA", "DESC POSICION": "DESC_POSICION"}
_DNIT_VIEJO = {v: k for k, v in _DNIT_NUEVO.items()}


def leer_dnit_anual(ruta, sheet_name="Datos", usecols=None, **kw):
    import pandas as pd
    kw.setdefault("engine", "calamine")
    if sheet_name is None:
        return {k: v.rename(columns=_DNIT_VIEJO) for k, v in pd.read_excel(ruta, sheet_name=None, **kw).items()}
    cab = pd.read_excel(ruta, sheet_name=sheet_name, nrows=0, engine=kw["engine"]).columns
    if "PAIS_PROC_DESTINO" not in cab:          # archivo con el formato anterior
        return pd.read_excel(ruta, sheet_name=sheet_name, usecols=usecols, **kw)
    uc = None
    if usecols is not None:
        uc = []
        for c in usecols:
            n = _DNIT_NUEVO.get(c, c)
            uc += [n] + (["COD_" + n] if n in ("PAIS_ORIGEN", "PAIS_PROC_DESTINO") else [])
    kw.pop("keep_default_na", None); kw.pop("na_values", None)
    d = pd.read_excel(ruta, sheet_name=sheet_name, usecols=uc, keep_default_na=False, na_values=[""], **kw)
    for n in ("PAIS_ORIGEN", "PAIS_PROC_DESTINO"):
        if n in d and "COD_" + n in d:
            cod = d.pop("COD_" + n).fillna("").astype(str)
            d[n] = (cod + " - " + d[n].fillna("").astype(str)).where(cod != "", d[n])
    return d.rename(columns=_DNIT_VIEJO)

RAIZ = Path(__file__).resolve().parent
SALIDA = RAIZ / "graficos" / "datos"
IDS = RAIZ / "graficos" / "datawrapper_ids.json"
API = "https://api.datawrapper.de/v3"
H = {"Authorization": "Bearer " + os.environ.get("DATAWRAPPER_TOKEN", "proxy-injected")}
PUBLICAR = {"blocks": {"logo": {"enabled": False}, "embed": False, "download-pdf": False, "download-svg": False,
                       "get-the-data": True, "download-image": True}, "autoDarkMode": True}
FUENTE = {"source-name": "DNIT, despachos de exportación (cálculo propio)",
          "source-url": "https://silvia-mov.github.io/comercio-exterior-paraguay-acuerdos/", "byline": ""}


def guardar(df, nombre):
    SALIDA.mkdir(parents=True, exist_ok=True)
    df.to_csv(SALIDA / f"{nombre}.csv", index=False, encoding="utf-8-sig")
    df.to_excel(SALIDA / f"{nombre}.xlsx", index=False)


def grafico(clave, tipo, titulo, df, describe, visualize, notas="", extra=None):
    ids = json.loads(IDS.read_text()) if IDS.exists() else {}
    if clave not in ids:
        r = requests.post(f"{API}/charts", headers=H, json={"title": titulo, "type": tipo}, timeout=60)
        r.raise_for_status()
        ids[clave] = r.json()["id"]
        IDS.parent.mkdir(parents=True, exist_ok=True)
        IDS.write_text(json.dumps(ids, indent=1, ensure_ascii=False))
    cid = ids[clave]
    requests.put(f"{API}/charts/{cid}/data", headers={**H, "Content-Type": "text/csv"},
                 data=df.to_csv(index=False).encode("utf-8"), timeout=60).raise_for_status()
    meta = {"describe": {**FUENTE, **describe}, "annotate": {"notes": notas},
            "visualize": {"dark-mode-invert": True, "show-tooltips": True, **visualize}, "publish": PUBLICAR, **(extra or {})}
    requests.patch(f"{API}/charts/{cid}", headers=H, timeout=60,
                   json={"title": titulo, "type": tipo, "language": "es-AR", "metadata": meta}).raise_for_status()
    requests.post(f"{API}/charts/{cid}/publish", headers=H, timeout=120).raise_for_status()
    print(clave, f"https://datawrapper.dwcdn.net/{cid}/")
    return cid


ES = gettext.translation("iso3166-1", pycountry.LOCALES_DIR, languages=["es"])
CORTOS = {"KOR": "Corea del Sur", "PRK": "Corea del Norte", "RUS": "Rusia", "TWN": "Taiwán", "IRN": "Irán", "SYR": "Siria",
          "VNM": "Vietnam", "LAO": "Laos", "MDA": "Moldavia", "TZA": "Tanzania", "COD": "República Democrática del Congo", "CIV": "Costa de Marfil"}


def nombre_es(iso3):
    """Nombre del país en español, corto: «Bolivia, Estado plurinacional de» -> «Bolivia»."""
    if iso3 in CORTOS:
        return CORTOS[iso3]
    return ES.gettext(pycountry.countries.get(alpha_3=iso3).name).split(",")[0]


def numeros(d, cols):
    for c in cols:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d


def mapa(datos):
    d = pd.read_csv(Path(datos) / "exportaciones_por_pais.csv", keep_default_na=False, na_values=[""], encoding="utf-8-sig")
    anio = int(pd.read_csv(Path(datos) / "utilizacion_por_anio.csv", encoding="utf-8-sig").query("MESES == 12")["AÑO"].max())
    a = numeros(d[d["AÑO"] == anio].copy(), ["DNIT_EXPORTADO_USD", "DNIT_CON_ACUERDO_USD"])
    a = a[a["DNIT_EXPORTADO_USD"] >= 1e6]                                   # menos de USD 1 millón: sin color
    a["ISO3"] = [getattr(pycountry.countries.get(alpha_2=c), "alpha_3", None) for c in a["CODIGO_PAIS"]]
    a = a.dropna(subset=["ISO3"])
    w = pd.DataFrame({"ISO3": a["ISO3"], "Pais": a["ISO3"].map(nombre_es), "Exportado": (a["DNIT_EXPORTADO_USD"] / 1e6).round(1),
                      "ConAcuerdo": (a["DNIT_CON_ACUERDO_USD"] / 1e6).round(1),
                      "Pct": (100 * a["DNIT_CON_ACUERDO_USD"] / a["DNIT_EXPORTADO_USD"]).round(1)})
    guardar(w, "mapa_preferencias")
    fuera = w[~w["ISO3"].isin(["ARG", "BRA", "URY", "CHL", "BOL", "PER", "COL", "ECU", "VEN", "MEX"])]
    pct_fuera = 100 * fuera["ConAcuerdo"].sum() / fuera["Exportado"].sum()
    return grafico("mapa", "d3-maps-choropleth",
                   f"Fuera de América Latina, casi nada entra con preferencia: el {pct_fuera:.1f}% de lo que Paraguay vende allí".replace(".", ","),
                   w, {"intro": f"% de lo que Paraguay exportó a cada país en {anio} que entró pagando menos aranceles gracias a un acuerdo "
                                "comercial. Pasá el mouse o el dedo por un país para ver cuánto se le vendió."},
                   {"basemap": "world-2019", "map-key-attr": "DW_STATE_CODE",
                    "colorscale": {"enabled": True, "mode": "continuous", "interpolation": "equidistant", "stops": "equidistant",
                                   "stopCount": 4, "rangeMin": 0, "rangeMax": 100, "rangeCenter": "", "customStops": [],
                                   "colors": [{"color": "#f6f1f1", "position": 0}, {"color": "#d8a7b1", "position": 0.5},
                                              {"color": "#6e2f42", "position": 1}]},
                    "tooltip": {"enabled": True, "title": "{{ pais }}",
                                "body": "Exportó USD {{ FORMAT(exportado, \"0,0.[0]\") }} millones; con acuerdo, "
                                        "{{ FORMAT(pct, \"0.[0]\") }}%."},
                    "legends": {"color": {"enabled": True, "title": "% con acuerdo", "labels": "ranges", "position": "above", "size": 170}}},
                   "Países con exportaciones de al menos USD 1 millón; el resto, en gris. El país es el destino declarado en el despacho.",
                   extra={"axes": {"keys": "ISO3", "values": "Pct"}})


def flechas(datos):
    u = pd.read_csv(Path(datos) / "utilizacion_por_socio.csv", keep_default_na=False, na_values=[""], encoding="utf-8-sig")
    u = numeros(u, ["TASA_UTILIZACION_PCT", "DNIT_EXPORTADO_USD"])
    nom = {"ARGENTINA": "Argentina", "BRASIL": "Brasil", "URUGUAY": "Uruguay", "CHILE": "Chile", "BOLIVIA": "Bolivia",
           "PERU": "Perú", "COLOMBIA": "Colombia", "MEXICO": "México", "ISRAEL": "Israel"}
    w = u[u["PAIS"].isin(nom) & u["AÑO"].isin([2011, 2025])].pivot_table(index="PAIS", columns="AÑO", values="TASA_UTILIZACION_PCT")
    w = w.rename(index=nom).round(1).reset_index().rename(columns={"PAIS": "Socio", 2011: "2011", 2025: "2025"})
    w = w.sort_values("2025", ascending=False)
    guardar(w, "uso_por_socio_2011_2025")
    return grafico("flechas", "d3-arrow-plot",
                   "Desde 2011, el uso de los acuerdos subió con Bolivia, Chile, Perú y Uruguay, y bajó con Brasil y México", w,
                   {"intro": "% de lo exportado a cada socio que entró con preferencia arancelaria. La flecha va de 2011 a 2025.",
                    "number-format": "0.[0]", "number-append": "%"},
                   {"range-extent": "custom", "custom-range": ["0", "100"], "show-color-key": True, "range-value-labels": "both",
                    "label-first-range": True, "base-color": "#3c6e71", "thick": True, "sort-range": {"enabled": False}},
                   "Socios con acuerdo vigente y al menos USD 20 millones exportados en 2025.")


GRANOS = {"1201": "soja", "1005": "maíz", "1507": "aceite de soja", "2304": "harina de soja", "1208": "harina de soja", "1205": "colza"}


def sobre_la_mesa(datos):
    """Exportaciones a Argentina, Brasil y Uruguay sin usar el acuerdo, en productos con AEC mayor a 0, separando los granos
    y derivados de soja (que en su mayoría van a procesarse o a reembarcarse y no pagan arancel) del resto."""
    raiz = Path(datos).resolve().parent.parent
    sys.path.insert(0, str(raiz / "python"))
    from ahorro_arancelario import AEC, MERCOSUR, ncm, pais   # noqa: E402
    filas = []
    for a in range(2011, 2026):
        e = leer_dnit_anual(raiz / "salidas" / "dnit_anual" / f"DNIT_{a}_exportacion.xlsx", sheet_name="Datos", engine="calamine",
                          usecols=["SE_CUENTA", "PAIS ORIGEN", "PAIS PROCEDENCIA/DESTINO", "POSICION", "ACUERDO", "FOB DOLAR"])
        e = e[(e["SE_CUENTA"] == "SI") & pais(e["PAIS ORIGEN"]).eq("PARAGUAY") & pais(e["PAIS PROCEDENCIA/DESTINO"]).isin(MERCOSUR)].copy()
        aec = AEC[AEC["ANIO"] == min(a, AEC["ANIO"].max())].set_index("NCM")["AEC"]
        e["NCM"] = ncm(e["POSICION"])
        sin = ~e["ACUERDO"].astype(str).str.upper().isin(["SIN ACUERDO", "OMC", "NAN", ""])
        s = e[~sin & (e["NCM"].map(aec) > 0)]
        g = s["NCM"].str[:4].isin(GRANOS)
        filas.append({"AÑO": a, "TOTAL_AL_MERCOSUR_USD": e["FOB DOLAR"].sum(),
                      "SIN_ACUERDO_GRANOS_USD": s.loc[g, "FOB DOLAR"].sum(), "SIN_ACUERDO_OTROS_USD": s.loc[~g, "FOB DOLAR"].sum()})
    t = pd.DataFrame(filas)
    guardar(t, "mercosur_sin_acuerdo")
    w = pd.DataFrame({"Año": t["AÑO"].astype(str), "Soja, maíz y derivados": (t["SIN_ACUERDO_GRANOS_USD"] / 1e6).round(1),
                      "Otros productos": (t["SIN_ACUERDO_OTROS_USD"] / 1e6).round(1)})
    u = t.iloc[-1]
    otros_pct = 100 * u["SIN_ACUERDO_OTROS_USD"] / u["TOTAL_AL_MERCOSUR_USD"]
    return grafico("sobre_la_mesa", "stacked-column-chart",
                   f"Lo que va al MERCOSUR sin usar el acuerdo es sobre todo soja y maíz; lo que pudo pagar arancel de más es el "
                   f"{otros_pct:.0f}% de lo exportado".replace(".", ","), w,
                   {"intro": "Exportaciones a Argentina, Brasil y Uruguay que no usaron la preferencia del MERCOSUR, en productos que sí "
                             "pagan arancel a terceros (Arancel Externo Común mayor a 0), millones de USD FOB. Los granos y derivados de "
                             "soja en su mayoría van a procesarse o a reembarcarse en puertos de esos países, y así no pagan arancel aunque "
                             "no usen el acuerdo. En los <b>otros productos</b> (carne, arroz, trigo, agroquímicos, lácteos) es más "
                             "probable que el importador haya pagado arancel sin necesidad.", "number-format": "0,0"},
                   {"custom-colors": {"Soja, maíz y derivados": "#e3c3ca", "Otros productos": "#a4546b"}, "show-color-key": True,
                    "y-grid-format": "0,0", "tooltip-number-format": "0,0.[0]"},
                   "Años completos. Granos y derivados: partidas 1201, 1005, 1507, 2304, 1205 y 1208. El destino es el declarado en el "
                   "despacho; la DNIT no informa si el comprador pagó arancel.", extra={"data": {"transpose": True}})


def ahorro(datos):
    a = pd.read_csv(Path(datos) / "ahorro_arancelario.csv", encoding="utf-8-sig")
    a = a[a["AÑO"] <= 2025]
    w = pd.DataFrame({"Año": a["AÑO"].astype(str), "Ahorrado por usar un acuerdo": (a["AHORRO_ESTIMADO_USD"] / 1e6).round(1),
                      "Arancel pagado": (a["DERECHO_PAGADO_TOTAL_USD"] / 1e6).round(1)})
    guardar(w, "ahorro_arancelario_importaciones")
    u = a.iloc[-1]
    return grafico("ahorro", "grouped-column-chart",
                   f"Los acuerdos les ahorran a los importadores casi tanto como lo que pagan de arancel: USD {u['AHORRO_ESTIMADO_USD'] / 1e6:,.0f} "
                   f"millones contra {u['DERECHO_PAGADO_TOTAL_USD'] / 1e6:,.0f} en {int(u['AÑO'])}".replace(",", "."), w,
                   {"intro": "Importaciones de Paraguay, millones de USD. Ahorro estimado: lo importado con acuerdo multiplicado por la tasa "
                             "que pagó ese año el mismo producto importado sin acuerdo (o, si nadie lo importó sin acuerdo, por el Arancel "
                             "Externo Común).", "number-format": "0,0",
                    "source-name": "DNIT, despachos de importación (cálculo propio)"},
                   {"custom-colors": {"Ahorrado por usar un acuerdo": "#3c6e71", "Arancel pagado": "#e3c3ca"},
                    "show-color-key": True, "grouped-columns": True, "y-grid-format": "0,0", "tooltip-number-format": "0,0.[0]"},
                   "Años completos. El arancel pagado es el derecho de importación de todos los despachos definitivos. El ahorro es "
                   "una estimación: no incluye otros impuestos.", extra={"data": {"transpose": True}})


def concentracion(datos):
    """Curva acumulada: qué parte de lo exportado con acuerdo explican los primeros N productos (2011 y 2025)."""
    p = pd.read_csv(Path(datos) / "productos_4_digitos.csv", dtype={"PRODUCTO": str}, keep_default_na=False, na_values=[""],
                    encoding="utf-8-sig")
    col = {}
    resumen = {}
    for a in (2011, 2025):
        e = p[(p["OPERACION"] == "EXPORTACION") & (p["AÑO"] == a) & (p["CON_ACUERDO_USD"] > 0)].sort_values("CON_ACUERDO_USD", ascending=False)
        acum = (100 * e["CON_ACUERDO_USD"].cumsum() / e["CON_ACUERDO_USD"].sum()).round(1).tolist()
        col[str(a)] = acum
        resumen[a] = (len(e), acum[4], acum[9])
    n = 40
    w = pd.DataFrame({"Productos": range(1, n + 1), **{k: v[:n] for k, v in col.items()}})
    guardar(w, "concentracion_productos")
    n25, c5, c10 = resumen[2025]
    return grafico("concentracion", "d3-lines",
                   f"De {n25} productos exportados con acuerdo en 2025, los 5 primeros son el {c5:.0f}% del valor y los 10 primeros, el {c10:.0f}%",
                   w, {"intro": "% acumulado de lo exportado con acuerdo, sumando los productos de mayor a menor (partidas de 4 dígitos de la "
                                f"NCM). En 2011 eran {resumen[2011][0]} productos y los 5 primeros sumaban el {resumen[2011][1]:.0f}%. "
                                "Pasá el mouse para ver cuánto suman los primeros N.", "number-format": "0.[0]"},
                   {"custom-colors": {"2011": "#e3c3ca", "2025": "#a4546b"},
                    "lines": {"2011": {"width": "style1"}, "2025": {"width": "style1"}},
                    "labeling": "right", "label-colors": True, "custom-range-y": ["0", "100"], "y-grid-format": "0%",
                    "tooltip-number-format": "0.[0]%", "interpolation": "linear", "x-grid": "on", "x-tick-format": "0"},
                   "Los 5 primeros en 2025: soja en grano, harina y pellets de soja, aceite de soja, maíz y cables eléctricos. "
                   "Eje horizontal: cantidad de productos (los primeros 40).")


def tabla_productos(datos):
    """Tabla con buscador: cada producto exportado con acuerdo, cuánto se exportó en 2025 y qué parte usó un acuerdo."""
    p = pd.read_csv(Path(datos) / "productos_4_digitos.csv", dtype={"PRODUCTO": str}, keep_default_na=False, na_values=[""],
                    encoding="utf-8-sig")
    e = p[p["OPERACION"] == "EXPORTACION"]
    a25 = e[e["AÑO"] == 2025].set_index("PRODUCTO")
    a11 = e[e["AÑO"] == 2011].set_index("PRODUCTO")
    a25 = a25[a25["TOTAL_USD"] >= 1e5]
    corto = a25["NOMBRE_CORTO"].fillna("").str.strip()
    nombre = corto.where(corto != "", a25["DESCRIPCION"].fillna("").str.split(r"[,;.]").str[0].str.strip().str.capitalize())
    w = pd.DataFrame({"Partida": a25.index, "Producto": nombre.str.slice(0, 60).values,
                      "Exportado 2025 (mill. USD)": (a25["TOTAL_USD"] / 1e6).round(2).values,
                      "Con acuerdo 2025 (%)": a25["CON_ACUERDO_PCT"].round(1).values,
                      "Con acuerdo 2011 (%)": a11["CON_ACUERDO_PCT"].reindex(a25.index).round(1).values,
                      "Acuerdo más usado": a25["ACUERDO_PRINCIPAL"].replace("", "—").values})
    w = w.sort_values("Exportado 2025 (mill. USD)", ascending=False)
    guardar(w, "tabla_productos_2025")
    return grafico("tabla_productos", "tables", "Buscá un producto: cuánto se exportó en 2025 y qué parte usó un acuerdo", w,
                   {"intro": "Productos exportados por Paraguay en 2025 (partidas de 4 dígitos de la NCM, desde USD 100.000). Escribí el "
                             "nombre o el código en el buscador. Ordená tocando el título de una columna.", "number-format": "0,0.[00]"},
                   {"searchable": True, "perPage": 10, "pagination": {"enabled": True, "position": "bottom"}, "sortTable": True,
                    "sortBy": "Exportado 2025 (mill. USD)", "sortDirection": "desc", "striped": False, "markdown": False,
                    "heatmap": {"enabled": True, "mode": "continuous", "stops": "equidistant", "stopCount": 5,
                                "colors": [{"color": "#f6f1f1", "position": 0}, {"color": "#8fb8ba", "position": 0.6}, {"color": "#284b63", "position": 1}],
                                "rangeMin": "0", "rangeMax": "100", "hideValues": False},
                    "columns": {"Con acuerdo 2025 (%)": {"heatmap": {"enabled": True}, "format": "0.[0]"},
                                "Con acuerdo 2011 (%)": {"heatmap": {"enabled": True}, "format": "0.[0]"},
                                "Exportado 2025 (mill. USD)": {"format": "0,0.[00]", "heatmap": {"enabled": False}},
                                "Partida": {"heatmap": {"enabled": False}}, "Producto": {"heatmap": {"enabled": False}},
                                "Acuerdo más usado": {"heatmap": {"enabled": False}}}},
                   "Sin dato en 2011: el producto no se exportó ese año o cambió de código.",
                   extra={"data": {"column-format": {"Partida": {"type": "text", "ignore": False}}}})


def precio_cantidad(datos):
    """Índices 2011 = 100 del valor exportado, las toneladas y el precio promedio por tonelada."""
    p = pd.read_csv(Path(datos) / "productos_4_digitos.csv", dtype={"PRODUCTO": str}, keep_default_na=False, na_values=[""],
                    encoding="utf-8-sig")
    e = p[p["OPERACION"] == "EXPORTACION"]
    t = e.groupby("AÑO").agg(USD=("TOTAL_USD", "sum"), KG=("PESO_NETO_KG", "sum"), MESES=("MESES", "max"))
    t = t[t["MESES"] == 12]
    t["USD_TON"] = t["USD"] / (t["KG"] / 1000)
    b = t.iloc[0]
    w = pd.DataFrame({"Año": t.index.astype(str), "Valor en dólares": (100 * t["USD"] / b["USD"]).round(1).values,
                      "Toneladas": (100 * t["KG"] / b["KG"]).round(1).values,
                      "Precio por tonelada": (100 * t["USD_TON"] / b["USD_TON"]).round(1).values})
    guardar(t.reset_index().assign(VALOR_MILL_USD=lambda d: (d["USD"] / 1e6).round(1), MILES_TON=lambda d: (d["KG"] / 1e6).round(0),
                                   USD_POR_TON=lambda d: d["USD_TON"].round(1))[["AÑO", "VALOR_MILL_USD", "MILES_TON", "USD_POR_TON"]],
            "precio_cantidad")
    u = w.iloc[-1]
    return grafico("precio_cantidad", "d3-lines",
                   f"Paraguay vende {u['Valor en dólares'] - 100:.0f}% más que en {t.index[0]}, sobre todo porque vende más toneladas "
                   f"({u['Toneladas'] - 100:.0f}% más) y no tanto porque vende más caro ({u['Precio por tonelada'] - 100:.0f}% más)", w,
                   {"intro": f"Exportaciones de Paraguay, índice {t.index[0]} = 100. El valor en dólares es las toneladas por el precio "
                             "promedio de cada tonelada. Pasá el mouse para ver cada año.", "number-format": "0.[0]"},
                   {"custom-colors": {"Valor en dólares": "#a4546b", "Toneladas": "#3c6e71", "Precio por tonelada": "#e3c3ca"},
                    "lines": {"Valor en dólares": {"width": "style1"}, "Toneladas": {"width": "style1"},
                              "Precio por tonelada": {"width": "style1"}},
                    "labeling": "right", "label-colors": True, "label-margin": 140, "y-grid-format": "0", "tooltip-number-format": "0.[0]",
                    "x-tick-format": "YYYY", "tooltip-x-format": "YYYY", "interpolation": "linear", "baseline-value": 100},
                   "Años completos. En 2022 la sequía bajó las toneladas, pero los precios altos de la soja sostuvieron el valor. "
                   "El precio por tonelada es un promedio de todos los productos: sube también si se venden más productos caros.")


SECCIONES = [(1, 5, "Animales y carne"), (6, 14, "Productos vegetales"), (15, 15, "Grasas y aceites"), (16, 24, "Alimentos, bebidas y tabaco"),
             (25, 27, "Minerales y combustibles"), (28, 38, "Químicos"), (39, 40, "Plástico y caucho"), (41, 43, "Cueros"),
             (44, 46, "Madera"), (47, 49, "Papel"), (50, 63, "Textiles y prendas"), (64, 67, "Calzado"), (68, 70, "Piedra, vidrio y cerámica"),
             (71, 71, "Piedras y metales preciosos"), (72, 83, "Metales"), (84, 85, "Máquinas y aparatos eléctricos"), (86, 89, "Vehículos"),
             (90, 92, "Instrumentos"), (93, 93, "Armas"), (94, 96, "Muebles y otros"), (97, 97, "Arte")]
SOCIOS5 = [("Chile", "chile", "ace35", "CHILE"), ("Bolivia", "bolivia", "ace36", "BOLIVIA"), ("Perú", "peru", "ace58", "PERU"),
           ("Ecuador", "ecuador", "ace59", "ECUADOR"), ("Colombia", "colombia", "ace72", "COLOMBIA")]
TEXTOS = Path(__file__).resolve().parent.parent / "textos-acuerdos-paraguay"


def seccion(cap):
    return next(n for a, b, n in SECCIONES if a <= cap <= b)


def aranceles_por_sector(datos):
    raiz = Path(datos).resolve().parent.parent
    filas = {}
    for nombre, arch, carpeta, _ in SOCIOS5:
        t = pd.read_csv(TEXTOS / "docs" / carpeta / "tablas" / f"aranceles_{arch}_omc.csv", encoding="utf-8-sig", dtype={"SA_6_DIGITOS": str})
        col = [c for c in t.columns if c.startswith("NMF")][0]
        t["NMF"] = pd.to_numeric(t[col], errors="coerce")
        t["SEC"] = t["SA_6_DIGITOS"].str[:2].astype(int).map(seccion)
        filas[nombre] = t.groupby("SEC")["NMF"].mean()
    w = pd.DataFrame(filas)
    x = pd.concat([leer_dnit_anual(raiz / "salidas" / "dnit_anual" / f"DNIT_{a}_exportacion.xlsx", sheet_name="Datos", engine="calamine",
                                 usecols=["SE_CUENTA", "PAIS ORIGEN", "PAIS PROCEDENCIA/DESTINO", "POSICION", "FOB DOLAR"]) for a in (2023, 2024, 2025)])
    x = x[(x["SE_CUENTA"] == "SI") & x["PAIS ORIGEN"].isin(["PARAGUAY", "PY - PARAGUAY"])
          & x["PAIS PROCEDENCIA/DESTINO"].str.replace(r"^[A-Z]{2} - ", "", regex=True).isin([c for *_, c in SOCIOS5])]
    x["SEC"] = x["POSICION"].str[:2].astype(int).map(seccion)
    vende = x.groupby("SEC")["FOB DOLAR"].sum() / 3 / 1e6
    orden = [n for *_, n in SECCIONES]
    w = w.reindex(orden).round(1)
    w.insert(0, "Paraguay les vende (mill. USD por año)", vende.reindex(orden).fillna(0).round(1))
    w = w.reset_index().rename(columns={"SEC": "Sector", "index": "Sector"})
    guardar(w, "aranceles_por_sector")
    top = w.sort_values("Paraguay les vende (mill. USD por año)", ascending=False).iloc[0]
    tasas = top[[n for n, *_ in SOCIOS5]].astype(float)
    titulo = (f"En {top['Sector'].lower()}, lo que más les vende Paraguay, el arancel para quien no tiene acuerdo va de "
              f"{tasas.min():.0f}% en {tasas.idxmin()} a {tasas.max():.0f}% en {tasas.idxmax()}")
    return grafico("aranceles_sector", "tables", titulo, w,
                   {"intro": "Arancel general (NMF) promedio que cobra cada socio a los países sin acuerdo, por sector, y cuánto le vende "
                             "Paraguay a esos cinco socios por año (promedio 2023–2025). Con los acuerdos, Paraguay entra con 0% en casi "
                             "todo: cuanto más oscura la celda, más vale la preferencia.", "number-format": "0.[0]",
                    "source-name": "OMC (arancel NMF aplicado 2026) y DNIT (exportaciones 2023–2025), cálculo propio",
                    "source-url": "https://silvia-mov.github.io/textos-acuerdos-paraguay/"},
                   {"searchable": False, "perPage": 25, "sortTable": True, "sortBy": "Paraguay les vende (mill. USD por año)",
                    "sortDirection": "desc", "markdown": False,
                    "heatmap": {"enabled": True, "mode": "continuous", "stops": "equidistant", "stopCount": 5,
                                "colors": [{"color": "#f6f1f1", "position": 0}, {"color": "#d8a7b1", "position": 0.5},
                                           {"color": "#6e2f42", "position": 1}],
                                "rangeMin": "0", "rangeMax": "30", "hideValues": False},
                    "columns": {**{n: {"heatmap": {"enabled": True}, "format": "0.[0]", "append": "%"} for n, *_ in SOCIOS5},
                                "Paraguay les vende (mill. USD por año)": {"heatmap": {"enabled": False}, "format": "0,0.[0]",
                                                                          "showAsBar": True, "barColor": "#3c6e71", "barColorNegative": False},
                                "Sector": {"heatmap": {"enabled": False}}}},
                   "Promedio simple de las subpartidas de 6 dígitos de cada sector. En Ecuador, los aranceles específicos (por kilo o por "
                   "par) están convertidos a porcentaje por la OMC y pueden pasar de 100%.")


def competidores(datos):
    sys.path.insert(0, str(TEXTOS / "python"))
    import aranceles as A   # noqa: E402
    mostrar = ["Unión Europea", "Estados Unidos", "China", "México", "Reino Unido", "EFTA", "Corea del Sur", "Japón", "Canadá", "India"]
    filas = []
    for nombre, arch, carpeta, _ in [s for s in SOCIOS5 if s[0] in ("Chile", "Colombia", "Ecuador")]:
        t = pd.read_csv(TEXTOS / "docs" / carpeta / "tablas" / f"aranceles_{arch}_omc.csv", encoding="utf-8-sig")
        col = [c for c in t.columns if c.startswith("NMF")][0]
        nmf = pd.to_numeric(t[col], errors="coerce").mean()
        d = pd.read_csv(TEXTOS / "python" / "datos" / "omc" / f"{arch}_preferenciales.csv").drop_duplicates("duty_scheme_name")
        pref = {A.nombre_es(n, nombre): v for n, v in zip(d["duty_scheme_name"], d["simple_average"])}
        fila = {"Mercado": nombre, "Sin acuerdo (arancel general)": round(nmf, 1)}
        fila.update({k: round(pref[k], 2) for k in mostrar if k in pref})
        filas.append(fila)
    w = pd.DataFrame(filas).set_index("Mercado").T
    w = w.reindex(["Sin acuerdo (arancel general)"] + [k for k in mostrar if k in w.index])
    w.index.name = "Quién paga"
    w = w.reset_index()
    guardar(w, "competidores_con_preferencia")
    cols = [c for c in w.columns if c != "Quién paga"]
    return grafico("competidores", "tables",
                   "Paraguay no entra solo: la Unión Europea, Estados Unidos, China o México también pagan casi 0% en Chile, Colombia y Ecuador",
                   w, {"intro": "Arancel promedio que paga cada país gracias a sus propios acuerdos con Chile, Colombia y Ecuador, frente al "
                                "arancel general que paga quien no tiene acuerdo (primera fila). Paraguay, con sus acuerdos de la ALADI, entra "
                                "con 0% en casi todo: su ventaja es frente a los que pagan el arancel general, no frente a estos.",
                                "number-format": "0.[00]", "source-name": "OMC, Tariff & Trade Data, indicadores de aranceles preferenciales (2026)",
                                "source-url": "https://silvia-mov.github.io/textos-acuerdos-paraguay/"},
                   {"searchable": False, "perPage": 20, "sortTable": False, "markdown": False,
                    "heatmap": {"enabled": True, "mode": "continuous", "stops": "equidistant", "stopCount": 5,
                                "colors": [{"color": "#f6f1f1", "position": 0}, {"color": "#d8a7b1", "position": 0.5},
                                           {"color": "#6e2f42", "position": 1}], "rangeMin": "0", "rangeMax": "14", "hideValues": False},
                    "columns": {**{c: {"heatmap": {"enabled": True}, "format": "0.[00]", "append": "%"} for c in cols},
                                "Quién paga": {"heatmap": {"enabled": False}}}},
                   "Promedios simples. Celda vacía: la OMC no registra un acuerdo de ese país con ese mercado (la base no incluye los "
                   "acuerdos del MERCOSUR ni todos los acuerdos de cada país).")


DNIT = Path(os.environ.get("DNIT_ANUAL", "/home/user/dnit-datos-anuales/datos"))
SOCIOS_ARANCEL = [("CHILE", "Chile", "chile", "ace35"), ("BOLIVIA", "Bolivia", "bolivia", "ace36"), ("PERU", "Perú", "peru", "ace58"),
                  ("ECUADOR", "Ecuador", "ecuador", "ace59"), ("COLOMBIA", "Colombia", "colombia", "ace72")]


def exportaciones_dnit(anios, cols=("AÑO", "SE_CUENTA", "PAIS ORIGEN", "PAIS PROCEDENCIA/DESTINO", "POSICION", "ACUERDO", "FOB DOLAR")):
    x = pd.concat([leer_dnit_anual(DNIT / f"DNIT_{a}_exportacion.xlsx", usecols=list(cols), engine="calamine") for a in anios])
    x = x[(x["SE_CUENTA"] == "SI") & x["PAIS ORIGEN"].isin(["PARAGUAY", "PY - PARAGUAY"])].copy()   # solo mercadería paraguaya
    x["PAIS"] = x["PAIS PROCEDENCIA/DESTINO"].str.replace(r"^[A-Z]{2} - ", "", regex=True)
    x["SA6"] = x["POSICION"].str.replace(".", "", regex=False).str[:6]
    return x


def arancel_ponderado(datos):
    """Índice de restricción arancelaria (TTRI simplificado, Fugazza y Nicita 2011; Porto 2023, sección 3.3): arancel NMF de cada
    socio ponderado por lo que le vende Paraguay, y cuánto de ese arancel se evitó usando el acuerdo."""
    x = exportaciones_dnit((2023, 2024, 2025))
    x["CON"] = x["ACUERDO"].ne("SIN ACUERDO")
    filas = []
    for clave, nombre, arch, carpeta in SOCIOS_ARANCEL:
        t = pd.read_csv(TEXTOS / "docs" / carpeta / "tablas" / f"aranceles_{arch}_omc.csv", encoding="utf-8-sig", dtype={"SA_6_DIGITOS": str})
        col = [c for c in t.columns if c.startswith("NMF")][0]
        nmf = pd.to_numeric(t.set_index("SA_6_DIGITOS")[col], errors="coerce")
        e = x[x["PAIS"] == clave].groupby(["SA6", "CON"])["FOB DOLAR"].sum().reset_index()
        e["NMF"] = e["SA6"].map(nmf)
        e = e.dropna(subset=["NMF"])
        e["ARANCEL"] = e["NMF"] / 100 * e["FOB DOLAR"]
        filas.append({"SOCIO": nombre, "VENDIDO_MILL_USD_ANIO": e["FOB DOLAR"].sum() / 3e6,
                      "ARANCEL_SIMPLE_PCT": nmf.mean(), "ARANCEL_PONDERADO_PCT": e["ARANCEL"].sum() / e["FOB DOLAR"].sum() * 100,
                      "AHORRADO_MILL_USD_ANIO": e.loc[e["CON"], "ARANCEL"].sum() / 3e6,
                      "NO_USADO_MILL_USD_ANIO": e.loc[~e["CON"], "ARANCEL"].sum() / 3e6})
    d = pd.DataFrame(filas).round(2)
    d["PCT_APROVECHADO"] = (100 * d["AHORRADO_MILL_USD_ANIO"] / (d["AHORRADO_MILL_USD_ANIO"] + d["NO_USADO_MILL_USD_ANIO"])).round(1)
    d = d.sort_values("PCT_APROVECHADO", ascending=False)
    guardar(d, "arancel_ponderado_por_socio")
    pos = d["AHORRADO_MILL_USD_ANIO"] + d["NO_USADO_MILL_USD_ANIO"]
    w = pd.DataFrame({"Socio": [f"{s} (USD {v:.1f} mill.)".replace(f"{v:.1f}", f"{v:.1f}".replace(".", ",")) for s, v in zip(d["SOCIO"], pos)],
                      "Se evitó usando el acuerdo": d["PCT_APROVECHADO"], "Se pagó (el envío no usó el acuerdo)": (100 - d["PCT_APROVECHADO"]).round(1)})
    ch, pe = d.set_index("SOCIO").loc["Chile"], d.set_index("SOCIO").loc["Perú"]
    return grafico("arancel_ponderado", "d3-bars-stacked",
                   "Con Bolivia y Chile se aprovecha la mayor parte del acuerdo; con Perú, Colombia y Ecuador, la mayor parte del ahorro posible queda sin usar",
                   w, {"intro": "Arancel que el socio le cobraría a lo que le vende Paraguay si no hubiera acuerdo (entre paréntesis, en millones "
                                "de USD por año), y qué parte se evitó de verdad porque el envío usó el acuerdo. Promedio 2023–2025.",
                       "number-format": "0.[0]", "number-append": "%",
                       "source-name": "DNIT (exportaciones de origen paraguayo 2023–2025) y OMC (arancel NMF aplicado 2026), cálculo propio",
                       "source-url": "https://silvia-mov.github.io/textos-acuerdos-paraguay/"},
                   {"custom-colors": {"Se evitó usando el acuerdo": "#3c6e71", "Se pagó (el envío no usó el acuerdo)": "#e3c3ca"},
                    "show-color-key": True, "value-label-format": "0%", "show-value-labels": True, "sort-bars": False,
                    "stack-percentages": False},
                   f"Arancel = arancel general (NMF) de cada producto a 6 dígitos por lo vendido, sumado. Es el arancel que paga el comprador, "
                   "no Paraguay. Ponderado por lo que vende Paraguay, el arancel de Colombia sube a "
                   + f"{d.set_index('SOCIO').loc['Colombia', 'ARANCEL_PONDERADO_PCT']:.1f}".replace(".", ",")
                   + "% (promedio simple: 6,7%), porque Paraguay le vende justo lo más protegido. "
                   "Lo vendido sin usar el acuerdo puede no cumplir las normas de origen; no todo es ahorro perdido.")


def margenes(datos):
    """Margen intensivo y extensivo (Hummels y Klenow 2005; Porto 2023, sección 2.6): lo exportado cada año separado en lo que ya
    se vendía en 2011 (mismo producto al mismo destino) y lo nuevo. Productos a 4 dígitos: a 6 dígitos los cambios de código del
    Sistema Armonizado (2012, 2017, 2022) hacen parecer nuevos productos que no lo son."""
    x = exportaciones_dnit(range(2011, 2026), cols=("AÑO", "SE_CUENTA", "PAIS ORIGEN", "PAIS PROCEDENCIA/DESTINO", "POSICION", "FOB DOLAR"))
    x["SA4"] = x["SA6"].str[:4]
    p = x.groupby(["AÑO", "SA4", "PAIS"])["FOB DOLAR"].sum().reset_index()
    p = p[p["FOB DOLAR"] > 0]
    b = p[p["AÑO"] == 2011]
    pares, prods, dests = set(zip(b["SA4"], b["PAIS"])), set(b["SA4"]), set(b["PAIS"])
    N = ["Lo mismo, al mismo destino que en 2011", "Un producto que ya vendía, a otro destino", "Un producto nuevo", "Un destino nuevo"]
    p["TIPO"] = [N[0] if (a, d) in pares else N[3] if d not in dests else N[2] if a not in prods else N[1]
                 for a, d in zip(p["SA4"], p["PAIS"])]
    t = p.pivot_table(index="AÑO", columns="TIPO", values="FOB DOLAR", aggfunc="sum").reindex(columns=N).fillna(0) / 1e6
    t["PARES_PRODUCTO_DESTINO"] = p.groupby("AÑO").size()
    t = t.round(1).reset_index()
    guardar(t, "margenes_producto_destino")
    u = t.iloc[-1]
    nuevo = 100 * u[N[1:]].sum() / u[N].sum()
    w = t[["AÑO"] + N].rename(columns={"AÑO": "Año"})
    w["Año"] = w["Año"].astype(str)
    return grafico("margenes", "stacked-column-chart",
                   f"En 2025, casi 1 de cada 5 dólares que exportó Paraguay ({nuevo:.0f}%) vino de ventas que no existían en 2011".replace(".", ","),
                   w, {"intro": "Exportaciones de origen paraguayo, millones de USD. Cada año se separa lo que Paraguay ya le vendía en 2011 al "
                                "mismo país (crece o baja: <b>margen intensivo</b>) de lo nuevo: productos que ya vendía pero a otro destino, "
                                "productos que no vendía y países a los que no les vendía nada (<b>margen extensivo</b>).",
                       "number-format": "0,0", "source-name": "DNIT, despachos de exportación 2011–2025 (cálculo propio)",
                       "source-url": "https://silvia-mov.github.io/comercio-exterior-paraguay-acuerdos/"},
                   {"custom-colors": {N[0]: "#e8dfe0", N[1]: "#3c6e71", N[2]: "#a4546b", N[3]: "#e0a458"},
                    "show-color-key": True, "y-grid-format": "0,0", "tooltip-number-format": "0,0", "value-labels": "hide"},
                   "Producto: partida a 4 dígitos del Sistema Armonizado. A 6 dígitos, los cambios de código de 2012, 2017 y 2022 harían "
                   "parecer «nueva» a la soja en grano, por ejemplo. Se cuenta como nuevo lo que no se vendió en 2011, aunque se haya "
                   "vendido antes.", extra={"data": {"transpose": True}})


def salto_falso(datos):
    """Cambios de código de la NCM: parte de lo exportado cada año bajo un código que no existía el año anterior, y la soja en grano."""
    x = exportaciones_dnit(range(2011, 2026), cols=("AÑO", "SE_CUENTA", "PAIS ORIGEN", "PAIS PROCEDENCIA/DESTINO", "POSICION", "FOB DOLAR"))
    x["NCM"] = x["POSICION"].str.replace(".", "", regex=False)
    p = x.groupby(["AÑO", "NCM"])["FOB DOLAR"].sum().reset_index()
    filas = []
    for a in range(2012, 2026):
        cur, prev = p[p["AÑO"] == a], set(p.loc[p["AÑO"] == a - 1, "NCM"])
        n = cur[~cur["NCM"].isin(prev)]
        filas.append({"AÑO": a, "EXPORTADO_CODIGO_NUEVO_MILL_USD": round(n["FOB DOLAR"].sum() / 1e6, 1),
                      "PCT_DEL_TOTAL": round(100 * n["FOB DOLAR"].sum() / cur["FOB DOLAR"].sum(), 1), "CODIGOS_NUEVOS": len(n)})
    d = pd.DataFrame(filas)
    guardar(d, "salto_falso_codigos_nuevos")
    w = d[["AÑO", "PCT_DEL_TOTAL"]].rename(columns={"AÑO": "Año", "PCT_DEL_TOTAL": "Exportado con un código que no existía el año anterior"})
    w["Año"] = w["Año"].astype(str)
    u = d.set_index("AÑO")
    c1 = grafico("salto_falso", "column-chart",
                 f"En 2012, el {u.loc[2012, 'PCT_DEL_TOTAL']:.0f}% de lo que exportó Paraguay salió con un código que el año anterior no existía",
                 w, {"intro": "Parte de las exportaciones de cada año declarada con un código NCM que no se usó el año anterior. Si se compara "
                              "código por código, ese valor aparece como «nuevo» y lo viejo como «perdido», aunque se venda lo mismo.",
                     "number-format": "0.[0]", "number-append": "%"},
                 {"base-color": "#a4546b", "valueLabels": {"show": "always", "format": "0.[0]%"}, "y-grid-format": "0%",
                  "highlighted-series": [], "show-value-labels": True},
                 "En 2012 entró en vigor la V Enmienda del Sistema Armonizado y la NCM cambió. La de 2017 y la de 2022 tocaron menos de lo "
                 "que vende Paraguay. Las tablas de correlación permiten seguir cada producto: "
                 "silvia-mov.github.io/nomenclaturas-y-correlaciones-del-mercosur.")
    x["SA4"] = x["NCM"].str[:4]
    sj = x[x["SA4"] == "1201"].copy()
    sj["CODIGO"] = sj["NCM"].str[:8].map({"12010090": "Código viejo 1201.00.90", "12019000": "Código nuevo 1201.90.00"})
    t = sj.dropna(subset=["CODIGO"]).pivot_table(index="AÑO", columns="CODIGO", values="FOB DOLAR", aggfunc="sum").reindex(range(2011, 2026)).fillna(0) / 1e6
    t = t.round(0).reset_index().rename(columns={"AÑO": "Año"})
    guardar(t, "salto_falso_soja")
    t["Año"] = t["Año"].astype(str)
    c2 = grafico("salto_falso_soja", "d3-lines",
                 "La soja en grano no desapareció en 2012: solo cambió de código",
                 t, {"intro": "Exportaciones de soja en grano de origen paraguayo según el código NCM declarado, millones de USD.",
                     "number-format": "0,0"},
                 {"labeling": "right", "custom-colors": {"Código viejo 1201.00.90": "#a4546b", "Código nuevo 1201.90.00": "#3c6e71"},
                  "lines": {"Código viejo 1201.00.90": {"width": "style1"}, "Código nuevo 1201.90.00": {"width": "style1"}},
                  "y-grid-format": "0,0", "tooltip-number-format": "0,0", "interpolation": "linear"},
                 "Desde 2012 la NCM separa la soja para siembra (1201.10.00) del resto (1201.90.00). A 4 dígitos (partida 1201) la serie "
                 "sigue sin saltos.")
    return c1, c2


COMERCIO = RAIZ.parent / "comercio-exterior-paraguay-dnit-mic"
ATLAS = Path(os.environ.get("ATLAS_CSV", "/home/user/datos_atlas/hs92_country_year.csv"))


def codigo_pais(serie):
    sys.path.insert(0, str(COMERCIO / "python"))
    import procesar_despachos as P   # noqa: E402
    return P.codigo_pais(serie.astype(str))


def nombre_iso2(c):
    p = pycountry.countries.get(alpha_2=c)
    return nombre_es(p.alpha_3) if p else c


def importaciones_dnit(anios):
    x = pd.concat([leer_dnit_anual(DNIT / f"DNIT_{a}_importacion.xlsx", engine="calamine",
                                 usecols=["AÑO", "SE_CUENTA", "PAIS ORIGEN", "POSICION", "KILO NETO", "FOB DOLAR"]) for a in anios])
    x = x[x["SE_CUENTA"] == "SI"].copy()
    x["SA6"] = x["POSICION"].str.replace(".", "", regex=False).str[:6]
    return x


def orientacion(datos):
    """Orientación geográfica (Porto 2023, sección 2.2): crecimiento de lo que Paraguay le vende a cada socio frente al
    crecimiento de lo que ese socio compra al mundo, 2012–2014 contra 2022–2024."""
    x = exportaciones_dnit(range(2012, 2025), cols=("AÑO", "SE_CUENTA", "PAIS ORIGEN", "PAIS PROCEDENCIA/DESTINO", "POSICION", "FOB DOLAR"))
    x["ISO2"] = codigo_pais(x["PAIS PROCEDENCIA/DESTINO"])
    X = x.groupby(["AÑO", "ISO2"])["FOB DOLAR"].sum().unstack(0).fillna(0)
    d = pd.DataFrame({"XA": X[[2012, 2013, 2014]].mean(axis=1), "XB": X[[2022, 2023, 2024]].mean(axis=1)})
    d = d[d["XB"] > 0].sort_values("XB", ascending=False).head(25)
    at = pd.read_csv(ATLAS)
    m = lambda a, b: at[at["year"].between(a, b)].groupby("country_iso3_code")["import_value"].mean()
    iso3 = [pycountry.countries.get(alpha_2=c).alpha_3 for c in d.index]
    d["MA"], d["MB"] = m(2012, 2014).reindex(iso3).values, m(2022, 2024).reindex(iso3).values
    r = pd.DataFrame({"Socio": [nombre_es(c) for c in iso3],
                      "Crecimiento de lo que compra al mundo (% anual)": (100 * ((d["MB"] / d["MA"]) ** 0.1 - 1)).round(1).values,
                      "Crecimiento de lo que le vende Paraguay (% anual)": (100 * ((d["XB"] / d["XA"]) ** 0.1 - 1)).round(1).values,
                      "Le vende Paraguay (mill. USD anuales 2022 a 2024)": (d["XB"] / 1e6).round(1).values})
    r["Paraguay"] = ["Gana lugar" if y > x_ else "Pierde lugar" for x_, y in zip(r.iloc[:, 1], r.iloc[:, 2])]
    guardar(r, "orientacion_geografica")
    cx, cy = r.columns[1], r.columns[2]
    return grafico("orientacion", "d3-scatter-plot",
                   "Paraguay ganó lugar en Argentina, Brasil y Chile, mercados que casi no crecieron, y lo perdió en Vietnam, el que más creció",
                   r, {"intro": "Los 25 países que más le compran a Paraguay. Cada círculo compara cuánto creció por año, entre 2012–2014 y "
                                "2022–2024, lo que le vende Paraguay (vertical) con lo que ese país le compra a todo el mundo (horizontal). "
                                "Arriba de la diagonal, Paraguay <b>gana lugar</b> en ese mercado; abajo, lo <b>pierde</b>.",
                       "number-format": "0.[0]", "source-name": "DNIT (exportaciones de origen paraguayo) y Atlas of Economic Complexity, "
                       "Harvard Growth Lab (importaciones de cada país), cálculo propio"},
                   {"x-axis": {"range": ["-5", "12"], "ticks": [], "log": False}, "y-axis": {"range": ["-15", "40"], "ticks": [], "log": False},
                    "size": "dynamic", "max-size": 45, "fixed-size": 5, "responsive-symbol-size": True,
                    "base-color": "#a4546b", "show-color-key": False,
                    "add-labels": ["Argentina", "Brasil", "Chile", "Uruguay", "Rusia", "Vietnam", "Taiwán", "Estados Unidos", "Singapur"],
                    "auto-labels": False, "label-format": "", "opacity": 0.75, "outlines": True,
                    "regression": False, "custom-lines": "-5,-5,12,12 @color:#888 @width:1 @dashed",
                    "tooltip": {"body": "Compra al mundo: {{ crecimiento_de_lo_que_compra_al_mundo_anual }}% por año<br>"
                                        "Le compra a Paraguay: {{ crecimiento_de_lo_que_le_vende_paraguay_anual }}% por año<br>"
                                        "USD {{ le_vende_paraguay_mill_usd_anuales_2022_a_2024 }} mill. por año",
                                "title": "{{ socio }}", "sticky": True, "enabled": True}},
                   "Crecimiento anual promedio entre los promedios de 2012–2014 y 2022–2024. Lo de Argentina incluye la soja que se "
                   "procesa allá y la electricidad.",
                   extra={"axes": {"x": cx, "y": cy, "size": r.columns[3], "labels": "Socio"}})


def solapamiento(datos):
    """Comercio solapado (índice de Grubel y Lloyd; Porto 2023, sección 2.4): qué parte del comercio con cada socio es comprar y
    vender productos del mismo código a 6 dígitos."""
    x = exportaciones_dnit(list(range(2011, 2014)) + list(range(2023, 2026)))
    m = importaciones_dnit(list(range(2011, 2014)) + list(range(2023, 2026)))
    x["ISO2"], m["ISO2"] = codigo_pais(x["PAIS PROCEDENCIA/DESTINO"]), codigo_pais(m["PAIS ORIGEN"])
    for t in (x, m):
        t["P"] = t["AÑO"].map(lambda a: "2011–2013" if a <= 2013 else "2023–2025")
    j = pd.concat([x.groupby(["P", "ISO2", "SA6"])["FOB DOLAR"].sum().rename("X"),
                   m.groupby(["P", "ISO2", "SA6"])["FOB DOLAR"].sum().rename("M")], axis=1).fillna(0)
    j["DIF"], j["SUMA"] = (j["X"] - j["M"]).abs(), j["X"] + j["M"]
    g = j.groupby(["P", "ISO2"])[["DIF", "SUMA", "X", "M"]].sum()
    g["GL"] = 100 * (1 - g["DIF"] / g["SUMA"])
    gl = g["GL"].unstack(0)
    top = g.loc["2023–2025"].sort_values("SUMA", ascending=False).head(15).index
    d = pd.DataFrame({"Socio": [nombre_iso2(c) for c in top], "2011–2013": gl.loc[top, "2011–2013"].round(1).values,
                      "2023–2025": gl.loc[top, "2023–2025"].round(1).values,
                      "Comercio total 2023–2025 (mill. USD por año)": (g.loc["2023–2025"].loc[top, "SUMA"] / 3e6).round(0).values})
    guardar(d, "comercio_solapado_por_socio")
    b = d.set_index("Socio")
    return grafico("solapamiento", "d3-arrow-plot",
                   f"Paraguay casi nunca compra y vende lo mismo con un socio; solo con Brasil crece ese ida y vuelta, del "
                   f"{b.loc['Brasil', '2011–2013']:.1f}% al {b.loc['Brasil', '2023–2025']:.1f}%".replace(".", ","),
                   d[["Socio", "2011–2013", "2023–2025"]],
                   {"intro": "Comercio solapado (índice de Grubel y Lloyd): parte del comercio con cada socio en la que Paraguay le vende y le "
                             "compra el mismo producto. 0% = vende unas cosas y compra otras; 100% = compra y vende lo mismo en igual monto. "
                             "Los 15 socios con más comercio.",
                    "number-format": "0.[0]", "number-append": "%",
                    "source-name": "DNIT, exportaciones de origen paraguayo e importaciones por país de origen (cálculo propio)"},
                   {"range-extent": "custom", "custom-range": ["0", "9"], "x-grid-format": "0%", "show-color-key": True,
                    "range-value-labels": "both", "label-first-range": True, "base-color": "#3c6e71", "thick": True, "sort-ranges": True},
                   "Productos a 6 dígitos del Sistema Armonizado, promedios de tres años. Con Brasil, el ida y vuelta viene sobre todo de "
                   "la maquila (autopartes, cables, textiles).")


def terminos_intercambio(datos):
    """Términos de intercambio (Porto 2023, sección 2.5): índice de precios por kilo de lo exportado sobre el de lo importado,
    encadenado (Fisher) a 6 dígitos, 2011 = 100."""
    import numpy as np
    x = exportaciones_dnit(range(2011, 2026), cols=("AÑO", "SE_CUENTA", "PAIS ORIGEN", "PAIS PROCEDENCIA/DESTINO", "POSICION", "KILO NETO", "FOB DOLAR"))
    m = importaciones_dnit(range(2011, 2026))

    def tabla(t, n):
        t = t.assign(C=t["POSICION"].str.replace(".", "", regex=False).str[:n])
        g = t.groupby(["AÑO", "C"])[["FOB DOLAR", "KILO NETO"]].sum()
        g = g[(g["KILO NETO"] > 0) & (g["FOB DOLAR"] > 0)]
        g["P"] = g["FOB DOLAR"] / g["KILO NETO"]
        return g

    def eslabon(g, a0, a1):
        j = g.loc[a0].join(g.loc[a1], lsuffix="0", rsuffix="1", how="inner")
        r = j["P1"] / j["P0"]
        j = j[(r > 0.2) & (r < 5)]   # se descartan saltos de precio por kilo de más de 5 veces (errores de unidad)
        las = (j["P1"] * j["KILO NETO0"]).sum() / (j["P0"] * j["KILO NETO0"]).sum()
        paa = (j["P1"] * j["KILO NETO1"]).sum() / (j["P0"] * j["KILO NETO1"]).sum()
        return np.sqrt(las * paa), j["FOB DOLAR1"].sum() / g.loc[a1]["FOB DOLAR"].sum()

    def indice(t):
        g6, g4 = tabla(t, 6), tabla(t, 4)
        v = [100.0]
        for a in range(2012, 2026):
            f, cob = eslabon(g6, a - 1, a)
            if cob < 0.9:   # año con cambio de nomenclatura: el eslabón se hace a 4 dígitos
                f, cob = eslabon(g4, a - 1, a)
            v.append(v[-1] * f)
        return pd.Series(v, index=range(2011, 2026))

    d = pd.DataFrame({"Precio de lo que vende": indice(x), "Precio de lo que compra": indice(m)})
    d["Términos de intercambio"] = 100 * d.iloc[:, 0] / d.iloc[:, 1]
    d = d.round(1).rename_axis("Año").reset_index()
    guardar(d, "terminos_de_intercambio")
    u = d.iloc[-1]
    w = d.copy()
    w["Año"] = w["Año"].astype(str)
    return grafico("terminos", "d3-lines",
                   f"Con lo que vende, Paraguay compra hoy {100 - u['Términos de intercambio']:.0f}% menos que en 2011",
                   w, {"intro": "Índices de precios por kilo, 2011 = 100. Los <b>términos de intercambio</b> dividen el precio de lo que vende "
                                "Paraguay por el de lo que compra: debajo de 100, cada tonelada exportada alcanza para comprar menos que en 2011.",
                       "number-format": "0.[0]", "source-name": "DNIT, despachos de exportación (origen paraguayo) e importación (cálculo propio)"},
                   {"labeling": "right", "custom-colors": {"Precio de lo que vende": "#3c6e71", "Precio de lo que compra": "#e3c3ca",
                                                           "Términos de intercambio": "#a4546b"},
                    "lines": {"Términos de intercambio": {"width": "style1"}, "Precio de lo que vende": {"width": "style2"},
                              "Precio de lo que compra": {"width": "style2"}},
                    "y-grid-format": "0", "tooltip-number-format": "0.[0]", "interpolation": "linear",
                    "custom-range-y": ["60", "130"]},
                   "Índice de Fisher encadenado con precios por kilo a 6 dígitos (en 2012, año de cambio de nomenclatura, a 4 dígitos). "
                   "Es una aproximación: el precio por kilo mezcla cambios de precio y de calidad.")


UE27 = "AUT BEL BGR HRV CYP CZE DNK EST FIN FRA DEU GRC HUN IRL ITA LVA LTU LUX MLT NLD POL PRT ROU SVK SVN ESP SWE".split()
EFTA = ["CHE", "NOR", "ISL", "LIE"]
MERCOSUR = ["ARG", "BRA", "URY", "PRY"]
# Socios de cada mercado con acuerdo: esquema de la OMC (se usa su promedio) o 0 si es un acuerdo que la base de la OMC no trae
# pero que ya libera casi todo (MERCOSUR, Comunidad Andina, ALADI, Estados Unidos y Unión Europea con Chile, etc.).
ACUERDOS_COMPETIDORES = {
    "Chile": {"esquemas": {"Australia": ["AUS"], "EFTA - Chile": EFTA, "Chile - China": ["CHN"], "Guatemala": ["GTM"], "India": ["IND"],
                           "Japan": ["JPN"], "Nicaragua": ["NIC"], "Honduras": ["HND"], "Türkiye": ["TUR"], "Peru - Chile": ["PER"],
                           "Thailand": ["THA"], "Chile - Colombia": ["COL"], "Korea": ["KOR"], "Hong Kong": ["HKG"], "Indonesia": ["IDN"],
                           "Malaysia": ["MYS"], "Panama": ["PAN"], "Pacific Alliance": ["MEX"], "United Kingdom": ["GBR"], "Viet Nam": ["VNM"],
                           "CPTPP": ["CAN", "NZL", "SGP", "BRN"]},
              "cero": MERCOSUR + ["USA", "ECU", "VEN"] + UE27},
    "Colombia": {"esquemas": {"Mexico": ["MEX"], "Canada": ["CAN"], "EFTA - Colombia": EFTA, "United States": ["USA"], "EU- Colombia": UE27,
                              "Costa Rica": ["CRI"], "Chile - Colombia": ["CHL"], "Pacific Alliance": ["PER"], "Korea": ["KOR"],
                              "Northern Triangle": ["SLV", "GTM", "HND"], "Israel": ["ISR"], "United Kingdom": ["GBR"]},
                 "cero": MERCOSUR + ["BOL", "ECU"]},
    "Ecuador": {"esquemas": {"Accession of Ecuador": UE27, "El Salvador": ["SLV"], "EFTA - Ecuador": EFTA, "Ecuador - Mexico": ["MEX"],
                             "United Kingdom": ["GBR"]},
                "cero": MERCOSUR + ["BOL", "COL", "PER", "CHL"]},
}
COMTRADE_COD = {"Chile": 152, "Colombia": 170, "Ecuador": 218}


def comtrade_importaciones(reporter, sa6, periodos="2023,2024"):
    """Importaciones del mercado por país de origen (UN Comtrade, consulta pública sin clave), de a 12 productos por consulta."""
    import time
    filas = []
    for per, i in [(p, i) for p in periodos.split(",") for i in range(0, len(sa6), 12)]:
        url = (f"https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode={reporter}&period={per}"
               f"&cmdCode={','.join(sa6[i:i + 12])}&flowCode=M&includeDesc=false")
        for intento in range(5):
            r = requests.get(url, timeout=90)
            if r.status_code == 200:
                break
            time.sleep(6 * (intento + 1))
        r.raise_for_status()
        d = r.json()["data"]
        if len(d) >= 500:
            raise RuntimeError("Comtrade cortó la respuesta en 500 filas: bajar el tamaño del grupo")
        filas += [{"PERIODO": x["period"], "SA6": x["cmdCode"], "ORIGEN": x["partnerISO"] if "partnerISO" in x else x["partnerCode"],
                   "COD": x["partnerCode"], "VALOR": x["primaryValue"]} for x in d if x["partner2Code"] == 0 and x["motCode"] == 0]
        time.sleep(4)
    return pd.DataFrame(filas)


def ventaja_competidores(datos):
    """Margen preferencial relativo (Fugazza y Nicita 2011; Porto 2023, sección 3.3): cuánto menos arancel paga Paraguay que los
    demás países que le venden lo mismo a ese mercado, ponderado por lo que vende Paraguay."""
    sys.path.insert(0, str(TEXTOS / "python"))
    import aranceles as A   # noqa: E402
    x = exportaciones_dnit((2023, 2024, 2025))
    codigos = {c.numeric.lstrip("0"): c.alpha_3 for c in pycountry.countries}
    filas, crudo = [], []
    for nombre, arch, carpeta in (("Chile", "chile", "ace35"), ("Colombia", "colombia", "ace72"), ("Ecuador", "ecuador", "ace59")):
        t = pd.read_csv(TEXTOS / "docs" / carpeta / "tablas" / f"aranceles_{arch}_omc.csv", encoding="utf-8-sig", dtype={"SA_6_DIGITOS": str})
        col = [c for c in t.columns if c.startswith("NMF")][0]
        nmf = pd.to_numeric(t.set_index("SA_6_DIGITOS")[col], errors="coerce")
        e = x[x["PAIS"] == nombre.upper()].groupby("SA6")["FOB DOLAR"].sum().sort_values(ascending=False)
        e = e[e.index.isin(nmf.dropna().index)]
        e = e[(e.cumsum() / e.sum()).shift(fill_value=0) < 0.95]          # productos que suman el 95% de lo que vende Paraguay
        ct = comtrade_importaciones(COMTRADE_COD[nombre], list(e.index))
        ct["ISO3"] = ct["COD"].astype(str).map(codigos)
        ct = ct[ct["COD"] != 0].dropna(subset=["ISO3"])
        crudo.append(ct.assign(MERCADO=nombre))
        # arancel de cada competidor en cada producto
        prefs = pd.read_csv(TEXTOS / "python" / "datos" / "omc" / f"{arch}_preferenciales.csv").drop_duplicates("duty_scheme_name")
        factor = {}
        for clave, paises in ACUERDOS_COMPETIDORES[nombre]["esquemas"].items():
            fila = prefs[prefs["duty_scheme_name"].str.contains(clave, regex=False)]
            if len(fila):
                for iso in paises:
                    factor[iso] = float(fila["simple_average"].iloc[0]) / nmf.mean()
        for iso in ACUERDOS_COMPETIDORES[nombre]["cero"]:
            factor[iso] = 0.0
        ct = ct[ct["ISO3"] != "PRY"]
        # arancel fijo que paga Paraguay: 0% salvo los productos que Ecuador congeló por el artículo 24 del ACE 59
        # (preferencia fija del Apéndice 3.7; tabla de python/franja_precios.py del repositorio de textos)
        t_py = pd.Series(0.0, index=nmf.index)
        if nombre == "Ecuador":
            cg = pd.read_csv(TEXTOS / "docs" / "ace59" / "tablas" / "ecuador_a_paraguay_preferencias_congeladas.csv",
                             dtype={"SA6_APROX": str}).dropna(subset=["PREFERENCIA_FIJA_PCT"])
            pref = cg.groupby("SA6_APROX")["PREFERENCIA_FIJA_PCT"].mean()
            comun = pref.index.intersection(nmf.index)
            t_py.loc[comun] = nmf.loc[comun] * (1 - pref.loc[comun] / 100)
        fijas_mercosur = pd.Series(dtype=float)
        if nombre == "Colombia":
            # ACE 72, Apéndice 3.3: carne bovina deshuesada (salvo cortes finos), menudos y estómagos tienen un cupo para todo
            # el MERCOSUR con 100% de preferencia; fuera del cupo, preferencia fija (25% o 14,3%). Se usa la de fuera del cupo
            # para Paraguay y para Argentina, Brasil y Uruguay, que comparten el mismo cupo.
            cc = pd.read_csv(TEXTOS / "docs" / "ace72" / "tablas" / "colombia_a_paraguay_varios_cronogramas.csv", dtype=str).fillna("")
            cc = cc[cc["NOTAS"].str.contains(r"Fuera del contingente:\s*[\d,]+ ?% de preferencia fija", regex=True)]
            cc["PCT"] = cc["NOTAS"].str.extract(r"Fuera del contingente:\s*([\d,]+) ?%")[0].str.replace(",", ".").astype(float)
            fijas_mercosur = cc.assign(SA6=cc["NALADISA_96"].str[:6]).groupby("SA6")["PCT"].mean()
            if os.environ.get("CUPO_COLOMBIA") == "dentro":
                fijas_mercosur = fijas_mercosur * 0 + 100
            comun = fijas_mercosur.index.intersection(nmf.index)
            t_py.loc[comun] = nmf.loc[comun] * (1 - fijas_mercosur.loc[comun] / 100)
        ct["NMF"] = ct["SA6"].map(nmf)
        ct["ARANCEL"] = ct["NMF"] * ct["ISO3"].map(factor).fillna(1.0)
        if len(fijas_mercosur):
            m = ct["ISO3"].isin(MERCOSUR) & ct["SA6"].isin(fijas_mercosur.index)
            ct.loc[m, "ARANCEL"] = ct.loc[m, "NMF"] * (1 - ct.loc[m, "SA6"].map(fijas_mercosur) / 100)
        g = ct.groupby("SA6").apply(lambda d: pd.Series({"T_COMP": (d["ARANCEL"] * d["VALOR"]).sum() / d["VALOR"].sum(),
                                                          "SIN_ACUERDO": d.loc[d["ARANCEL"] == d["NMF"], "VALOR"].sum() / d["VALOR"].sum()}),
                                    include_groups=False)
        j = pd.DataFrame({"FOB": e}).join(g).join(nmf.rename("NMF")).dropna().join(t_py.rename("T_PY"))
        w = j["FOB"] / j["FOB"].sum()
        filas.append({"MERCADO": nombre, "PRODUCTOS_SA6": len(j), "VENDIDO_MILL_USD_ANIO": round(j["FOB"].sum() / 3e6, 1),
                      "MARGEN_SI_TODOS_PAGARAN_NMF_PP": round((w * (j["NMF"] - j["T_PY"])).sum(), 2),
                      "MARGEN_FRENTE_A_COMPETIDORES_PP": round((w * (j["T_COMP"] - j["T_PY"])).sum(), 2),
                      "PCT_VENTAS_CON_PREFERENCIA_PARCIAL": round(100 * (w * (j["T_PY"] > 0)).sum(), 1),
                      "PCT_COMPETIDORES_SIN_ACUERDO": round(100 * (w * j["SIN_ACUERDO"]).sum(), 1)})
    d = pd.DataFrame(filas)
    guardar(d, "ventaja_frente_a_competidores")
    guardar(pd.concat(crudo)[["MERCADO", "PERIODO", "SA6", "ISO3", "VALOR"]], "comtrade_importaciones_competidores")
    w = d.rename(columns={"MERCADO": "Mercado", "MARGEN_SI_TODOS_PAGARAN_NMF_PP": "Si todos pagaran el arancel general",
                          "MARGEN_FRENTE_A_COMPETIDORES_PP": "Frente a los que le venden de verdad"})[
        ["Mercado", "Si todos pagaran el arancel general", "Frente a los que le venden de verdad"]].round(1)
    b = d.set_index("MERCADO")
    num = lambda v: f"{v:.1f}".replace(".", ",")
    grafico("ventaja_competidores", "d3-arrow-plot",
            f"La ventaja de Paraguay se achica frente a quienes le venden lo mismo: en Chile pasa de {num(b.loc['Chile', 'MARGEN_SI_TODOS_PAGARAN_NMF_PP'])} "
            f"a {num(b.loc['Chile', 'MARGEN_FRENTE_A_COMPETIDORES_PP'])} puntos, porque Brasil, Argentina y Uruguay también entran con 0%",
            w, {"intro": "Cuántos puntos de arancel menos paga Paraguay que sus competidores, en los productos que le vende a cada mercado. "
                         "La flecha va de la ventaja <b>si todos los demás pagaran el arancel general</b> a la ventaja <b>frente a los países "
                         "que de verdad le venden esos productos</b> (margen preferencial relativo).",
                "number-format": "0.[0]", "number-append": " pp",
                "source-name": "DNIT (exportaciones 2023–2025), UN Comtrade (importaciones de cada mercado 2023–2024) y OMC (aranceles 2026), cálculo propio",
                "source-url": "https://silvia-mov.github.io/textos-acuerdos-paraguay/"},
            {"range-extent": "custom", "custom-range": ["0", "20"], "show-color-key": True, "range-value-labels": "both",
             "label-first-range": True, "base-color": "#a4546b", "thick": True},
            "Productos a 6 dígitos que suman el 95% de lo que Paraguay le vende a cada mercado, ponderados por ese valor. Arancel de "
            "cada competidor: el general (NMF) si no tiene acuerdo; si tiene, el promedio de su acuerdo según la OMC, o 0% en los "
            "acuerdos que esa base no trae y ya liberan casi todo (MERCOSUR, Comunidad Andina, Estados Unidos y Unión Europea con "
            "Chile). Paraguay entra con 0%, salvo en Ecuador en los productos que quedaron con preferencia fija por el artículo 24 "
            "del ACE 59 (por ejemplo, almidón de maíz 0% y algunas prendas 40%), y en Colombia en la carne bovina deshuesada y los "
            "menudos, que fuera del cupo del MERCOSUR (ACE 72) tienen 25% de preferencia fija, igual que para Argentina, Brasil y "
            "Uruguay (dentro del cupo, la ventaja en Colombia sería de 1,6 puntos). Solo arancel fijo: en Colombia y Ecuador no incluye "
            "el derecho variable de la franja de precios andina, que Paraguay paga y los socios de la Comunidad Andina no; en esos "
            "productos la ventaja es todavía menor. Perú y Bolivia no están: la OMC no publica sus aranceles preferenciales.")
    return d, w


def ranking_productos(datos):
    """Orientación sectorial (Porto 2023, sección 2.3): puesto de cada producto (partida a 4 dígitos) en lo que exporta Paraguay."""
    x = exportaciones_dnit(range(2011, 2026), cols=("AÑO", "SE_CUENTA", "PAIS ORIGEN", "PAIS PROCEDENCIA/DESTINO", "POSICION", "FOB DOLAR"))
    x["SA4"] = x["SA6"].str[:4].replace({"0201": "0201-0202", "0202": "0201-0202"})
    t = x.groupby(["AÑO", "SA4"])["FOB DOLAR"].sum().reset_index()
    t["PUESTO"] = t.groupby("AÑO")["FOB DOLAR"].rank(ascending=False, method="first").astype(int)
    nombres = {"1201": "Soja en grano", "0201-0202": "Carne bovina", "1005": "Maíz", "2304": "Harina de soja", "1507": "Aceite de soja",
               "8544": "Cables eléctricos", "1006": "Arroz", "1207": "Chía, sésamo y otras semillas", "1001": "Trigo", "1701": "Azúcar",
               "4104": "Cueros"}
    t = t[t["SA4"].isin(nombres)].copy()
    t["PRODUCTO"] = t["SA4"].map(nombres)
    t["FOB_MILL_USD"] = (t["FOB DOLAR"] / 1e6).round(1)
    guardar(t[["AÑO", "SA4", "PRODUCTO", "PUESTO", "FOB_MILL_USD"]], "ranking_productos_exportados")
    w = t.pivot(index="AÑO", columns="PRODUCTO", values="PUESTO")
    w = w.where(w <= 15)                                   # fuera de los 15 primeros: la línea se corta
    w = w[[nombres[k] for k in nombres]].rename_axis("Año").reset_index()
    w["Año"] = w["Año"].astype(str)
    u = t.set_index(["SA4", "AÑO"])["PUESTO"]
    gris = "#e8dfe0"
    colores = {n: gris for n in nombres.values()}
    colores.update({"Cables eléctricos": "#3c6e71", "Azúcar": "#a4546b", "Cueros": "#c48394"})
    return grafico("ranking", "d3-lines",
                   f"Los cables eléctricos subieron del puesto {u[('8544', 2011)]} al {u[('8544', 2025)]} entre lo que más vende Paraguay; "
                   f"el azúcar y los cueros salieron del grupo de cabeza",
                   w, {"intro": "Puesto de cada producto entre las exportaciones de origen paraguayo de cada año (1 = el que más vende). "
                                "En gris, los demás que alguna vez llegaron a los 8 primeros (soja, carne, maíz, harina y aceite de soja, arroz, semillas, trigo). La línea se corta cuando el producto cae más allá del puesto 15.",
                       "number-format": "0"},
                   {"labeling": "right", "custom-colors": colores, "custom-range-y": ["15", "1"], "y-grid-format": "0",
                    "lines": {k: {"width": "style1" if v != gris else "style3", "directLabel": v != gris} for k, v in colores.items()},
                    "custom-ticks-y": "1,5,10,15",
                    "tooltip-number-format": "0", "interpolation": "linear", "connector-lines": True},
                   f"Partidas a 4 dígitos del Sistema Armonizado (la carne bovina junta fresca y congelada). Los cables estaban en el puesto "
                   f"{u[('8544', 2011)]} en 2011; el azúcar cayó al {u[('1701', 2025)]} y los cueros al {u[('4104', 2025)]} en 2025.")


def reparto_aranceles(datos):
    """Resumen de aranceles (Porto 2023, sección 3.1): cómo se reparten los aranceles generales de cada socio, en todos sus
    productos y en lo que le vende Paraguay."""
    x = exportaciones_dnit((2023, 2024, 2025))
    tramos = ["0%", "Más de 0 a 5%", "Más de 5 a 10%", "Más de 10 a 15%", "Más de 15 a 25%", "Más de 25%"]
    filas, largo = [], []
    for clave, nombre, arch, carpeta in SOCIOS_ARANCEL:
        t = pd.read_csv(TEXTOS / "docs" / carpeta / "tablas" / f"aranceles_{arch}_omc.csv", encoding="utf-8-sig", dtype={"SA_6_DIGITOS": str})
        nmf = pd.to_numeric(t.set_index("SA_6_DIGITOS")[[c for c in t.columns if c.startswith("NMF")][0]], errors="coerce").dropna()
        tr = pd.cut(nmf, [-0.01, 0, 5, 10, 15, 25, 1e9], labels=tramos)
        e = x[x["PAIS"] == clave].groupby("SA6")["FOB DOLAR"].sum()
        e = e[e.index.isin(nmf.index)]
        todo = 100 * tr.value_counts(normalize=True).reindex(tramos)
        vende = 100 * e.groupby(tr.reindex(e.index), observed=False).sum().reindex(tramos) / e.sum()
        filas += [{"Fila": f"{nombre}: todos sus productos", **todo.round(1).to_dict()},
                  {"Fila": f"{nombre}: lo que le vende Paraguay", **vende.round(1).to_dict()}]
        largo.append({"SOCIO": nombre, "PRODUCTOS_SA6": len(nmf), "ARANCEL_MAXIMO": nmf.max(),
                      **{f"PCT_PRODUCTOS_{k}": round(v, 1) for k, v in todo.items()},
                      **{f"PCT_VENTAS_PY_{k}": round(v, 1) for k, v in vende.items()}})
    guardar(pd.DataFrame(largo), "reparto_aranceles_por_socio")
    w = pd.DataFrame(filas)
    b = {r["Fila"]: r for r in filas}
    alto = lambda n, k: b[f"{n}: {k}"]["Más de 15 a 25%"] + b[f"{n}: {k}"]["Más de 25%"]
    num = lambda v: f"{v:.0f}"
    return grafico("reparto_aranceles", "d3-bars-stacked",
                   f"Ecuador cobra más de 15% en un tercio de sus productos; en lo que le vende Paraguay, esos picos son el "
                   f"{num(alto('Ecuador', 'lo que le vende Paraguay'))}%",
                   w, {"intro": "Productos de cada socio según su arancel general (el que paga quien no tiene acuerdo), en todo su arancel y "
                                "en lo que le vende Paraguay (por valor, 2023–2025). Los tramos oscuros son los productos más protegidos: "
                                "donde el acuerdo vale más.",
                       "number-format": "0.[0]", "number-append": "%",
                       "source-name": "OMC (arancel NMF aplicado 2026) y DNIT (exportaciones de origen paraguayo 2023–2025), cálculo propio",
                       "source-url": "https://silvia-mov.github.io/textos-acuerdos-paraguay/"},
                   {"custom-colors": dict(zip(tramos, ["#f1ebeb", "#e8dfe0", "#e3c3ca", "#c48394", "#a4546b", "#6e2f42"])),
                    "show-color-key": True, "value-label-format": "0%", "show-value-labels": True, "sort-bars": False,
                    "thick": False, "block-labels": False},
                   "Productos a 6 dígitos del Sistema Armonizado. Chile cobra 6% a casi todo. En Ecuador, los aranceles por kilo o por "
                   "par están pasados a porcentaje por la OMC y pueden superar el 100%. Solo arancel fijo: Colombia y Ecuador suman, "
                   "en soja, maíz, arroz, aceites, azúcar, lácteos, cerdo y pollo, el derecho variable de la franja de precios andina, "
                   "que cambia cada quince días (en diciembre de 2026, +6 puntos en soja y +26 en maíz amarillo) y que los acuerdos "
                   "no rebajan.")


def apertura(datos):
    """Apertura comercial (Porto 2023, sección 2.1): exportaciones más importaciones de bienes y servicios sobre el PIB,
    indicador NE.TRD.GNFS.ZS del Banco Mundial."""
    paises = ["PRY", "ARG", "BRA", "URY", "BOL", "CHL", "PER", "COL", "ECU", "MEX", "LCN", "WLD"]
    r = requests.get(f"https://api.worldbank.org/v2/country/{';'.join(paises)}/indicator/NE.TRD.GNFS.ZS",
                     params={"format": "json", "date": "2000:2025", "per_page": 2000}, timeout=60).json()
    d = pd.DataFrame([{"ISO3": x["countryiso3code"] or x["country"]["id"], "AÑO": int(x["date"]), "APERTURA_PCT_PIB": x["value"]}
                      for x in r[1]]).dropna()
    nombres = {"LCN": "América Latina y el Caribe", "WLD": "Mundo"}
    d["PAIS"] = [nombres.get(c) or nombre_es(c) for c in d["ISO3"]]
    guardar(d.sort_values(["ISO3", "AÑO"]), "apertura_comercial")
    anio = int(d.groupby("AÑO")["ISO3"].nunique().loc[lambda v: v == len(paises)].index.max())
    a = d[d["AÑO"] == anio].sort_values("APERTURA_PCT_PIB", ascending=False)
    w = pd.DataFrame({"País": a["PAIS"], f"Comercio / PIB {anio}": a["APERTURA_PCT_PIB"].round(1)})
    b = a.set_index("ISO3")["APERTURA_PCT_PIB"]
    colores = {n: "#e3c3ca" for n in w["País"]}
    colores.update({"Paraguay": "#a4546b", "América Latina y el Caribe": "#8c8486", "Mundo": "#8c8486"})
    return grafico("apertura", "d3-bars",
                   f"El comercio de Paraguay equivale al {b['PRY']:.0f}% de su PIB: más del doble que en Brasil y casi el triple que en "
                   f"Argentina",
                   w, {"intro": f"Exportaciones más importaciones de bienes y servicios, como porcentaje del producto interno bruto, {anio}. "
                                "Cuanto más alto, más pesa el comercio exterior en la economía.",
                       "number-format": "0", "number-append": "%",
                       "source-name": "Banco Mundial, Indicadores del Desarrollo Mundial (NE.TRD.GNFS.ZS)",
                       "source-url": "https://data.worldbank.org/indicator/NE.TRD.GNFS.ZS"},
                   {"custom-colors": colores, "sort-bars": False, "show-value-labels": True, "value-label-format": "0%",
                    "thick": False, "background": False},
                   "Incluye servicios. En Paraguay cuentan también la electricidad de Itaipú y Yacyretá que se vende a Brasil y Argentina "
                   "(11% de las exportaciones de bienes en 2024, según el BCP) y las reexportaciones, mercadería importada que se "
                   "vuelve a vender. Un país grande, como Brasil, comercia menos en proporción porque produce y consume más adentro. "
                   "América Latina y Mundo son promedios del Banco Mundial.")


def gravedad(datos):
    """Modelo de gravedad (Porto 2023, capítulo 4): cuánto le «debería» vender Paraguay a cada país según el tamaño de su
    mercado, la distancia, la frontera y el idioma (Poisson, PPML, Santos Silva y Tenreyro 2006), y cuánto le vende de verdad.
    Un solo exportador: sirve para comparar mercados, no para medir el efecto de los acuerdos."""
    import numpy as np
    import statsmodels.api as sm
    x = exportaciones_dnit(range(2022, 2025), cols=("AÑO", "SE_CUENTA", "PAIS ORIGEN", "PAIS PROCEDENCIA/DESTINO", "POSICION", "FOB DOLAR"))
    x["ISO2"] = codigo_pais(x["PAIS PROCEDENCIA/DESTINO"])
    X = x.groupby("ISO2")["FOB DOLAR"].sum() / 3
    X.index = [getattr(pycountry.countries.get(alpha_2=i), "alpha_3", None) for i in X.index]
    X = X[X.index.notna()].groupby(level=0).sum()
    at = pd.read_csv(ATLAS)
    M = at[at["year"].between(2022, 2024)].groupby("country_iso3_code")["import_value"].mean()
    r = requests.get("https://api.worldbank.org/v2/country", params={"format": "json", "per_page": 400}, timeout=60).json()
    c = pd.DataFrame([{"ISO3": z["id"], "LAT": float(z["latitude"]), "LON": float(z["longitude"])} for z in r[1] if z["latitude"]]).set_index("ISO3")
    c.loc["TWN"] = [25.03, 121.56]                                    # Taipéi (el Banco Mundial no lista a Taiwán)
    lat0, lon0 = np.radians(c.loc["PRY"])
    la, lo = np.radians(c["LAT"]), np.radians(c["LON"])
    c["DIST_KM"] = 6371 * 2 * np.arcsin(np.sqrt(np.sin((la - lat0) / 2) ** 2 + np.cos(la) * np.cos(lat0) * np.sin((lo - lon0) / 2) ** 2))
    d = pd.DataFrame({"IMPORTA_MUNDO_USD": M}).join(c[["DIST_KM"]], how="inner").drop(index="PRY", errors="ignore")
    d = d[d["IMPORTA_MUNDO_USD"] > 0]
    d["PARAGUAY_LE_VENDE_USD"] = X.reindex(d.index).fillna(0)
    d["FRONTERA"] = d.index.isin(["ARG", "BRA", "BOL"]).astype(int)
    espanol = "ARG BOL CHL COL CRI CUB DOM ECU SLV GTM HND MEX NIC PAN PER ESP URY VEN GNQ PRI".split()
    d["IDIOMA_ESPANOL"] = d.index.isin(espanol).astype(int)
    Z = sm.add_constant(pd.DataFrame({"lnM": np.log(d["IMPORTA_MUNDO_USD"]), "lnD": np.log(d["DIST_KM"]),
                                      "FRONTERA": d["FRONTERA"], "IDIOMA": d["IDIOMA_ESPANOL"]}))
    m = sm.GLM(d["PARAGUAY_LE_VENDE_USD"], Z, family=sm.families.Poisson()).fit(cov_type="HC1")
    d["ESPERABLE_USD"] = m.predict(Z)
    d["REAL_SOBRE_ESPERABLE"] = d["PARAGUAY_LE_VENDE_USD"] / d["ESPERABLE_USD"]
    d["PAIS"] = [nombre_es(i) for i in d.index]
    guardar(d.rename_axis("ISO3").reset_index(), "gravedad_paraguay")
    guardar(pd.DataFrame({"VARIABLE": m.params.index, "COEFICIENTE": m.params.values.round(3), "EE_ROBUSTO": m.bse.values.round(3),
                          "P": m.pvalues.values.round(4)}), "gravedad_paraguay_coeficientes")
    v = d[(d["ESPERABLE_USD"] >= 5e6) | (d["PARAGUAY_LE_VENDE_USD"] >= 5e6)]
    w = pd.DataFrame({"Pais": v["PAIS"], "Esperable (mill. USD anuales)": (v["ESPERABLE_USD"] / 1e6).round(1),
                      "Le vende Paraguay (mill. USD anuales)": (v["PARAGUAY_LE_VENDE_USD"] / 1e6).clip(lower=0.1).round(1),
                      "Real / esperable": v["REAL_SOBRE_ESPERABLE"].round(2)})
    b = d.set_index("PAIS")
    pct = lambda n: f"{100 * b.loc[n, 'REAL_SOBRE_ESPERABLE']:.0f}%"
    return grafico("gravedad", "d3-scatter-plot",
                   f"México, Perú y Colombia le compran a Paraguay entre el {pct('México')} y el {pct('Colombia')} de lo esperable por "
                   f"su tamaño y su distancia; Taiwán, Rusia e Israel, muchas veces más",
                   w, {"intro": "Cada círculo es un país (promedio 2022–2024, escala logarítmica). Horizontal: lo que Paraguay «debería» "
                                "venderle según un <b>modelo de gravedad</b> (tamaño de su mercado, distancia a Asunción, frontera e idioma). "
                                "Vertical: lo que le vende de verdad. Arriba de la diagonal, Paraguay vende más de lo esperable; abajo, menos.",
                       "number-format": "0,0.[0]", "source-name": "DNIT (exportaciones de origen paraguayo), Atlas of Economic Complexity "
                       "(importaciones de cada país) y Banco Mundial (coordenadas de las capitales), cálculo propio"},
                   {"x-axis": {"range": ["0.5", "10000"], "log": True, "ticks": ["1", "10", "100", "1000", "10000"]}, "y-axis": {"range": ["0.1", "10000"], "log": True, "ticks": ["0.1", "1", "10", "100", "1000", "10000"]},
                    "base-color": "#a4546b", "show-color-key": False, "fixed-size": 6, "size": "fixed", "opacity": 0.75,
                    "outlines": True, "auto-labels": False,
                    "add-labels": ["Brasil", "Chile", "Estados Unidos", "México", "Perú", "Colombia", "Taiwán", "Rusia",
                                   "Israel", "Países Bajos", "China", "Uruguay"],
                    "custom-lines": "0.5,0.5,10000,10000 @color:#888 @width:1 @dashed",
                    "tooltip": {"title": "{{ pais }}", "enabled": True, "sticky": True,
                                "body": "Le vende Paraguay: USD {{ le_vende_paraguay_mill_usd_anuales }} mill.<br>"
                                        "Esperable: USD {{ esperable_mill_usd_anuales }} mill.<br>Real / esperable: {{ real_esperable }}"}},
                   "Modelo de Poisson (PPML) con los 205 países con datos, incluidos los que no le compran nada a Paraguay. Es una "
                   "referencia, no una meta: no mide aranceles, cupos ni permisos sanitarios, que explican buena parte de las "
                   "diferencias (por ejemplo, la carne paraguaya no entra a China). Los países lejos de la diagonal lo están con distintas "
                   "versiones del modelo; Bolivia y España no, por eso no se destacan. Los países en 0,1 no le compraron nada a Paraguay.",
                   extra={"axes": {"x": "Esperable (mill. USD anuales)", "y": "Le vende Paraguay (mill. USD anuales)", "labels": "Pais"}})


GRUPOS_GRAVEDAD = {"Carne bovina": ["0201", "0202", "0206"], "Complejo sojero": ["1201", "1507", "2304"],
                   "Cereales": ["1001", "1005", "1006"], "Cables eléctricos": ["8544"]}


def comtrade_espejo(sa4, anios=(2022, 2023, 2024)):
    """Lo que todos los países declaran haberle exportado a cada país (datos «espejo» de UN Comtrade, con la clave de suscripción
    que el proxy agrega). Sirve también para los países que no informan sus importaciones, como Rusia desde 2022 o Taiwán."""
    import time
    h = {"Ocp-Apim-Subscription-Key": os.environ.get("COMTRADE_KEY", "proxy-injected")}
    filas = []
    for anio in anios:
        for cmd in sa4:
            for intento in range(4):
                r = requests.get("https://comtradeapi.un.org/data/v1/get/C/A/HS", headers=h, timeout=300,
                                 params={"period": anio, "partner2Code": "0", "motCode": "0", "customsCode": "C00", "cmdCode": cmd,
                                         "flowCode": "X", "includeDesc": "false"})
                if r.status_code == 200:
                    break
                time.sleep(10)
            r.raise_for_status()
            filas += [{"EXPORTADOR": x["reporterCode"], "IMPORTADOR": x["partnerCode"], "AÑO": x["refYear"], "SA4": x["cmdCode"],
                       "VALOR": x["primaryValue"]} for x in r.json().get("data", []) if x["partnerCode"] != 0]
            time.sleep(2)
    f = pd.DataFrame(filas)
    otros = {842: "USA", 251: "FRA", 579: "NOR", 757: "CHE", 699: "IND", 490: "TWN", 711: "ZAF", 381: "ITA"}
    f["ISO3"] = [otros.get(n) or getattr(pycountry.countries.get(numeric=f"{n:03d}"), "alpha_3", None) for n in f["IMPORTADOR"]]
    return f.dropna(subset=["ISO3"])


def gravedad_sectores(datos):
    """Modelo de gravedad por sector: el mismo de gravedad(), con el mercado de cada país medido por lo que importa de ese
    sector (espejo de Comtrade). Se prueba en tres versiones; un país se destaca solo si el resultado es parecido en las tres."""
    import numpy as np
    import statsmodels.api as sm
    g = pd.read_csv(SALIDA / "gravedad_paraguay.csv").set_index("ISO3")
    inv = {k: n for n, l in GRUPOS_GRAVEDAD.items() for k in l}
    esp = comtrade_espejo(list(inv))
    esp["GRUPO"] = esp["SA4"].astype(str).str.zfill(4).map(inv)
    guardar(esp, "comtrade_espejo_sectores")
    M = esp.groupby(["ISO3", "GRUPO", "AÑO"])["VALOR"].sum().groupby(["ISO3", "GRUPO"]).mean().unstack()
    x = exportaciones_dnit(range(2022, 2025), cols=("AÑO", "SE_CUENTA", "PAIS ORIGEN", "PAIS PROCEDENCIA/DESTINO", "POSICION", "FOB DOLAR"))
    x["GRUPO"] = x["SA6"].str[:4].map(inv)
    x = x.dropna(subset=["GRUPO"])
    x["ISO3"] = [getattr(pycountry.countries.get(alpha_2=i), "alpha_3", None) for i in codigo_pais(x["PAIS PROCEDENCIA/DESTINO"])]
    X = (x.groupby(["ISO3", "GRUPO"])["FOB DOLAR"].sum() / 3).unstack().fillna(0)
    salida = []
    for grupo in GRUPOS_GRAVEDAD:
        d = g[["PAIS", "DIST_KM", "FRONTERA", "IDIOMA_ESPANOL"]].join(M[grupo].rename("MERCADO_USD"), how="inner").dropna()
        d = d[d["MERCADO_USD"] > 0]
        d["PARAGUAY_LE_VENDE_USD"] = X.reindex(d.index)[grupo].fillna(0) if grupo in X else 0
        Z = sm.add_constant(pd.DataFrame({"lnM": np.log(d["MERCADO_USD"]), "lnD": np.log(d["DIST_KM"]),
                                          "FRONTERA": d["FRONTERA"], "IDIOMA": d["IDIOMA_ESPANOL"]}))
        y = d["PARAGUAY_LE_VENDE_USD"]
        p1 = sm.GLM(y, Z, family=sm.families.Poisson()).fit().predict(Z)
        p2 = sm.GLM(y, Z[["const", "lnM", "lnD"]], family=sm.families.Poisson()).fit().predict(Z[["const", "lnM", "lnD"]])
        s_ = ~d.index.isin(["ARG", "BRA"])
        p3 = sm.GLM(y[s_], Z[s_], family=sm.families.Poisson()).fit().predict(Z)
        r = pd.DataFrame({"R1": y / p1, "R2": y / p2, "R3": y / p3})
        lo, hi = r.min(axis=1), r.max(axis=1)
        d = d.assign(GRUPO=grupo, ESPERABLE_USD=p1, REAL_SOBRE_ESPERABLE=y / p1, MIN_VERSIONES=lo, MAX_VERSIONES=hi,
                     ROBUSTO=((hi < 0.5) | (lo > 2)), POSITIVOS=int((y > 0).sum()))
        salida.append(d.reset_index())
    t = pd.concat(salida)
    guardar(t, "gravedad_paraguay_sectores")
    return t


def gravedad_carne(datos):
    t = gravedad_sectores(datos)
    c = t[t["GRUPO"] == "Carne bovina"].set_index("PAIS")
    v = c[(c["ESPERABLE_USD"] >= 3e6) | (c["PARAGUAY_LE_VENDE_USD"] >= 3e6)]
    w = pd.DataFrame({"Pais": v.index, "Esperable (mill. USD anuales)": (v["ESPERABLE_USD"] / 1e6).round(1).values,
                      "Le vende Paraguay (mill. USD anuales)": (v["PARAGUAY_LE_VENDE_USD"] / 1e6).clip(lower=0.1).round(1).values,
                      "Real / esperable": v["REAL_SOBRE_ESPERABLE"].round(2).values})
    pct = lambda n: f"{100 * c.loc[n, 'REAL_SOBRE_ESPERABLE']:.0f}%"
    veces = lambda n: f"{c.loc[n, 'REAL_SOBRE_ESPERABLE']:.0f}"
    return grafico("gravedad_carne", "d3-scatter-plot",
                   f"Carne bovina: Taiwán y Rusia compran {veces('Taiwán')} y {veces('Rusia')} veces lo esperable; Estados Unidos, el "
                   f"{pct('Estados Unidos')}, y China, Japón, Corea del Sur y México, nada",
                   w, {"intro": "Lo mismo que el modelo general, solo para la carne bovina y sus menudos (promedio 2022–2024, escala "
                                "logarítmica). Horizontal: lo que Paraguay «debería» venderle a cada país según cuánta carne compra ese país al "
                                "mundo y la distancia. Vertical: lo que le vende de verdad.",
                       "number-format": "0,0.[0]", "source-name": "DNIT (exportaciones de origen paraguayo) y UN Comtrade (lo que cada "
                       "país compra de carne, según lo que declaran los que le venden), cálculo propio"},
                   {"x-axis": {"log": True}, "y-axis": {"log": True}, "base-color": "#a4546b", "show-color-key": False,
                    "fixed-size": 6, "size": "fixed", "opacity": 0.75, "outlines": True, "auto-labels": False,
                    "add-labels": ["Taiwán", "Rusia", "Israel", "Brasil", "Estados Unidos", "China", "Corea del Sur",
                                   "México", "Hong Kong", "Italia", "Países Bajos"],
                    "custom-lines": "0.1,0.1,10000,10000 @color:#888 @width:1 @dashed",
                    "tooltip": {"title": "{{ pais }}", "enabled": True, "sticky": True,
                                "body": "Le vende Paraguay: USD {{ le_vende_paraguay_mill_usd_anuales }} mill.<br>"
                                        "Esperable: USD {{ esperable_mill_usd_anuales }} mill.<br>Real / esperable: {{ real_esperable }}"}},
                   "Partidas 0201, 0202 y 0206. Chile, el mayor comprador, es el círculo de arriba a la derecha (1,6 veces lo esperable). "
                   "Los resultados son casi iguales en tres versiones del modelo. Los países en 0,1 no le "
                   "compraron nada a Paraguay. El modelo no mide permisos sanitarios ni relaciones diplomáticas (Paraguay no tiene "
                   "relaciones con China), que explican buena parte de esas diferencias.",
                   extra={"axes": {"x": "Esperable (mill. USD anuales)", "y": "Le vende Paraguay (mill. USD anuales)", "labels": "Pais"}})


def gravedad_soja_cereales(datos):
    """Tabla con los resultados del modelo de gravedad por sector que se sostienen en las tres versiones (soja y cereales)."""
    t = pd.read_csv(SALIDA / "gravedad_paraguay_sectores.csv")
    paises = ["Chile", "Perú", "Colombia", "Ecuador", "México", "Países Bajos"]
    filas = []
    for p_ in paises:
        fila = {"País": p_}
        for g, corto in (("Complejo sojero", "Soja"), ("Cereales", "Cereales")):
            r = t[(t["GRUPO"] == g) & (t["PAIS"] == p_)].iloc[0]
            vende, esp = r["PARAGUAY_LE_VENDE_USD"] / 1e6, r["ESPERABLE_USD"] / 1e6
            fila[f"{corto}: le vende (mill. USD)"] = f"{vende:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
            fila[f"{corto}: esperable (mill. USD)"] = f"{esp:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
            q = r["REAL_SOBRE_ESPERABLE"]
            fila[f"{corto}: real / esperable"] = ("—" if not r["ROBUSTO"] else f"{q:.0f} veces" if q >= 2 else f"{100 * q:.0f}%")
        filas.append(fila)
    w = pd.DataFrame(filas)
    guardar(w, "gravedad_soja_cereales_resumen")
    cols = [c for c in w.columns if c != "País"]
    return grafico("gravedad_soja_cereales", "tables",
                   "Soja y cereales: Chile y Perú compran un tercio o menos de la soja esperable, y Colombia, Ecuador y México, nada",
                   w, {"intro": "Modelo de gravedad por sector, promedio 2022–2024: lo que Paraguay le vende a cada país y lo que «debería» "
                                "venderle según cuánto compra ese país de soja (grano, aceite y harina) o de cereales (maíz, trigo y arroz) "
                                "y su distancia. Solo se muestra el resultado cuando es parecido en tres versiones del modelo.",
                       "source-name": "DNIT (exportaciones de origen paraguayo) y UN Comtrade (lo que compra cada país), cálculo propio"},
                   {"searchable": False, "perPage": 10, "sortTable": False, "markdown": False, "striped": True,
                    "columns": {c: {"alignment": "right"} for c in cols}},
                   "—: el resultado cambia según la versión del modelo. Países Bajos compra mucha más soja de la esperable porque el puerto de Rotterdam la reparte por Europa. En cereales, "
                   "Perú compra el 6% de lo esperable y Colombia y Ecuador nada. Los cables eléctricos no se pueden "
                   "modelar: solo 11 países le compran a Paraguay, casi todo Brasil y Argentina.",
                   extra={"data": {"column-format": {c: {"type": "text"} for c in w.columns}}})


def franja_precios(datos):
    """Derecho variable (o rebaja) del Sistema Andino de Franjas de Precios para los productos marcadores que vende Paraguay,
    quincena por quincena (circulares de la Secretaría General de la CAN; tabla de python/franja_precios.py del repositorio de
    textos). Lo aplican Colombia y Ecuador también a Paraguay: los acuerdos solo rebajan el arancel fijo."""
    q = pd.read_csv(TEXTOS / "docs" / "ace59" / "tablas" / "can_franja_precios_quincenal.csv")
    q["DESDE"] = pd.to_datetime(q["VIGENCIA_DESDE"])
    q = q.dropna(subset=["DESDE"])
    q = q[q["DESDE"] >= "2020-01-01"]
    nombres = {"Soya en grano": "Soja en grano", "Aceite crudo de soya": "Aceite de soja", "Maíz amarillo": "Maíz amarillo",
               "Arroz blanco": "Arroz"}
    q = q[q["PRODUCTO"].isin(nombres)]
    w = q.pivot_table(index="DESDE", columns="PRODUCTO", values="DERECHO_VARIABLE_PCT").rename(columns=nombres)[list(nombres.values())]
    guardar(w.reset_index().rename(columns={"DESDE": "QUINCENA_DESDE"}), "franja_precios_derecho_variable")
    u = w.iloc[-1]
    w = w.reset_index().rename(columns={"DESDE": "Quincena"})
    w["Quincena"] = w["Quincena"].dt.strftime("%Y-%m-%d")
    return grafico("franja_precios", "d3-lines",
                   f"Con la franja de precios andina, Colombia y Ecuador le suman al maíz {u['Maíz amarillo']:+.0f} puntos de arancel en "
                   f"diciembre de 2026, aunque Paraguay tenga acuerdo",
                   w, {"intro": "Derecho variable (si es positivo) o rebaja (si es negativo) que se suma al arancel fijo, quincena por quincena, "
                                "en puntos porcentuales. Sube cuando el precio internacional cae y baja cuando sube. Los acuerdos de Paraguay "
                                "con Colombia (ACE 72) y Ecuador (ACE 59) solo rebajan la parte fija.",
                       "number-format": "+0;-0;0", "number-append": " pp",
                       "source-name": "Secretaría General de la Comunidad Andina, circulares del Sistema Andino de Franjas de Precios",
                       "source-url": "https://www.comunidadandina.org/sistema-andino-de-franjas-de-precios-safp/"},
                   {"labeling": "right", "custom-colors": {"Soja en grano": "#3c6e71", "Aceite de soja": "#8fb8ba",
                                                           "Maíz amarillo": "#a4546b", "Arroz": "#e0a458"},
                    "lines": {k: {"width": "style1"} for k in nombres.values()}, "interpolation": "step-after",
                    "y-grid-format": "0", "tooltip-number-format": "+0", "x-tick-format": "YYYY"},
                   "Producto marcador de cada franja (los productos vinculados, como la torta de soja, el maní o el almidón de maíz, "
                   "siguen al marcador con valores parecidos). Falta la segunda quincena de julio de 2020: la CAN no publicó esa circular. "
                   "Lo que pesa para Paraguay es poco: unos USD 2,4 millones por año en "
                   "Ecuador y 0,7 millones en Colombia (2023–2025), sobre todo maní, almidón de maíz y sésamo.",
                   extra={"data": {"column-format": {"Quincena": {"type": "date"}}}})


def mapa_gravedad(datos):
    """Mapa del modelo de gravedad: lo que Paraguay le vende a cada país comparado con lo esperable (gravedad())."""
    g = pd.read_csv(SALIDA / "gravedad_paraguay.csv")
    g = g[(g["ESPERABLE_USD"] >= 1e6) | (g["PARAGUAY_LE_VENDE_USD"] >= 1e6)].copy()   # mercados muy chicos: sin color
    cats = ["No le compra nada", "Menos de la mitad", "Entre la mitad y el doble", "Entre 2 y 5 veces", "Más de 5 veces"]
    r = g["REAL_SOBRE_ESPERABLE"]
    g["CATEGORIA"] = pd.cut(r, [-1, 0, 0.5, 2, 5, 1e9], labels=cats).astype(str)
    w = pd.DataFrame({"ISO3": g["ISO3"], "Pais": g["PAIS"], "Compara": g["CATEGORIA"],
                      "Le vende": (g["PARAGUAY_LE_VENDE_USD"] / 1e6).round(1), "Esperable": (g["ESPERABLE_USD"] / 1e6).round(1),
                      "Veces": r.round(2)})
    guardar(w, "mapa_gravedad")
    colores = dict(zip(cats, ["#6e2f42", "#d8a7b1", "#f2dde1", "#8fb8ba", "#284b63"]))
    n = w["Compara"].value_counts()
    return grafico("mapa_gravedad", "d3-maps-choropleth",
                   f"A {n.get('Menos de la mitad', 0) + n.get('No le compra nada', 0)} de {len(w)} países Paraguay les vende menos de la "
                   f"mitad de lo esperable por su tamaño y su distancia",
                   w, {"intro": "Lo que Paraguay le vende a cada país (promedio 2022–2024) comparado con lo que «debería» venderle según el "
                                "modelo de gravedad: tamaño de su mercado, distancia a Asunción, frontera e idioma. Pasá el mouse o el dedo "
                                "por un país para ver los montos.",
                       "source-name": "DNIT (exportaciones de origen paraguayo), Atlas of Economic Complexity (importaciones de cada país) "
                                      "y Banco Mundial (coordenadas de las capitales), cálculo propio"},
                   {"basemap": "world-2019", "map-key-attr": "DW_STATE_CODE",
                    "colorscale": {"enabled": True, "mode": "categorical", "map": colores, "categoryOrder": cats,
                                   "categoryLabels": {c: c for c in cats}},
                    "tooltip": {"enabled": True, "title": "{{ pais }}",
                                "body": "Le vende USD {{ FORMAT(le_vende, \"0,0.[0]\") }} millones por año; lo esperable sería "
                                        "{{ FORMAT(esperable, \"0,0.[0]\") }} millones."},
                    "legends": {"color": {"enabled": True, "title": "Lo que le vende, frente a lo esperable", "position": "above",
                                          "size": 170, "orientation": "horizontal"}}},
                   "Modelo de Poisson (PPML) con 205 países. En gris, los mercados donde lo esperable y lo vendido son menores a USD 1 "
                   "millón. Es una referencia, no una meta: no mide aranceles, cupos, permisos sanitarios ni relaciones diplomáticas.",
                   extra={"axes": {"keys": "ISO3", "values": "Compara"}})


if __name__ == "__main__":
    mapa(sys.argv[1])
    flechas(sys.argv[1])
    sobre_la_mesa(sys.argv[1])
    ahorro(sys.argv[1])
    concentracion(sys.argv[1])
    tabla_productos(sys.argv[1])
    precio_cantidad(sys.argv[1])
    aranceles_por_sector(sys.argv[1])
    competidores(sys.argv[1])
    arancel_ponderado(sys.argv[1])
    margenes(sys.argv[1])
    salto_falso(sys.argv[1])
    orientacion(sys.argv[1])
    solapamiento(sys.argv[1])
    terminos_intercambio(sys.argv[1])
    ventaja_competidores(sys.argv[1])
    ranking_productos(sys.argv[1])
    reparto_aranceles(sys.argv[1])
    apertura(sys.argv[1])
    gravedad(sys.argv[1])
    gravedad_carne(sys.argv[1])
    gravedad_soja_cereales(sys.argv[1])
    mapa_gravedad(sys.argv[1])
    franja_precios(sys.argv[1])
