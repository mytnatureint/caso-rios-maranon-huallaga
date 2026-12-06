"""Paso 3 · Derechos de generación hidroeléctrica del MINEM en el ámbito.

- Fuente: capa REST nacional de concesiones de generación del MINEM (ODC-By).
- Se conservan FUENTE «Gener. Hidroelectrica» e «Hidraulica RER» que tocan el ámbito ANA 498*.
- Se agrupa por nombre de CONCESION (varios polígonos o expedientes del mismo proyecto):
  potencia = máximo declarado, situación y tipo = primer registro, geometría = unión.
- Tipo: concesión definitiva, autorización o informante, según TIPO_CONCE.
- Un derecho de generación no es una presa construida: este paso no decide qué existe.

Uso: python -I p3_derechos.py <datos/crudos> <datos/procesados>
"""
import json
import sys
from pathlib import Path

import geopandas as gpd

C, P = Path(sys.argv[1]), Path(sys.argv[2])
UTM = 32718
amb = gpd.read_file(P / "ambito_ana.gpkg").set_index("cuenca")
MAR, HUA = amb.geometry["Marañón"], amb.geometry["Huallaga"]

c = gpd.read_file(C / "centrales/minem_rest/concesiones_generacion_MINEM_nacional.geojson").to_crs(4326)
n_nac = len(c)
c = c[c.FUENTE.isin(["Gener. Hidroelectrica", "Hidraulica RER"]) & c.intersects(MAR)].to_crs(UTM)
n_pol = len(c)
c = c.dissolve(by="CONCESION", aggfunc={"POTENCIAIN": "max", "SITUACION": "first", "TIPO_CONCE": "first",
                                         "EMPRESA": "first", "EXPEDIENTE": "first"}).reset_index()
c["area_km2"] = c.area / 1e6
c = c.to_crs(4326)
c["tipo"] = c.TIPO_CONCE.str.strip(" .")
c["definitiva"] = c.tipo.str.startswith("Concesion Definitiva")
c["en_huallaga"] = c.intersects(HUA)
c["punto"] = c.to_crs(UTM).representative_point().to_crs(4326).to_wkt()
c.to_file(P / "derechos.gpkg")
c.drop(columns="geometry").to_csv(P / "derechos.csv", index=False)

tipos = c.groupby("tipo").agg(n=("CONCESION", "size"), mw=("POTENCIAIN", "sum"))
defi = c[c.definitiva].sort_values("POTENCIAIN", ascending=False)
ctrl = {"registros_nacionales": n_nac, "poligonos_hidro_en_ambito": n_pol, "derechos": int(len(c)),
        "en_huallaga": int(c.en_huallaga.sum()), "mw_total": float(c.POTENCIAIN.sum()),
        "por_tipo": {k: {"n": int(v.n), "mw": float(v.mw)} for k, v in tipos.iterrows()},
        "en_tramite": c.loc[c.SITUACION != "DERECHO VIGENTE", "CONCESION"].tolist(),
        "definitivas_top7_pct_mw": float(100 * defi.POTENCIAIN.head(7).sum() / defi.POTENCIAIN.sum()),
        "definitivas": defi[["CONCESION", "POTENCIAIN", "en_huallaga", "area_km2"]].round(2).to_dict("records")}
(P / "p3_derechos_control.json").write_text(json.dumps(ctrl, ensure_ascii=False, indent=1))
print(json.dumps({k: v for k, v in ctrl.items() if k != "definitivas"}, ensure_ascii=False, indent=1))
print(defi[["CONCESION", "POTENCIAIN", "en_huallaga", "area_km2"]].round(1).to_string())
