"""Datos de la app «Quita una presa» (caso 4): grafo de p9, geometría por eslabón y barreras en píxeles del mapa base.

Usa la misma proyección y encuadre que preparar_mapa.py (UTM 18S, ámbito del Marañón ± 15 km, 1400 px de ancho), y su mismo
mapa base (mapa_base.png de p8b), para que las dos apps se vean iguales.
Uso: python -I preparar_barreras.py <datos> <grafo.json> <mapa_base.png> <salida.json>
"""
import base64
import json
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.ops import linemerge

D, GRAFO, PNG, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
P = D / "procesados"
UTM, ANCHO = 32718, 1400
amb = gpd.read_file(P / "ambito_ana.gpkg").set_index("cuenca").to_crs(UTM)
MAR, HUA = amb.geometry["Marañón"], amb.geometry["Huallaga"]
x0, y0, x1, y1 = MAR.bounds
x0, y0, x1, y1 = x0 - 15000, y0 - 15000, x1 + 15000, y1 + 15000
res = (x1 - x0) / ANCHO
ALTO = int(round((y1 - y0) / res))


def px(x, y):
    return [round((x - x0) / res, 1), round((y1 - y) / res, 1)]


def lineas(geom, tol):
    out = []
    geom = geom.simplify(tol)
    for ln in getattr(geom, "geoms", [geom]):
        if ln.geom_type == "LineString" and len(ln.coords) > 1:
            out.append([px(x, y) for x, y in ln.coords])
    return out


G = json.loads(GRAFO.read_text())
tr = pd.DataFrame(G["tramos"])
red = gpd.read_file(P / "red_ffr.gpkg")[["GOID", "geometry"]].merge(tr, on="GOID").to_crs(UTM)
# geometría por eslabón: una sola polilínea orientada de aguas arriba (inicio) a aguas abajo (fin),
# para poder cortar el eslabón en la fracción f donde el usuario pone una barrera nueva.
from shapely.geometry import LineString, Point  # noqa: E402
padre = {n["n"]: n["p"] for n in G["nodos"]}
crudo = {}
for esl, t in red.groupby("esl"):
    m = linemerge(t.geometry.explode(index_parts=False).tolist())
    partes = list(getattr(m, "geoms", [m]))
    crudo[str(esl)] = partes
fin_mal, multi = 0, 0
geo = {}
for esl, partes in crudo.items():
    if len(partes) > 1:  # pocas: se encadenan por cercanía de extremos
        multi += 1
        partes = sorted(partes, key=lambda g: -g.length)
        cad = list(partes[0].coords)
        resto = partes[1:]
        while resto:
            j = min(range(len(resto)), key=lambda i: min(Point(cad[-1]).distance(Point(resto[i].coords[0])), Point(cad[0]).distance(Point(resto[i].coords[-1]))))
            g = resto.pop(j)
            if Point(cad[-1]).distance(Point(g.coords[0])) <= Point(cad[0]).distance(Point(g.coords[-1])):
                cad += list(g.coords)
            else:
                cad = list(g.coords) + cad
        ln = LineString(cad)
    else:
        ln = partes[0]
    p = padre.get(esl)
    if p is not None and str(p) in crudo:
        ref = crudo[str(p)][0]
        if Point(ln.coords[0]).distance(ref) < Point(ln.coords[-1]).distance(ref):
            ln = LineString(list(ln.coords)[::-1])
            fin_mal += 1
    geo[esl] = [px(x, y) for x, y in ln.simplify(250).coords]
print("eslabones con varias partes:", multi, "· invertidos para que terminen aguas abajo:", fin_mal)

import re  # noqa: E402


def limpio(n, pais):
    partes = [x.strip() for x in n.split(" / ")]
    nombradas = [x for x in partes if not x.startswith("Presa GDW")]
    if not nombradas:
        return f"Presa sin nombre ({pais})"
    n = nombradas[0] if not any(x == "Chaglla" for x in partes) else "Chaglla"
    n = re.sub(r"\(.*?\)|\d+ MW", "", n).replace("C.H.", "").strip()
    n = re.sub(r"^CH ", "", n)
    pal = [w if re.fullmatch(r"[IVX]+|I-III", w) else w.capitalize() for w in n.split()]
    n = " ".join(pal).replace(" De ", " de ").replace(" Y ", " y ").replace("08 de", "8 de").replace("Pias", "Pías").replace("Marañon", "Marañón")
    return n + (" (presa GDW)" if len(partes) > 1 and partes[0].startswith("Presa GDW") else "")


gdw = gpd.read_file(P / "presas_gdw.gpkg").to_crs(UTM)
ejes = gpd.read_file(P / "ejes_derechos.gpkg").to_crs(UTM)
pt = pd.concat([pd.DataFrame({"goid": gdw.goid_tramo, "x": gdw.geometry.x, "y": gdw.geometry.y, "pais": gdw.COUNTRY,
                              "anio": gdw.YEAR_DAM}),
                pd.DataFrame({"goid": ejes.goid_tramo, "x": ejes.geometry.x, "y": ejes.geometry.y, "pais": "Peru", "anio": -99})])
pt = pt.dropna(subset=["goid"]).drop_duplicates("goid").set_index("goid")
for b in G["barreras"]:
    p = pt.loc[b["goid"]]
    b["xy"] = px(p.x, p.y)
    b["pais"] = "Ecuador" if p.pais == "Ecuador" else "Perú"
    b["anio"] = int(p.anio) if p.anio and p.anio > 0 else None
    b["nombre"] = limpio(b["nombre"], b["pais"])

d = {"nodos": G["nodos"], "salida": G["salida"], "esl_hua": G["esl_hua"], "barreras": G["barreras"], "geo": geo,
     "mapa": {"ancho": ANCHO, "alto": ALTO, "png": "data:image/png;base64," + base64.b64encode(PNG.read_bytes()).decode(),
              "huallaga": lineas(HUA.boundary, 400),
              # polígono del ámbito ANA del Marañón en px: la app recorta ríos y barreras igual que el relieve del explorador
              "ambito": [[px(x, y) for x, y in r.coords] for g in getattr(MAR.simplify(300), "geoms", [MAR.simplify(300)])
                         for r in [g.exterior, *g.interiors]]}}
OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
print(OUT.stat().st_size, {k: len(json.dumps(v)) for k, v in d.items()})
