"""Mapa base de la app del caso 4: relieve sombreado del ámbito (PNG) y red de ríos en píxeles de esa imagen.

Mismo estilo que la insignia A del relato (figuras.py): relieve Copernicus GLO-30, ríos con caudal medio
>= 5 m³/s recortados al ámbito ANA del Marañón, estado de conexión con la salida por escenario.

Uso: python -I preparar_mapa.py <datos> <datos_app.json> <mapa_base.png>
"""
import base64
import json
import sys
from io import BytesIO
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from matplotlib.colors import LightSource
from PIL import Image
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.ops import linemerge

D, APP, PNG = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
C, P = D / "crudos", D / "procesados"
UTM, ANCHO = 32718, 1400
amb = gpd.read_file(P / "ambito_ana.gpkg").set_index("cuenca").to_crs(UTM)
MAR, HUA = amb.geometry["Marañón"], amb.geometry["Huallaga"]
x0, y0, x1, y1 = MAR.bounds
x0, y0, x1, y1 = x0 - 15000, y0 - 15000, x1 + 15000, y1 + 15000
res = (x1 - x0) / ANCHO
ALTO = int(round((y1 - y0) / res))
tr = from_origin(x0, y1, res, res)

with rasterio.open(C / "dem/Copernicus_GLO30_remuestreado_90m_maranon_huallaga.tif") as s:
    from rasterio.warp import reproject, Resampling
    dem = np.full((ALTO, ANCHO), np.nan, "float32")
    reproject(rasterio.band(s, 1), dem, dst_transform=tr, dst_crs=s.crs, resampling=Resampling.average, dst_nodata=np.nan)
dentro = rasterize([(MAR, 1)], out_shape=dem.shape, transform=tr).astype(bool)
hs = LightSource(azdeg=315, altdeg=40).hillshade(np.nan_to_num(dem, nan=np.nanmin(dem)), vert_exag=4, dx=res, dy=res)
# gris claro con sombras suaves, como la insignia; fuera del ámbito, transparente
g = np.clip((hs - 0.05) / 0.9, 0, 1) ** 0.9
base_rgb = np.array([236, 234, 228])  # neutro cálido de marca
sombra = 0.52 + 0.48 * g
rgb = (base_rgb[None, None, :] * sombra[..., None]).astype("uint8")
rgba = np.dstack([rgb[..., 0], rgb[..., 1], rgb[..., 2], np.where(dentro, 255, 0).astype("uint8")])
im = Image.fromarray(rgba, "RGBA").quantize(colors=64, method=Image.Quantize.FASTOCTREE)
buf = BytesIO()
im.save(buf, "PNG", optimize=True)
PNG.write_bytes(buf.getvalue())


def px(x, y):
    return [round((x - x0) / res, 1), round((y1 - y) / res, 1)]


def lineas(geom, tol):
    out = []
    geom = geom.simplify(tol)
    for ln in getattr(geom, "geoms", [geom]):
        if ln.geom_type != "LineString":
            continue
        pts = [px(x, y) for x, y in ln.coords]
        if len(pts) > 1:
            out.append(pts)
    return out


segs = gpd.read_file(P / "red_dci_segmentos.gpkg")
sg = segs[segs.DIS_AV_CMS >= 5].copy()
sg["e1"] = np.where(sg.conectado_salida_e1 == 1, "libre", "existente")
for i in (2, 3):
    sg[f"e{i}"] = np.where(sg[f"conectado_salida_e{i}"] == 1, "libre", np.where(sg.conectado_salida_e1 == 1, "proyectos", "existente"))
sg = sg.to_crs(UTM).clip(MAR)
sg["gc"] = np.digitize(np.log10(sg.DIS_AV_CMS), [1.3, 1.8, 2.3, 2.8, 3.3])  # 20, 63, 200, 630, 2000 m³/s
rios = []
for (a, b, c, gc), t in sg.groupby(["e1", "e2", "e3", "gc"]):
    m = linemerge(t.geometry.explode(index_parts=False).tolist())
    rios.append({"e": [a, b, c], "gc": int(gc), "l": lineas(m, 350)})

app = json.loads(APP.read_text())
app.pop("ambito", None)
app["mapa"] = {"ancho": ANCHO, "alto": ALTO, "png": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
               "huallaga": [lineas(HUA.boundary, 400)]}
app["rios"] = rios


def a_px(lon, lat):
    p = gpd.GeoSeries(gpd.points_from_xy([lon], [lat]), crs=4326).to_crs(UTM).iloc[0]
    return px(p.x, p.y)


for d in app["derechos"] + app["presas"]:
    d["xy"] = a_px(d["lon"], d["lat"])
app["ubic_tramos"] = {k: a_px(*v) for k, v in app["ubic_tramos"].items()}
app["rotulos"] = [{"t": t, "xy": a_px(lo, la), "rot": rot} for t, lo, la, rot in
                  (("Río Huallaga", -76.35, -7.6, -70), ("Río Marañón", -77.6, -4.7, 0))]
APP.write_text(json.dumps(app, ensure_ascii=False, separators=(",", ":")))
print("png", len(buf.getvalue()), "json", APP.stat().st_size, "rios", len(json.dumps(rios)), ANCHO, ALTO)
