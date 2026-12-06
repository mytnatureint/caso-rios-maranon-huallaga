"""Paso 4 · Artefactos de estiaje, 7Q10 e indicadores IHA básicos en los tramos de análisis.

Regla de artefacto (marca «en revisión»; el dato no se borra ni se corrige):
- Cociente diario r = Q(tramo) / Q(tramo inmediatamente aguas abajo). En una red simulada
  sin extracciones, r es estable (en Tingo María, mediana 0,71 y percentil 1 de 0,54).
- Un día queda «en revisión» si r < 0,5 × mediana de r en su mes calendario.
- Controles que no deciden pero se reportan: salto diario Q(d)/Q(d−1), valores repetidos
  exactos y la razón entre la media mensual ARNOVIC y el caudal mensual GR2M (PISCO-HyM)
  del tramo GR2M más caudaloso a menos de 5 km, en 1982–2020.
Estadísticos con la serie depurada (días «en revisión» fuera del cálculo):
- Q95 de cada mes; 15 % del caudal medio mensual (Anexo I de la R.J. 267-2019-ANA).
- 7Q10: mínimo anual de la media móvil de 7 días (solo ventanas de 7 días válidos), ajuste
  log-Pearson III, período de retorno de 10 años. Año calendario: el estiaje cae en jul-sep.
- IHA (Richter et al. 1996), cinco grupos: medianas entre años de los indicadores anuales.
  Pulsos bajos y altos con los percentiles 25 y 75 de todos los días válidos.

Uso: python -I p4_estiaje.py <datos/crudos> <datos/procesados>
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import xarray as xr
from scipy import stats

C, P = Path(sys.argv[1]), Path(sys.argv[2])
UTM = 32718
FACTOR = 0.5
ctrl1 = json.loads((P / "p1_caudal_control.json").read_text())
bruto = pd.read_csv(P / "caudal_tramos_bruto.csv", index_col="fecha", parse_dates=True)
PUNTOS = {"Huallaga · Tingo María": (-9.29601, -76.00207), "Marañón · zona de CH Chadín 2": (-6.569019, -78.166821)}

g2 = xr.open_dataset(C / "pisco_hym/mensual_maranon_huallaga.nc", decode_times=False)
g2 = g2.assign_coords(time=pd.date_range("1981-01-01", periods=g2.sizes["time"], freq="MS"))
red2 = gpd.read_file(C / "pisco_hym/red_maranon_huallaga.gpkg").to_crs(UTM)
qr_medio = g2.qr.mean("time").to_series()


def marcar(q, qa):
    r = q / qa
    med = r.groupby(r.index.month).transform("median")
    return r, med, r < FACTOR * med


def siete_q10(q):
    m7 = q.rolling(7, min_periods=7).mean()
    anual = m7.groupby(m7.index.year).min().dropna()
    x = np.log10(anual.clip(lower=1e-3))
    skew = stats.skew(x, bias=False)
    v = 10 ** stats.pearson3.ppf(0.1, skew, loc=x.mean(), scale=x.std(ddof=1))
    return float(v), anual, float(skew)


def iha(q):
    filas = []
    a = lambda g, ind, v, u: filas.append({"grupo": g, "indicador": ind, "valor": float(v), "unidad": u})
    mm = q.resample("MS").mean()
    for m in range(1, 13):
        a(1, f"caudal medio mes {m:02d}", mm[mm.index.month == m].median(), "m³/s")
    anios = q.groupby(q.index.year)
    for d in (1, 3, 7, 30, 90):
        roll = q.rolling(d, min_periods=d).mean()
        ra = roll.groupby(roll.index.year)
        a(2, f"mínimo {d} días", ra.min().median(), "m³/s")
        a(2, f"máximo {d} días", ra.max().median(), "m³/s")
    m7 = q.rolling(7, min_periods=7).mean().groupby(q.index.year).min()
    a(2, "índice de caudal base (mín. 7 días / media anual)", (m7 / anios.mean()).median(), "—")
    a(3, "día juliano del mínimo anual", anios.idxmin().map(lambda t: t.dayofyear).median(), "día")
    a(3, "día juliano del máximo anual", anios.idxmax().map(lambda t: t.dayofyear).median(), "día")
    p25, p75 = q.quantile(0.25), q.quantile(0.75)
    for nom, cond in (("bajos", q < p25), ("altos", q > p75)):
        ini = cond & ~cond.shift(1, fill_value=False)
        grp = ini.cumsum().where(cond)
        dur = grp.groupby(grp).size()
        anio_pulso = q.index[ini.values].year
        a(4, f"pulsos {nom} por año", pd.Series(1, index=anio_pulso).groupby(level=0).sum()
          .reindex(sorted(set(q.index.year)), fill_value=0).median(), "n")
        a(4, f"duración media de pulsos {nom}", dur.mean(), "días")
    dq = q.diff()
    a(5, "tasa de subida (mediana)", dq[dq > 0].groupby(dq[dq > 0].index.year).median().median(), "m³/s/día")
    a(5, "tasa de bajada (mediana)", dq[dq < 0].groupby(dq[dq < 0].index.year).median().median(), "m³/s/día")
    sg = np.sign(dq).replace(0, np.nan).ffill()
    inv = (sg != sg.shift(1)) & sg.notna() & sg.shift(1).notna()
    a(5, "inversiones por año", inv.groupby(inv.index.year).sum().median(), "n")
    return filas, float(p25), float(p75)


salida, tablas, ctrl = [], [], {"regla": f"en revisión si Q/Q_aguas_abajo < {FACTOR} × mediana mensual del cociente",
                                "tramos": {}}
for nombre, t1 in ctrl1["tramos"].items():
    q, qa = bruto[nombre], bruto[nombre + " · aguas abajo"]
    r, med, rev = marcar(q, qa)
    salto = q / q.shift(1)
    rep = q.round(4).map(q.round(4).value_counts()) >= 20
    d = pd.DataFrame({"tramo": nombre, "q": q, "q_aguas_abajo": qa, "cociente": r.round(4),
                      "umbral": (FACTOR * med).round(4), "estado": np.where(rev, "en revisión", "válido")})
    salida.append(d)
    qv = q.where(~rev)
    # GR2M
    la, lo = PUNTOS[nombre]
    p = gpd.GeoSeries(gpd.points_from_xy([lo], [la]), crs=4326).to_crs(UTM).iloc[0]
    cerca = red2[red2.distance(p) < 5000].copy()
    gr = None
    if len(cerca):
        cerca["q"] = cerca.COMID.map(qr_medio)
        cg = int(cerca.sort_values("q").iloc[-1].COMID)
        qg = g2.qr.sel(comid=cg).to_series()["1982":]
        qm = q.resample("MS").mean().reindex(qg.index)
        mes_rev = rev.resample("MS").sum().reindex(qg.index) > 0
        razon = qm / qg
        gr = {"comid_gr2m": cg, "meses_comunes": int(razon.notna().sum()),
              "razon_arnovic_gr2m_mediana_meses_sin_marca": float(razon[~mes_rev].median()),
              "razon_arnovic_gr2m_mediana_meses_con_marca": float(razon[mes_rev].median()) if mes_rev.any() else None,
              "meses_con_marca_en_periodo_gr2m": int(mes_rev.sum())}
    v7, anual7, skew = siete_q10(qv)
    filas, p25, p75 = iha(qv)
    for f in filas:
        f["tramo"] = nombre
    tablas += filas
    mm = qv.resample("MS").mean()
    clim = mm.groupby(mm.index.month).mean().reindex(range(1, 13))
    q95m = qv.groupby(qv.index.month).quantile(0.05).reindex(range(1, 13))
    ctrl["tramos"][nombre] = {
        "comid": t1["comid"], "comid_aguas_abajo": t1["comid_aguas_abajo"], "dias": int(len(q)),
        "cociente_mediana": float(r.median()), "cociente_p01": float(r.quantile(0.01)),
        "cociente_max_marcado": float(r[rev].max()) if rev.any() else None,
        "cociente_min_no_marcado": float(r[~rev & (r < r.median())].min()),
        "dias_en_revision": int(rev.sum()), "dias_bajo_40": int((q < 40).sum()),
        "dias_bajo_40_en_revision": int((rev & (q < 40)).sum()),
        "en_revision_por_anio": {int(k): int(v) for k, v in rev[rev].groupby(rev[rev].index.year).size().items()},
        "en_revision_por_mes": {int(k): int(v) for k, v in rev[rev].groupby(rev[rev].index.month).size().items()},
        "en_revision_con_salto_diario_menor_0_5": int((rev & (salto < 0.5)).sum()),
        "en_revision_con_valor_repetido_20_o_mas": int((rev & rep).sum()),
        "gr2m": gr,
        "q_medio": float(qv.mean()), "q95": float(qv.quantile(0.05)),
        "q95_mensual": [float(v) for v in q95m], "q_medio_mensual": [float(v) for v in clim],
        "ref_15pct_mensual": [float(v) * 0.15 for v in clim],
        "q_max_mes": float(clim.max()), "q_min_mes": float(clim.min()), "razon_max_min_mes": float(clim.max() / clim.min()),
        "q95_mensual_bruto": t1["q95_mensual"],
        "7q10": v7, "7q10_asimetria_log": skew, "7q10_anios": int(len(anual7)),
        "min7_anual_mediana": float(anual7.median()), "min7_anual_minimo": float(anual7.min()),
        "min7_anual_anio_minimo": int(anual7.idxmin()),
        "percentil_25": p25, "percentil_75": p75,
        "cuantiles_diarios": {f"p{int(k * 100):02d}": float(qv.quantile(k)) for k in (0.1, 0.5, 0.9)}}
pd.concat(salida).rename_axis("fecha").to_csv(P / "caudal_tramos_qc.csv")
pd.DataFrame(tablas)[["tramo", "grupo", "indicador", "valor", "unidad"]].to_csv(P / "iha_tramos.csv", index=False)
(P / "p4_estiaje_control.json").write_text(json.dumps(ctrl, ensure_ascii=False, indent=1))
for n, t in ctrl["tramos"].items():
    print(n, {k: (round(v, 2) if isinstance(v, float) else v) for k, v in t.items() if not isinstance(v, list)})
    print("  Q95 ago", round(t["q95_mensual"][7], 1), "bruto", round(t["q95_mensual_bruto"][7], 1), "15 % ago", round(t["ref_15pct_mensual"][7], 1))
