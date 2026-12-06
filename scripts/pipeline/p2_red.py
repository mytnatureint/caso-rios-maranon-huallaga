"""Paso 2 · Ámbito, red de ríos y tramos aguas abajo de presas existentes.

- Ámbito oficial: unidades hidrográficas ANA con código 498* (Marañón) y 4984* (Huallaga).
  Geometrías reparadas con make_valid.
- Red: tramos del atlas de ríos libres (Grill et al. 2019, topología HydroRIVERS) que tocan la
  cuenca HydroBASINS PFAF 62298, que incluye los aportes desde Ecuador.
- Clase CSI del atlas: libre si CSI >= 95, medio si 75 <= CSI < 95, alterado si CSI < 75.
- El CSI de 2019 no incluye Chaglla (2016). Por eso, desde cada presa GDW del Perú se toma
  el tramo de mayor caudal a menos de 2 km y se marca como «bajo presa» todo el recorrido
  aguas abajo por NDOID.
- Longitudes en EPSG:32718, sobre tramos con caudal medio >= 10 m³/s, recortados al ámbito ANA.

Uso: python -I p2_red.py <datos/crudos> <datos/procesados>
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

C, P = Path(sys.argv[1]), Path(sys.argv[2])
UTM = 32718

uh = gpd.read_file(C / "limites/ana_geosnirh/unidades_hidrograficas_ANA.geojson")
uh["geometry"] = uh.geometry.make_valid()
MAR = uh[uh.CODIGO.str.startswith("498")].union_all()
HUA = uh[uh.CODIGO.str.startswith("4984")].union_all()
amb = gpd.GeoDataFrame({"cuenca": ["Marañón", "Huallaga"]}, geometry=[MAR, HUA], crs=uh.crs).to_crs(4326)
amb.to_file(P / "ambito_ana.gpkg")
hb = gpd.read_file(C / "limites/ambito_hydrobasins.gpkg", layer="maranon").to_crs(4326)
hbh = gpd.read_file(C / "limites/ambito_hydrobasins.gpkg", layer="huallaga").to_crs(4326)

ffr = gpd.read_file(C / "free_flowing/ffr_tramos_completos_ambito.gpkg").to_crs(4326)
ffr = ffr[ffr.intersects(hb.union_all())].copy()
ffr["clase_csi"] = np.select([ffr.CSI >= 95, ffr.CSI >= 75], ["libre", "medio"], "alterado")

gdw = gpd.read_file(C / "centrales/gdw_maranon_huallaga.gpkg").to_crs(4326)
gdw = gdw[gdw.within(hb.union_all().buffer(0.02))]
ffr_u = ffr.to_crs(UTM)
siguiente = dict(zip(ffr.GOID, ffr.NDOID))
abajo, presa_goid = set(), {}
for _, d in gdw.to_crs(UTM).iterrows():
    cerca = ffr_u[ffr_u.distance(d.geometry) < 2000]
    if cerca.empty:
        presa_goid[int(d.GDW_ID)] = None
        continue
    g = int(cerca.sort_values("DIS_AV_CMS").iloc[-1].GOID)
    presa_goid[int(d.GDW_ID)] = g
    if d.COUNTRY != "Peru":
        continue
    while g in siguiente and g not in abajo:
        abajo.add(g)
        g = siguiente[g]
ffr["bajo_presa"] = ffr.GOID.isin(abajo)
gdw["goid_tramo"] = gdw.GDW_ID.map(presa_goid)
gdw[["GDW_ID", "DAM_NAME", "RES_NAME", "RIVER", "COUNTRY", "YEAR_DAM", "DAM_HGT_M", "CAP_MCM", "goid_tramo", "geometry"]].to_file(P / "presas_gdw.gpkg")
cols = ["GOID", "NDOID", "NUOID", "LENGTH_KM", "DIS_AV_CMS", "UPLAND_SKM", "RIV_ORD", "CSI", "clase_csi", "bajo_presa", "geometry"]
ffr[cols].to_file(P / "red_ffr.gpkg")
peru = ffr[cols].clip(MAR)
peru["en_huallaga"] = peru.intersects(HUA)
peru.to_file(P / "red_ffr_ambito_ana.gpkg")

largo = {}
for nombre, geom in (("Marañón", MAR), ("Huallaga", HUA)):
    t = peru[peru.intersects(geom) & (peru.DIS_AV_CMS >= 10)].clip(geom).to_crs(UTM)
    km = t.geometry.length / 1000
    largo[nombre] = {k: float(km[t.clase_csi == k].sum()) for k in ("libre", "medio", "alterado")}
    largo[nombre]["bajo_presa"] = float(km[t.bajo_presa].sum())
grandes = peru[peru.bajo_presa & (peru.DIS_AV_CMS >= 10)].to_crs(UTM)
ctrl = {"tramos_red_hydrobasins": int(len(ffr)), "tramos_en_ambito_ana": int(len(peru)),
        "area_ambito_km2": {n: float(g.area / 1e6) for n, g in zip(amb.cuenca, amb.to_crs(UTM).geometry)},
        "largo_km_q10": largo, "km_aguas_abajo_de_presas": float(grandes.length.sum() / 1000),
        "presas_gdw": [{"gdw_id": int(r.GDW_ID), "nombre": r.DAM_NAME or r.RES_NAME, "pais": r.COUNTRY, "anio": r.YEAR_DAM,
                        "goid_tramo": None if pd.isna(r.goid_tramo) else int(r.goid_tramo)} for r in gdw.itertuples()],
        "presas_gdw_peru": int((gdw.COUNTRY == "Peru").sum())}
(P / "p2_red_control.json").write_text(json.dumps(ctrl, ensure_ascii=False, indent=1, default=str))
print(json.dumps(ctrl, ensure_ascii=False, indent=1, default=str))
