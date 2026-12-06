"""Descarga las unidades hidrográficas de la ANA del Marañón (códigos 498*) y arma el ámbito del caso.

Las capas de la ANA no tienen licencia publicada, así que no se redistribuyen en este repositorio: este script las baja
del servicio público de la ANA en el IDEP (el mismo que usa el caso del Mantaro) y regenera, con las mismas reglas que
scripts/pipeline/p2_red.py:
  - datos/crudos/limites/ana_geosnirh/unidades_hidrograficas_ANA.geojson   (las 33 unidades 498*)
  - datos/procesados/ambito_ana.gpkg            Marañón (498*) y Huallaga (4984*), unión de sus unidades
  - datos/procesados/red_ffr_ambito_ana.gpkg    red_ffr.gpkg recortada al ámbito, con la marca en_huallaga
El servicio GEOSNIRH de la ANA, donde se descargó la capa en 2026-10, ahora pide token; el del IDEP es abierto.

Uso: python scripts/descarga/descargar_ambito_ana.py
"""
import hashlib
import json
from pathlib import Path

import geopandas as gpd
import requests

RAIZ = Path(__file__).resolve().parents[2]
C, P = RAIZ / "datos" / "crudos", RAIZ / "datos" / "procesados"
CAPA = "https://www.idep.gob.pe/geoportal/rest/services/INSTITUCIONALES/ANA_WMS/FeatureServer/7"
UA = {"User-Agent": "myt-casos/1.0"}


def consulta(params):
    r = requests.get(CAPA + "/query", params=params, headers=UA, timeout=(15, 180))
    r.raise_for_status()
    j = r.json()
    if "error" in j:
        raise RuntimeError(json.dumps(j["error"], ensure_ascii=False))
    return j


ids = consulta({"where": "CODIGO LIKE '498%'", "returnIdsOnly": "true", "f": "json"})["objectIds"]
feats = []
for i in range(0, len(ids), 10):  # pocos objetos por consulta: los polígonos son grandes
    j = consulta({"objectIds": ",".join(map(str, ids[i:i + 10])), "outFields": "*", "outSR": 4326, "f": "geojson"})
    if j.get("exceededTransferLimit"):
        raise RuntimeError("respuesta truncada")
    feats += j["features"]
if len(feats) != len(ids):
    raise RuntimeError(f"faltan unidades: {len(feats)} de {len(ids)}")
destino = C / "limites/ana_geosnirh/unidades_hidrograficas_ANA.geojson"
destino.parent.mkdir(parents=True, exist_ok=True)
destino.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False))
print(f"{len(feats)} unidades 498* · {destino} · SHA-256 {hashlib.sha256(destino.read_bytes()).hexdigest()[:16]}…")

# mismas reglas que p2_red.py
uh = gpd.read_file(destino)
uh["geometry"] = uh.geometry.make_valid()
MAR = uh[uh.CODIGO.str.startswith("498")].union_all()
HUA = uh[uh.CODIGO.str.startswith("4984")].union_all()
amb = gpd.GeoDataFrame({"cuenca": ["Marañón", "Huallaga"]}, geometry=[MAR, HUA], crs=uh.crs).to_crs(4326)
amb.to_file(P / "ambito_ana.gpkg")
red = gpd.read_file(P / "red_ffr.gpkg")
peru = red.clip(amb.geometry[0])
peru["en_huallaga"] = peru.intersects(amb.geometry[1])
peru.to_file(P / "red_ffr_ambito_ana.gpkg")
print("ámbito:", {n: round(g.area / 1e6) for n, g in zip(amb.cuenca, amb.to_crs(32718).geometry)}, "km² · tramos en el ámbito:", len(peru))
