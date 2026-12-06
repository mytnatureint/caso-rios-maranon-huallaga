"""Paso 5 · Eje aproximado de presa de cada derecho de generación.

Los derechos del MINEM son polígonos de área, no ejes. La ficha con coordenadas UTM del
MINEM (XLS de 2015 en crudos/centrales/minem_registro) solo trae vértices de polígono, así
que no da un eje. Regla («ubicación aproximada»):
- Eje = punto de la red del atlas de ríos libres (topología HydroRIVERS) dentro del polígono,
  sobre el tramo de mayor caudal medio (DIS_AV_CMS), en el extremo más aguas abajo de la
  parte del tramo que queda dentro del polígono.
- Si ningún tramo toca el polígono, la central está en un cauce menor que la red no
  representa (HydroRIVERS empieza en 10 km² de cuenca). Se guarda como referencia el punto
  del tramo más cercano a menos de 5 km, con su distancia, y se marca en_red = False: no
  entra como barrera en el DCI.
- Sin tramo a menos de 5 km: sin eje.
- Antes de todo: si una presa GDW está dentro del polígono o a menos de 3 km de él, el eje
  es esa presa (método «presa GDW existente»). Así una central construida, como Chaglla, no
  se cuenta dos veces como barrera.
- Caudal medio PISCO-ARNOVIC en el eje: tramo ARNOVIC de mayor caudal a menos de 2 km.

Uso: python -I p5_ejes.py <datos/crudos> <datos/procesados>
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point
from shapely.ops import nearest_points

C, P = Path(sys.argv[1]), Path(sys.argv[2])
UTM = 32718
der = gpd.read_file(P / "derechos.gpkg").to_crs(UTM)
red = gpd.read_file(P / "red_ffr.gpkg").to_crs(UTM)
gdw = gpd.read_file(P / "presas_gdw.gpkg").to_crs(UTM)
arn = gpd.read_file(C / "pisco_arnovic/red_maranon_huallaga.gpkg").to_crs(UTM)
arn["COMID"] = arn.COMID.astype(int)
arn["q"] = arn.COMID.map(pd.read_csv(P / "qmedio_comid.csv").set_index("comid").q_medio_1982_2025)
sidx = red.sindex


def extremo_abajo(linea, poligono):
    """Punto de la línea dentro del polígono más cercano al final (aguas abajo) del tramo."""
    parte = linea.intersection(poligono)
    if parte.is_empty:
        return None
    pts = [Point(c) for g in getattr(parte, "geoms", [parte]) for c in g.coords]
    return max(pts, key=linea.project)


filas = []
for d in der.itertuples():
    pol = d.geometry
    cand = red.iloc[sidx.query(pol, predicate="intersects")]
    metodo, eje, tramo = None, None, None
    gd = gdw[(gdw.distance(pol) <= 3000) & gdw.goid_tramo.notna()]
    if len(gd):
        gd = gd.assign(q=gd.goid_tramo.map(red.set_index("GOID").DIS_AV_CMS)).sort_values("q")
        tramo = red[red.GOID == int(gd.iloc[-1].goid_tramo)].iloc[0]
        eje = gd.iloc[-1].geometry
        metodo = "presa GDW existente dentro o junto al polígono"
    elif len(cand):
        tramo = cand.sort_values("DIS_AV_CMS").iloc[-1]
        lin = tramo.geometry if tramo.geometry.geom_type == "LineString" else max(tramo.geometry.geoms, key=lambda g: g.length)
        eje = extremo_abajo(lin, pol) or nearest_points(pol, lin)[1]
        metodo = "tramo de mayor caudal dentro del polígono"
    else:
        cerca = red.iloc[sidx.query(pol.buffer(5000), predicate="intersects")]
        cerca = cerca[cerca.distance(pol) <= 5000]
        if len(cerca):
            tramo = cerca.loc[cerca.distance(pol).idxmin()]
            eje = nearest_points(pol, tramo.geometry)[1]
            metodo = "fuera de la red: tramo más cercano a menos de 5 km"
    fila = {"CONCESION": d.CONCESION, "tipo": d.tipo, "definitiva": bool(d.definitiva), "mw": d.POTENCIAIN,
            "en_huallaga": bool(d.en_huallaga), "situacion": d.SITUACION, "area_km2": d.area_km2,
            "metodo": metodo or "sin tramo a menos de 5 km", "ubicacion": "aproximada",
            "en_red": bool(metodo) and not metodo.startswith("fuera")}
    if eje is not None:
        a = arn[arn.distance(eje) < 2000]
        g = gdw.distance(eje)
        fila.update({"goid_tramo": int(tramo.GOID), "dis_av_cms": float(tramo.DIS_AV_CMS),
                     "dist_eje_poligono_km": float(pol.distance(eje) / 1000),
                     "comid_arnovic": int(a.sort_values("q").iloc[-1].COMID) if len(a) else None,
                     "q_medio_arnovic": float(a.q.max()) if len(a) else None,
                     "presa_gdw_a_menos_de_3km": bool((g < 3000).any()),
                     "dist_presa_gdw_km": float(g.min() / 1000), "geometry": eje})
    filas.append(fila)
ejes = gpd.GeoDataFrame(pd.DataFrame(filas), geometry="geometry", crs=UTM).to_crs(4326)
ejes["lon"], ejes["lat"] = ejes.geometry.x.round(5), ejes.geometry.y.round(5)
ejes[ejes.geometry.notna()].to_file(P / "ejes_derechos.gpkg")
tab = ejes.drop(columns="geometry").sort_values(["definitiva", "mw"], ascending=False)
tab.to_csv(P / "ejes_derechos.csv", index=False)
defi = tab[tab.definitiva]
ctrl = {"derechos": int(len(ejes)), "con_eje": int(ejes.geometry.notna().sum()),
        "por_metodo": ejes.metodo.value_counts().to_dict(),
        "definitivas": int(len(defi)), "definitivas_con_eje": int(defi.goid_tramo.notna().sum()),
        "definitivas_por_metodo": defi.metodo.value_counts().to_dict(),
        "definitivas_con_presa_gdw": defi.loc[defi.metodo.str.startswith("presa GDW"), "CONCESION"].tolist(),
        "dist_eje_poligono_km_max": float(defi.dist_eje_poligono_km.max())}
(P / "p5_ejes_control.json").write_text(json.dumps(ctrl, ensure_ascii=False, indent=1))
print(json.dumps(ctrl, ensure_ascii=False, indent=1))
print(defi[["CONCESION", "mw", "metodo", "dis_av_cms", "q_medio_arnovic", "dist_eje_poligono_km", "dist_presa_gdw_km"]].round(1).to_string())
