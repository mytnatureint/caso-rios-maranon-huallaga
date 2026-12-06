"""Paso 6 · Índice de conectividad dendrítica (DCI) con y sin proyectos.

- Red: tramos del atlas de ríos libres (topología HydroRIVERS, GOID → NDOID) de la cuenca
  HydroBASINS 62298, que incluye los aportes desde Ecuador.
- Cuencas: Marañón = todo lo que drena al tramo de mayor caudal de la cuenca 62298 (antes de
  la confluencia con el Ucayali); Huallaga = todo lo que drena al tramo de mayor caudal cuyo
  centro cae en la cuenca HydroBASINS 622984.
- Barrera: en el extremo aguas abajo de su tramo, impasable (paso = 0). Tres escenarios:
  E1 presas GDW existentes (Perú y Ecuador); E2 = E1 + ejes aproximados de las concesiones
  definitivas; E3 = E1 + ejes de todos los derechos de generación (definitivas, autorizaciones
  e informantes) cuyo polígono toca la red. Los ejes vienen del paso 5 y son ubicaciones
  aproximadas; los derechos fuera de la red (en_red = False) no entran.
- DCI potamódromo = 100 × Σ (L_i / L)², con L_i el largo de cada segmento entre barreras.
  DCI diádromo = 100 × L_0 / L, con L_0 el segmento conectado a la salida de la cuenca
  (Cote et al. 2009). Largo = LENGTH_KM del atlas; la red completa, sin umbral de caudal.
- El DCI no es el CSI del atlas: el CSI de 2019 resume varias presiones; el DCI mide solo la
  fragmentación por barreras.

Uso: python -I p6_dci.py <datos/crudos> <datos/procesados>
"""
import json
import sys
from collections import defaultdict, deque
from pathlib import Path

import geopandas as gpd
import pandas as pd

C, P = Path(sys.argv[1]), Path(sys.argv[2])
red = gpd.read_file(P / "red_ffr.gpkg")
gdw = gpd.read_file(P / "presas_gdw.gpkg")
ejes = gpd.read_file(P / "ejes_derechos.gpkg")
hbh = gpd.read_file(C / "limites/ambito_hydrobasins.gpkg", layer="huallaga").to_crs(4326).union_all()

largo = dict(zip(red.GOID, red.LENGTH_KM))
arriba = defaultdict(list)
for g, n in zip(red.GOID, red.NDOID):
    arriba[n].append(g)
sal_mar = int(red.sort_values("DIS_AV_CMS").iloc[-1].GOID)
cent = red.geometry.representative_point()
sal_hua = int(red[cent.within(hbh)].sort_values("DIS_AV_CMS").iloc[-1].GOID)

b_gdw = set(gdw.goid_tramo.dropna().astype(int))
ejes = ejes[ejes.en_red == 1]
b_def = set(ejes.loc[ejes.definitiva == 1, "goid_tramo"].dropna().astype(int))
b_all = set(ejes.goid_tramo.dropna().astype(int))
ESC = {"E1 · presas existentes (GDW)": b_gdw, "E2 · existentes + concesiones definitivas": b_gdw | b_def,
       "E3 · existentes + todos los derechos": b_gdw | b_all}


def segmentos(salida, barreras):
    seg, cola, n = {salida: 0}, deque([salida]), 0
    while cola:
        r = cola.popleft()
        for c in arriba.get(r, []):
            if c in barreras:
                n += 1
                seg[c] = n
            else:
                seg[c] = seg[r]
            cola.append(c)
    return seg


filas, segs = [], {}
for cuenca, salida in (("Marañón", sal_mar), ("Huallaga", sal_hua)):
    for esc, bar in ESC.items():
        seg = segmentos(salida, bar)
        s = pd.Series({g: largo[g] for g in seg}).groupby(pd.Series(seg)).sum()
        L = s.sum()
        efectivas = len([g for g in seg if g in bar and g != salida])
        filas.append({"cuenca": cuenca, "escenario": esc, "barreras_en_red": efectivas, "segmentos": int(len(s)),
                      "largo_red_km": float(L), "dci_potamodromo": float(100 * ((s / L) ** 2).sum()),
                      "dci_diadromo": float(100 * s.loc[0] / L), "segmento_mayor_pct": float(100 * s.max() / L)})
        if cuenca == "Marañón":
            segs[esc] = seg
tab = pd.DataFrame(filas)
tab.to_csv(P / "dci_escenarios.csv", index=False)
out = red[["GOID", "DIS_AV_CMS", "geometry"]].copy()
for i, (esc, seg) in enumerate(segs.items(), 1):
    out[f"seg_e{i}"] = out.GOID.map(seg).fillna(-1).astype(int)
    out[f"conectado_salida_e{i}"] = out[f"seg_e{i}"] == 0
out = out[out.seg_e1 >= 0]
out.to_file(P / "red_dci_segmentos.gpkg")
ctrl = {"salida_maranon_goid": sal_mar, "salida_huallaga_goid": sal_hua,
        "tramos_red_maranon": int((out.seg_e1 >= 0).sum()),
        "barreras": {k: len(v) for k, v in ESC.items()}, "derechos_en_red": int(len(ejes)),
        "resultados": tab.round(2).to_dict("records")}
(P / "p6_dci_control.json").write_text(json.dumps(ctrl, ensure_ascii=False, indent=1))
print(tab.round(2).to_string())
