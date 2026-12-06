"""Paso 9a · Altitud de cada eslabón de la red de p9 (para el hábitat de tierras bajas del PCI).

Altitud del punto medio de cada tramo HydroRIVERS en el DEM Copernicus GLO-30 (90 m); la del eslabón es la
media ponderada por largo. Tramos sin dato (fuera del DEM) toman la del eslabón vecino aguas abajo en p9.
Uso: python -I p9a_altitud_eslabones.py <datos/crudos> <datos/procesados>
"""
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio

C, P = Path(sys.argv[1]), Path(sys.argv[2])
tr = pd.read_csv(P / "riverconn_tramos.csv")[["GOID", "esl"]]
red = gpd.read_file(P / "red_ffr.gpkg")[["GOID", "LENGTH_KM", "geometry"]].merge(tr, on="GOID")
with rasterio.open(C / "dem/Copernicus_GLO30_remuestreado_90m_maranon_huallaga.tif") as s:
    mid = red.to_crs(s.crs).geometry.interpolate(0.5, normalized=True)
    z = np.array([v[0] for v in s.sample(list(zip(mid.x, mid.y)))], float)
    z[(z == s.nodata) | (z < -100)] = np.nan
red["z"] = z
e = red.dropna(subset=["z"]).groupby("esl").apply(lambda t: np.average(t.z, weights=t.LENGTH_KM), include_groups=False)
out = pd.DataFrame({"esl": sorted(tr.esl.unique())})
out["altitud_m"] = out.esl.map(e)
print("tramos sin altitud:", int(red.z.isna().sum()), "de", len(red), "· eslabones sin altitud:", int(out.altitud_m.isna().sum()))
out.to_csv(P / "riverconn_eslabon_altitud.csv", index=False)
print(out.altitud_m.describe().round(0).to_dict())
