"""Datos de la app interactiva del caso 4 (solo capas con licencia que permite uso comercial).

Uso: python -I preparar_app.py <datos/procesados> <cifras.json> <salida.json>
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

P, CIF, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
cif = json.loads(CIF.read_text())
Q_MIN = 50  # m³/s: tramos que se dibujan


def lineas(g, tol):
    out = []
    for x in getattr(g.simplify(tol), "geoms", [g.simplify(tol)]):
        pts = []
        for a, b in x.coords:  # enteros en centésimas de grado (~1 km), sin puntos repetidos
            v = [round(a * 100), round(b * 100)]
            if not pts or v != pts[-1]:
                pts.append(v)
        if len(pts) > 1:
            out.append(pts)
    return out


red = gpd.read_file(P / "red_dci_segmentos.gpkg")
red = red[red.DIS_AV_CMS >= Q_MIN]
from shapely.ops import linemerge  # noqa: E402
red["qc"] = np.digitize(red.DIS_AV_CMS, [150, 500, 1500, 5000])
rios = []
for (c1, c2, c3, qc), g in red.groupby(["conectado_salida_e1", "conectado_salida_e2", "conectado_salida_e3", "qc"]):
    m = linemerge(g.geometry.explode(index_parts=False).tolist())
    rios.append({"qc": int(qc), "c": [int(c1), int(c2), int(c3)], "l": lineas(m, 0.006)})

amb = gpd.read_file(P / "ambito_ana.gpkg").to_crs(4326)
ambito = []
for r in amb.itertuples():
    g = r.geometry.simplify(0.02)
    for p in getattr(g, "geoms", [g]):
        ambito.append({"cuenca": r.cuenca, "c": [[round(a, 3), round(b, 3)] for a, b in p.exterior.coords]})

ej = gpd.read_file(P / "ejes_derechos.gpkg")
derechos = [{"n": r.CONCESION.replace("  ", " ").strip(), "tipo": r.tipo, "def": bool(r.definitiva), "mw": float(r.mw),
             "hua": bool(r.en_huallaga), "red": bool(r.en_red), "gdw": bool(r.presa_gdw_a_menos_de_3km),
             "q": None if pd.isna(r.q_medio_arnovic) else round(float(r.q_medio_arnovic)),
             "lon": round(r.lon, 4), "lat": round(r.lat, 4)} for r in ej.itertuples()]
pr = gpd.read_file(P / "presas_gdw.gpkg").to_crs(4326)
presas = [{"n": r.DAM_NAME or "Sin nombre en GDW", "pais": r.COUNTRY, "anio": int(r.YEAR_DAM) if r.YEAR_DAM > 0 else None,
           "alto": int(r.DAM_HGT_M) if r.DAM_HGT_M > 0 else None, "lon": round(r.geometry.x, 4), "lat": round(r.geometry.y, 4)}
          for r in pr.itertuples()]

q = pd.read_csv(P / "caudal_tramos_qc.csv", parse_dates=["fecha"]) if (P / "caudal_tramos_qc.csv").exists() else None
print(q.columns.tolist() if q is not None else None)
tramos = {}
for nombre, t in cif["tramos"].items():
    d = {k: t[k] for k in ["q_medio", "q95", "7q10", "razon_max_min_mes", "min7_anual_minimo", "min7_anual_anio_minimo",
                           "dias_en_revision"] if k in t}
    d.update({"q_medio_mensual": [round(v, 1) for v in t["q_medio_mensual"]], "q95_mensual": [round(v, 1) for v in t["q95_mensual"]],
              "ref15": [round(v, 1) for v in t["ref_15pct_mensual"]]})
    if q is not None:
        x = q[q.tramo == nombre].copy()
        col = "q"
        x = x[x.estado == "válido"]
        g = x.groupby(x.fecha.dt.month)[col]
        d["banda"] = {k: [round(float(v), 1) for v in g.quantile(p)] for k, p in [("p10", .1), ("p50", .5), ("p90", .9)]}
    tramos[nombre] = d
ubic = {}
for r in ej.itertuples():
    if "CHAD" in r.CONCESION and "2" in r.CONCESION:
        ubic["Marañón · zona de CH Chadín 2"] = [round(r.lon, 3), round(r.lat, 3)]
ubic["Huallaga · Tingo María"] = [-76.002, -9.296]  # estación SENAMHI 221820, referencia del tramo

dci = pd.read_csv(P / "dci_escenarios.csv").round(1).to_dict(orient="records")
d = {"rios": rios, "ambito": ambito, "derechos": derechos, "presas": presas, "tramos": tramos, "ubic_tramos": ubic,
     "dci": dci, "largo_km": cif["largo_km"], "km_bajo_presa": cif["km_aguas_abajo_de_presas"], "concesiones": cif["concesiones"]}
OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
print(OUT.stat().st_size, {k: len(json.dumps(v)) for k, v in d.items()}, len(rios), "tramos")
