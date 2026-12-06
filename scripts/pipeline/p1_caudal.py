"""Paso 1 · Caudal diario simulado (PISCO-ARNOVIC v1.1) en los tramos de análisis.

- Caudal medio de referencia por COMID: media 1991-2020 de la serie original (sirve solo
  para elegir tramos; no se usa como estadístico del caso).
- Tramo de análisis: dentro de un radio alrededor del punto de interés, el tramo de mayor
  caudal medio. Tot_Drain_ no sirve para esto porque PISCO-ARNOVIC acumula el área por región.
- Serie de trabajo: 1981 descartado (calentamiento del modelo) y negativos llevados a 0.
- También se guarda el tramo inmediatamente aguas abajo (NextDownID) de cada tramo; el
  paso 4 lo usa para marcar artefactos de estiaje.
- Estadísticos de este paso son «brutos»: todavía sin el control de artefactos del paso 4.

Uso: python -I p1_caudal.py <datos/crudos> <datos/procesados>
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import xarray as xr

C, P = Path(sys.argv[1]), Path(sys.argv[2])
P.mkdir(parents=True, exist_ok=True)
UTM = 32718
PUNTOS = {  # nombre: (lat, lon, radio de búsqueda en m, referencia del punto)
    "Huallaga · Tingo María": (-9.29601, -76.00207, 5000, "estación SENAMHI 221820 Tingo María"),
    "Marañón · zona de CH Chadín 2": (-6.569019, -78.166821, 15000, "polígono de la concesión CH Chadín 2"),
}

red = gpd.read_file(C / "pisco_arnovic/red_maranon_huallaga.gpkg").to_crs(UTM)
red["COMID"] = red.COMID.astype(int)
ds = xr.open_dataset(C / "pisco_arnovic/PISCO_ARNOVIC_diario_ambito.nc")
flow = ds.flow
qref = flow.sel(time=slice("1991", "2020")).mean("time").to_series()
qref.index = qref.index.astype(int)
qtrab = flow.sel(time=slice("1982", None)).clip(min=0).mean("time").to_series()
qtrab.index = qtrab.index.astype(int)
pd.DataFrame({"comid": qref.index, "q_medio_ref_1991_2020": qref.values,
              "q_medio_1982_2025": qtrab.reindex(qref.index).values}).to_csv(P / "qmedio_comid.csv", index=False)


def serie(comid):
    return flow.sel(comid=float(comid)).to_series()["1982":].clip(lower=0)


def resumen(q):
    mm = q.resample("MS").mean()
    clim = mm.groupby(mm.index.month).mean().reindex(range(1, 13))
    q95m = q.groupby(q.index.month).quantile(0.05).reindex(range(1, 13))
    return {"q_medio": float(q.mean()), "q95": float(q.quantile(0.05)),
            "q95_mensual": [float(v) for v in q95m], "q_medio_mensual": [float(v) for v in clim],
            "ref_15pct_mensual": [float(v) * 0.15 for v in clim],
            "q_max_mes": float(clim.max()), "q_min_mes": float(clim.min()),
            "razon_max_min_mes": float(clim.max() / clim.min()), "dias_bajo_40": int((q < 40).sum())}


series, ctrl = {}, {"periodo": ["1982-01-01", str(flow.time.values[-1])[:10]], "comid_en_red": int(len(red)),
                    "comid_huallaga": int(red.en_huallaga.sum()), "tramos": {}}
for nombre, (la, lo, radio, ref) in PUNTOS.items():
    p = gpd.GeoSeries(gpd.points_from_xy([lo], [la]), crs=4326).to_crs(UTM).iloc[0]
    cerca = red[red.distance(p) < radio].copy()
    cerca["q"] = cerca.COMID.map(qref)
    r = cerca.sort_values("q").iloc[-1]
    abajo = red[red.HydroID == r.NextDownID]
    comid_abajo = int(abajo.COMID.iloc[0]) if len(abajo) else None
    q = serie(r.COMID)
    series[nombre] = q
    if comid_abajo:
        series[nombre + " · aguas abajo"] = serie(comid_abajo)
    ctrl["tramos"][nombre] = {"punto": ref, "comid": int(r.COMID), "comid_aguas_abajo": comid_abajo,
                              "area_km2": float(r.Tot_Drain_ / 1e6), "dist_km": float(r.geometry.distance(p) / 1000),
                              "candidatos_en_radio": int(len(cerca)), **resumen(q)}
pd.DataFrame(series).rename_axis("fecha").to_csv(P / "caudal_tramos_bruto.csv")
(P / "p1_caudal_control.json").write_text(json.dumps(ctrl, ensure_ascii=False, indent=1))
for n, t in ctrl["tramos"].items():
    print(n, {k: (round(v, 1) if isinstance(v, float) else v) for k, v in t.items() if not isinstance(v, list)})
    print("  Q95 ago", round(t["q95_mensual"][7], 1), "15 % ago", round(t["ref_15pct_mensual"][7], 1))
