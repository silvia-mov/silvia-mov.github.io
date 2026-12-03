"""Página «Productos estrella», sección del azúcar: datos para descargar (CSV y Excel) y gráficos de Datawrapper.

Uso (desde la raíz del repositorio, con acceso a api.datawrapper.de y la clave de la API configurada en el entorno):
    python productos/azucar.py

Lee productos/datos/azucar_todos_los_datos.xlsx (todas las series, con sus fuentes), escribe un CSV y un Excel por cuadro
en productos/datos/ y crea o actualiza los gráficos (sus números quedan en productos/datawrapper_ids.json).
"""
import json
import os
from pathlib import Path

import pandas as pd
import requests
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill

AQUI = Path(__file__).resolve().parent
DATOS = AQUI / "datos"
IDS = AQUI / "datawrapper_ids.json"
API = "https://api.datawrapper.de/v3"
H = {"Authorization": "Bearer " + os.environ.get("DATAWRAPPER_TOKEN", "proxy-injected")}
VERDE, AZUL, ROSA, GRIS, MENTA = "#3c6e71", "#284b63", "#d8a7b1", "#8c8486", "#8fb8ba"
PUBLICAR = {"blocks": {"logo": {"enabled": False}, "embed": False, "download-pdf": False, "download-svg": False,
                       "get-the-data": True, "download-image": True}, "autoDarkMode": True}
X = pd.read_excel(DATOS / "azucar_todos_los_datos.xlsx", sheet_name=None)


def guardar(df, nombre):
    """Cada cuadro en CSV y en Excel (encabezado en verde azulado claro, columnas a medida)."""
    df.to_csv(DATOS / f"{nombre}.csv", index=False, encoding="utf-8-sig")
    ruta = DATOS / f"{nombre}.xlsx"
    df.to_excel(ruta, index=False)
    wb = load_workbook(ruta); ws = wb.active
    for c in ws[1]:
        c.font = Font(bold=True, color="3A3536"); c.fill = PatternFill("solid", fgColor="DCE6E7")
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = min(60, max(10, max(len(str(c.value or "")) for c in col) + 2))
    wb.save(ruta)


def grafico(clave, tipo, titulo, df, describe, visualize, notas="", datos=None):
    ids = json.loads(IDS.read_text()) if IDS.exists() else {}
    if clave not in ids:
        r = requests.post(f"{API}/charts", headers=H, json={"title": titulo, "type": tipo}, timeout=60)
        r.raise_for_status()
        ids[clave] = r.json()["id"]
        IDS.write_text(json.dumps(ids, indent=1, ensure_ascii=False))
    cid = ids[clave]
    requests.put(f"{API}/charts/{cid}/data", headers={**H, "Content-Type": "text/csv"},
                 data=df.to_csv(index=False).encode("utf-8"), timeout=60).raise_for_status()
    meta = {"describe": {"byline": "", **describe}, "annotate": {"notes": notas},
            "visualize": {"dark-mode-invert": True, "show-tooltips": True} | visualize, "publish": PUBLICAR}
    if datos:
        meta["data"] = datos
    requests.patch(f"{API}/charts/{cid}", headers=H, timeout=60,
                   json={"title": titulo, "type": tipo, "language": "es-AR", "metadata": meta}).raise_for_status()
    requests.post(f"{API}/charts/{cid}/publish", headers=H, timeout=120).raise_for_status()
    print(clave, f"https://datawrapper.dwcdn.net/{cid}/")
    return cid


def fuente(nombre, url):
    return {"source-name": nombre, "source-url": url}


def produccion():
    g = X["G1_produccion_MIC"].copy()
    # 2023: solo hay total; la UIP y el Centro Azucarero estiman 52% orgánica
    g.loc[g["Año"] == 2023, "Azúcar orgánica (t)"] = round(g.loc[g["Año"] == 2023, "Total (t)"] * 0.52)
    g.loc[g["Año"] == 2023, "Azúcar blanca (t)"] = g["Total (t)"] - g["Azúcar orgánica (t)"]
    w = pd.DataFrame({"Año": g["Año"].map(lambda a: "2023*" if a == 2023 else str(a)),
                      "Orgánica": (g["Azúcar orgánica (t)"] / 1000).round(1),
                      "Convencional (blanca)": (g["Azúcar blanca (t)"] / 1000).round(1)})
    guardar(g, "azucar_produccion")
    return grafico("produccion", "stacked-column-chart",
                   "Al menos la mitad del azúcar que produce el Paraguay es orgánico", w,
                   {"intro": "Producción de azúcar por tipo, miles de toneladas.", "number-format": "0,0.0", "number-append": " mil t",
                    **fuente("MIC (solicitudes de acceso a la información pública 57844 y 65699); UIP y Centro Azucarero (2023)",
                             "https://informacionpublica.paraguay.gov.py")},
                   {"custom-colors": {"Orgánica": VERDE, "Convencional (blanca)": ROSA}, "show-color-key": True,
                    "grid-lines": "show", "y-grid-format": "0,0", "tooltip-number-format": "0,0.0"},
                   "No hay datos de 2022. * 2023: total de la UIP y el Centro Azucarero, que estiman 52% orgánica.", {"transpose": True, "column-format": {"Año": {"type": "text"}}})


def exportaciones():
    g = X["G2_export_BCP"].copy()
    w = pd.DataFrame({"Año": g["Año"].astype(str).str.replace(" (ene-sep)", "*", regex=False),
                      "Estados Unidos": g["EEUU (mill. USD FOB)"], "Resto del mundo": g["Resto del mundo (mill. USD FOB)"]})
    guardar(g, "azucar_exportaciones")
    return grafico("exportaciones", "stacked-column-chart",
                   "Estados Unidos explica la caída del azúcar exportado y también la recuperación de 2026", w,
                   {"intro": "Exportaciones de azúcar del Paraguay (NCM 1701) por destino, millones de USD FOB.", "number-format": "0,0.0",
                    "number-prepend": "USD ", "number-append": " mill.", **fuente("BCP (SICEX)", "https://www.bcp.gov.py")},
                   {"custom-colors": {"Estados Unidos": AZUL, "Resto del mundo": ROSA}, "show-color-key": True,
                    "grid-lines": "show", "y-grid-format": "0", "tooltip-number-format": "0,0.0"},
                   "* 2026: enero a septiembre.", {"transpose": True, "column-format": {"Año": {"type": "text"}}})


def arancel_por_via():
    g = X["G3_arancel_por_via"].copy()
    nombres = ["Cuota propia, crudo con certificado (CQE)", "Cuota de azúcar especial (orgánico)", "Fuera de cuota, crudo",
               "Fuera de cuota, refinado u orgánico", "Fuera de cuota, crudo: propuesta de USTR", "Fuera de cuota, refinado u orgánico: propuesta de USTR"]
    w = pd.DataFrame({"Vía de entrada": nombres, "USD por tonelada": g["Arancel (USD por t)"].round(0),
                      "% del precio de exportación": g["% del precio FOB (0,71 USD/kg)"]})
    guardar(g, "azucar_arancel_por_via")
    return grafico("arancel_por_via", "d3-bars",
                   "Fuera de cuota, el arancel se lleva la mitad del precio; con la propuesta de EEUU, más que el precio entero", w,
                   {"intro": "Arancel de EEUU por tonelada de azúcar paraguayo según la vía de entrada. El precio de exportación "
                             "promedio fue de unos USD 710 por tonelada.", "number-format": "0,0", "number-prepend": "USD ",
                    **fuente("USITC (HTS 2026, caps. 17 y 99); USTR (Federal Register 2026-24231)", "https://hts.usitc.gov")},
                   {"base-color": VERDE, "custom-colors": {nombres[4]: ROSA, nombres[5]: ROSA},
                    "show-values": True, "value-label-format": "0,0", "sort-bars": False},
                   "En rosa, la propuesta de USTR del 25/11/2026, que todavía no rige. Pasá el mouse por cada barra para ver "
                   "qué parte del precio de exportación representa el arancel.")


def eeuu_por_via():
    g = X["G4_EEUU_por_via_Census"].copy()
    w = pd.DataFrame({"Año": g["Año"].astype(str).str.replace(" (ene-sep)", "*", regex=False),
                      "Orgánico, cuota de azúcar especial": g.iloc[:, 1], "Orgánico crudo, cuota propia con CQE": g.iloc[:, 2],
                      "Orgánico fuera de cuota": g.iloc[:, 3], "Convencional y otros": g.iloc[:, 4]})
    guardar(g, "azucar_eeuu_por_via")
    return grafico("eeuu_por_via", "stacked-column-chart",
                   "En 2026, casi todo el azúcar paraguayo entró a EEUU fuera de cuota", w,
                   {"intro": "Importaciones de EEUU desde el Paraguay por vía de entrada, millones de USD.", "number-format": "0,0.0",
                    "number-prepend": "USD ", "number-append": " mill.",
                    **fuente("U.S. Census Bureau, International Trade API (HTS 10 dígitos)", "https://api.census.gov/data/timeseries/intltrade/imports/hs")},
                   {"custom-colors": {"Orgánico, cuota de azúcar especial": VERDE, "Orgánico crudo, cuota propia con CQE": MENTA,
                                      "Orgánico fuera de cuota": ROSA, "Convencional y otros": GRIS},
                    "show-color-key": True, "grid-lines": "show", "y-grid-format": "0", "tooltip-number-format": "0,0.0"},
                   "* 2026: enero a septiembre. Fuera de cuota: 0,3% del valor en 2020, 37% en 2025 y 89% en 2026.", {"transpose": True, "column-format": {"Año": {"type": "text"}}})


def participacion():
    g = X["G5_particip_FAOSTAT"].copy()
    w = g[["Año", "Paraguay (%)", "Brasil (%)", "Colombia (%)", "Argentina (%)"]].copy()
    w.columns = ["Año", "Paraguay", "Brasil", "Colombia", "Argentina"]
    w["Año"] = w["Año"].astype(str)
    guardar(g, "azucar_participacion_eeuu")
    return grafico("participacion", "d3-lines",
                   "El Paraguay perdió peso en el azúcar refinado que compra EEUU", w,
                   {"intro": "Participación de cada país en el valor del azúcar refinado que importa EEUU (%).", "number-format": "0.0",
                    "number-append": "%", **fuente("FAOSTAT, matriz detallada del comercio", "https://www.fao.org/faostat/es/#data")},
                   {"custom-colors": {"Paraguay": VERDE, "Brasil": AZUL, "Colombia": ROSA, "Argentina": GRIS},
                    "lines": {"Paraguay": {"width": "style2", "symbols": {"enabled": True, "on": "every", "style": "fill"}}},
                    "labeling": "right", "label-colors": True, "label-margin": 90, "y-grid-format": "0", "tooltip-number-format": "0.0",
                    "x-tick-format": "YYYY", "tooltip-x-format": "YYYY", "interpolation": "linear"},
                   "Otros proveedores grandes en 2024: México (20,7%) y Guatemala (12,9%).")


def margen():
    g = X["G6_margen_relativo"].copy()
    esc = ["2024, sin recargos", "Aranceles IEEPA (nov-2025)", "Sección 122 (feb–jul 2026)", "Desde el 24/07/2026", "Propuesta de USTR (no vigente)"]
    w = pd.DataFrame({"Escenario": esc, "USD por tonelada": g["Margen relativo (USD/t)"].round(0),
                      "% del precio": g["Margen relativo (% del precio PY)"]})
    guardar(g, "azucar_margen_relativo")
    ap = X["T_margen_aranceles_pais"].copy()
    guardar(ap, "azucar_arancel_por_pais")
    return grafico("margen", "column-chart",
                   "Desde julio de 2026, el Paraguay paga USD 147 menos por tonelada que sus competidores", w[["Escenario", "USD por tonelada"]],
                   {"intro": "Margen de preferencia relativo del Paraguay en el azúcar orgánico fuera de cuota (HTS 1701.99.50.15): "
                             "arancel promedio de los competidores menos el del Paraguay, en USD por tonelada. Arriba de 0, el "
                             "Paraguay paga menos.", "number-format": "0,0", "number-prepend": "USD ",
                    **fuente("Cálculo propio con U.S. Census Bureau, USITC y USTR; método de Fugazza y Nicita (2011) y Porto (2023)",
                             "https://github.com/silvia-mov")},
                   {"base-color": VERDE, "negativeColor": {"enabled": True, "value": ROSA}, "valueLabels": {"show": "always", "format": "0,0"},
                    "show-values": True, "value-label-format": "0,0", "grid-lines": "show", "y-grid-format": "0"},
                   "Competidores ponderados por lo que le vendieron a EEUU en 2025–2026: Brasil 47%, Argentina 36%, Colombia 12%, "
                   "otros 5%. La propuesta de USTR todavía no rige.")


def tablas():
    guardar(X["T_destinos_2025"].assign(País=["Estados Unidos", "Suiza", "Alemania", "Canadá", "Países Bajos", "Francia", "Perú", "Bélgica"]),
            "azucar_destinos_2025")
    guardar(X["T_cuota_y_uso"], "azucar_cuota_y_uso")
    guardar(X["T_aranceles_adicionales"], "azucar_aranceles_adicionales")


if __name__ == "__main__":
    tablas()
    produccion()
    exportaciones()
    arancel_por_via()
    eeuu_por_via()
    participacion()
    margen()
