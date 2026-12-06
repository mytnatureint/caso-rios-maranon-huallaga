"""Descarga los archivos originales listados en datos/FUENTES.json y comprueba su SHA-256.

Uso:
  python scripts/descarga/descargar_originales.py                 # lista lo que bajaría, sin descargar
  python scripts/descarga/descargar_originales.py --bajar pisco_arnovic hydrosheds free_flowing centrales limites

Solo baja las entradas de tipo «archivo de fuente» con URL directa. Las entradas de figshare tenían un enlace
firmado que ya venció: el programa indica su DOI para descargarlas a mano en la misma ruta.
Los recortes al ámbito (PISCO_ARNOVIC_diario_ambito.nc, ffr_tramos_completos_ambito.gpkg, gdw_maranon_huallaga.gpkg,
DEM remuestreado a 90 m y demás) se preparan después con los pasos de la sección «Preparar los crudos» del README.
Algunos archivos pesan cerca de 1 GB (PISCO-ARNOVIC nacional, ríos libres): revisa el tamaño antes de bajarlos.
"""
import argparse
import hashlib
import json
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parents[2]
CRUDOS = RAIZ / "datos" / "crudos"
UA = {"User-Agent": "myt-casos/1.0"}

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--bajar", nargs="*", metavar="CARPETA", help="carpetas de datos/crudos a descargar (pisco_arnovic, hydrosheds, ...)")
a = ap.parse_args()

fuentes = [e for e in json.loads((RAIZ / "datos" / "FUENTES.json").read_text()) if e.get("tipo") == "archivo de fuente"]
for e in fuentes:
    carpeta = e["ruta"].split("/")[0]
    destino = CRUDOS / e["ruta"]
    mb = (e.get("bytes") or 0) / 1e6
    if a.bajar is None or carpeta not in a.bajar:
        print(f"{carpeta:15} {mb:9.1f} MB  {e['ruta']}")
        continue
    if destino.exists() and hashlib.sha256(destino.read_bytes()).hexdigest() == e["sha256"]:
        print("ya está:", e["ruta"])
        continue
    if e.get("nota_url"):
        print(f"a mano: {e['ruta']} ({e['nota_url']}; {e.get('cita_sugerida', '')})")
        continue
    destino.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256()
    with requests.get(e["url"], headers=UA, stream=True, timeout=(15, 300)) as r:
        r.raise_for_status()
        with open(destino.with_suffix(destino.suffix + ".part"), "wb") as f:
            for trozo in r.iter_content(1 << 20):
                f.write(trozo)
                h.update(trozo)
    estado = "SHA-256 coincide" if h.hexdigest() == e["sha256"] else "SHA-256 distinto (la fuente cambió desde 2026-10-28)"
    destino.with_suffix(destino.suffix + ".part").replace(destino)
    print(f"bajado: {e['ruta']} · {estado}")
