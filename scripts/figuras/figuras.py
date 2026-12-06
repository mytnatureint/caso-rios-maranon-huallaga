"""Figuras del caso 4 (las mismas de la página del caso) a partir de datos/procesados. Solo dibuja.

Uso: python figuras.py <datos> <carpeta_salida>
Genera fig1_red, fig2_regimen, fig3_cartera, fig5_estiaje, fig6_dci_mapas, fig7_dci_barras, insignia_a_red,
insignia_b_15_q95 y cifras.json (lo usa scripts/pipeline/p8_preparar_app.py).
El relieve sombreado de los mapas sale del DEM de datos/crudos (scripts/descarga); sin él, los mapas se dibujan
sin relieve.
"""
import json
import re
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib as mpl
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib import font_manager as fm
from matplotlib.colors import LightSource
from matplotlib.lines import Line2D
from rasterio.features import rasterize
from rasterio.transform import from_origin

D = Path(sys.argv[1])
C, P = D / "crudos", D / "procesados"
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
for f in Path.home().joinpath("Library/Fonts").glob("*"):
    if any(k in f.name for k in ("Sora", "IBMPlexSans", "JetBrainsMono")):
        try:
            fm.fontManager.addfont(str(f))
        except Exception:
            pass
mpl.rcParams.update({"font.family": "IBM Plex Sans", "axes.edgecolor": "#757d74", "axes.labelcolor": "#56615a",
                     "xtick.color": "#56615a", "ytick.color": "#56615a", "axes.spines.top": False, "axes.spines.right": False})
MONO = "JetBrains Mono"
HALO = [pe.withStroke(linewidth=3, foreground="#ffffff")]
MENOS = "−"

# Tokens de marca (myt-marca v1.6)
INK, INK6, GRID, LINE3 = "#132019", "#56615a", "#e6e4dd", "#757d74"
LIBRE, ALTERADO = "#0075d2", "#af6533"  # --cat-1 / --div-8
CONCESION, ARCILLA, PRESA = "#af2b25", "#e9b393", INK  # --cat-6 / --arcilla-300
SEQ6, SEQ3 = "#008a82", "#8ad4cd"
UTM = 32718
MESES = list("EFMAMJJASOND")
TM_N, CH_N = "Huallaga · Tingo María", "Marañón · zona de CH Chadín 2"


def coma(x, d=0):
    s = f"{x:,.{d}f}".replace(",", " ").replace(".", ",")
    return s.replace("-", MENOS)


def leer(n):
    return json.loads((P / n).read_text())


# ---------- salidas del pipeline ----------
c1, c2, c3 = leer("p1_caudal_control.json"), leer("p2_red_control.json"), leer("p3_derechos_control.json")
c4, c5, c6 = leer("p4_estiaje_control.json"), leer("p5_ejes_control.json"), leer("p6_dci_control.json")
qc = pd.read_csv(P / "caudal_tramos_qc.csv", parse_dates=["fecha"])
iha = pd.read_csv(P / "iha_tramos.csv")
amb = gpd.read_file(P / "ambito_ana.gpkg").set_index("cuenca")
red = gpd.read_file(P / "red_ffr_ambito_ana.gpkg")
segs = gpd.read_file(P / "red_dci_segmentos.gpkg")
gdw = gpd.read_file(P / "presas_gdw.gpkg")
der = gpd.read_file(P / "derechos.gpkg")
ejes = gpd.read_file(P / "ejes_derechos.gpkg")
tab_ejes = pd.read_csv(P / "ejes_derechos.csv")
dci = pd.read_csv(P / "dci_escenarios.csv")

# ---------- cifras.json (claves anteriores conservadas) ----------
tramos = {}
for n, t in c4["tramos"].items():
    tramos[n] = {**{k: v for k, v in t.items()}, "area_km2": c1["tramos"][n]["area_km2"], "dist_km": c1["tramos"][n]["dist_km"],
                 "q_medio_bruto": c1["tramos"][n]["q_medio"], "q95_bruto": c1["tramos"][n]["q95"]}
cifras = {
    "largo_km": {k: {kk: v[kk] for kk in ("libre", "medio", "alterado")} for k, v in c2["largo_km_q10"].items()},
    "km_aguas_abajo_de_presas": c2["km_aguas_abajo_de_presas"],
    "concesiones": {"maranon": c3["derechos"], "huallaga": c3["en_huallaga"], "mw_total": c3["mw_total"],
                    "por_tipo": c3["por_tipo"], "en_tramite": c3["en_tramite"], "top7_pct_mw": c3["definitivas_top7_pct_mw"]},
    "tramos": tramos,
    "estiaje": {"regla": c4["regla"]},
    "ejes": c5,
    "dci": {f"{r.cuenca} · {r.escenario[:2]}": {"potamodromo": r.dci_potamodromo, "diadromo": r.dci_diadromo,
                                                 "barreras": int(r.barreras_en_red), "escenario": r.escenario}
            for r in dci.itertuples()},
    "presas_gdw": {"total": len(c2["presas_gdw"]), "peru": c2["presas_gdw_peru"]},
}
(OUT / "cifras.json").write_text(json.dumps(cifras, ensure_ascii=False, indent=1))

MAR_u = gpd.GeoSeries([amb.geometry["Marañón"]], crs=4326).to_crs(UTM)
HUA_u = gpd.GeoSeries([amb.geometry["Huallaga"]], crs=4326).to_crs(UTM)

# ---------- relieve ----------
F_DEM = C / "dem/Copernicus_GLO30_remuestreado_90m_maranon_huallaga.tif"
hs = None
if F_DEM.exists():
    with rasterio.open(F_DEM) as s:
        f6 = 6
        dem = s.read(1, out_shape=(s.height // f6, s.width // f6), masked=True).astype(float).filled(np.nan)
        b, crs = s.bounds, s.crs
        tr = from_origin(b.left, b.top, (b.right - b.left) / dem.shape[1], (b.top - b.bottom) / dem.shape[0])
    assert crs.to_epsg() == UTM
    dentro = rasterize([(MAR_u.iloc[0], 1)], out_shape=dem.shape, transform=tr).astype(bool)
    hs = LightSource(azdeg=315, altdeg=40).hillshade(np.nan_to_num(dem, nan=np.nanmin(dem)), vert_exag=4, dx=540, dy=540)
    EXT = (b.left, b.right, b.bottom, b.top)
else:
    print("sin DEM en datos/crudos: los mapas van sin relieve")


def base(ax):
    if hs is not None:
        ax.imshow(np.where(dentro, hs, np.nan), extent=EXT, cmap="Greys_r", vmin=-0.2, vmax=1.15, alpha=0.55, zorder=1)
    MAR_u.boundary.plot(ax=ax, color=INK, lw=1.0, zorder=3)
    HUA_u.boundary.plot(ax=ax, color=INK, lw=0.8, ls="--", zorder=3)
    x0, y0, x1, y1 = MAR_u.total_bounds
    ax.set_xlim(x0 - 20000, x1 + 20000)
    ax.set_ylim(y0 - 20000, y1 + 20000)
    ax.set_aspect("equal")
    ax.set_axis_off()


def grosor(q):
    return 0.35 + 0.55 * np.log10(np.clip(q, 5, 30000) / 5)


def etiquetas(ax):
    e = ejes.set_index("CONCESION").to_crs(UTM)
    for nombre, txt, dx, dy, ha in (("CH CHAGLLA  (2009)", "Chaglla", 15000, 0, "left"), ("CH VERACRUZ", "Veracruz", -15000, 0, "right"),
                                    ("CH CHADÍN 2", "Chadín 2", 15000, -6000, "left")):
        p = e.geometry[nombre]
        ax.text(p.x + dx, p.y + dy, txt, fontsize=8, ha=ha, va="center", color=CONCESION, path_effects=HALO, zorder=9)
    for t, lo, la, rot in (("Río Huallaga", -76.35, -7.6, 70), ("Río Marañón", -77.6, -4.7, 0)):
        p = gpd.GeoSeries(gpd.points_from_xy([lo], [la]), crs=4326).to_crs(UTM).iloc[0]
        ax.text(p.x, p.y, t, fontsize=8.5, style="italic", color=LIBRE, path_effects=HALO, zorder=8, rotation=rot)


def puntos(ax):
    e = ejes.to_crs(UTM)
    for defi, col, lw in ((0, ARCILLA, 0.9), (1, CONCESION, 1.3)):
        c = e[e.definitiva == defi]
        ax.scatter(c.geometry.x, c.geometry.y, s=8 + c.mw.clip(0, 800) * 0.35, facecolor="none", edgecolor=col, lw=lw, zorder=6 + defi)
    g = gdw[gdw.COUNTRY == "Peru"].to_crs(UTM)
    ax.scatter(g.geometry.x, g.geometry.y, s=40, marker="^", color=PRESA, edgecolor="white", lw=0.8, zorder=8)


# ---------- Fig. 1 · red y barreras (candidata A, versión de lectura) ----------
fig, ax = plt.subplots(figsize=(6.6, 8.6), dpi=220)
base(ax)
r = red[red.DIS_AV_CMS >= 5].to_crs(UTM)
for bajo, col in ((0, LIBRE), (1, ALTERADO)):
    t = r[r.bajo_presa == bajo]
    t.plot(ax=ax, color=col, linewidth=grosor(t.DIS_AV_CMS), zorder=4, capstyle="round")
puntos(ax)
etiquetas(ax)
fig.savefig(OUT / "fig1_red.png", bbox_inches="tight", pad_inches=0.05, transparent=True)
plt.close(fig)

# ---------- conectividad por escenario (para insignia A y fig. 6) ----------
sg = segs[segs.DIS_AV_CMS >= 5].copy()
sg["estado_e1"] = np.where(sg.conectado_salida_e1 == 1, "libre", "existente")
for i in (2, 3):
    sg[f"estado_e{i}"] = np.where(sg[f"conectado_salida_e{i}"] == 1, "libre",
                                  np.where(sg.conectado_salida_e1 == 1, "proyectos", "existente"))
COL_E = {"libre": LIBRE, "existente": ALTERADO, "proyectos": CONCESION}
sg = sg.clip(amb.geometry["Marañón"]).to_crs(UTM)


def red_estado(ax, col, lw_fac=1.0):
    for k, c in COL_E.items():
        t = sg[sg[col] == k]
        if len(t):
            t.plot(ax=ax, color=c, linewidth=grosor(t.DIS_AV_CMS) * lw_fac, zorder=4 + (k != "libre"), capstyle="round")


# ---------- Insignia A · mapa de la red con concesiones definitivas ----------
fig, ax = plt.subplots(figsize=(6.6, 8.6), dpi=240)
base(ax)
red_estado(ax, "estado_e2")
e = ejes[ejes.definitiva == 1].to_crs(UTM)
ax.scatter(e.geometry.x, e.geometry.y, s=14 + e.mw.clip(0, 800) * 0.3, facecolor="white", edgecolor=CONCESION, lw=1.4, zorder=9)
g = gdw[gdw.COUNTRY == "Peru"].to_crs(UTM)
ax.scatter(g.geometry.x, g.geometry.y, s=44, marker="^", color=PRESA, edgecolor="white", lw=0.8, zorder=9)
etiquetas(ax)
ley = [Line2D([], [], color=LIBRE, lw=2.4, label="Conectado con la salida de la cuenca"),
       Line2D([], [], color=ALTERADO, lw=2.4, label="Aislado por presas existentes"),
       Line2D([], [], color=CONCESION, lw=2.4, label="Aislado si se construyen las\nconcesiones definitivas"),
       Line2D([], [], ls="", marker="o", ms=8, mfc="white", mec=CONCESION, mew=1.4, label="Eje aproximado de\nconcesión definitiva"),
       Line2D([], [], ls="", marker="^", ms=7, color=PRESA, label="Presa existente (GDW)")]
ax.legend(handles=ley, frameon=False, fontsize=7.5, loc="upper left", bbox_to_anchor=(0.0, 0.99), handlelength=1.8)
fig.savefig(OUT / "insignia_a_red.png", bbox_inches="tight", pad_inches=0.05, transparent=True)
plt.close(fig)

# ---------- Fig. 6 · tres escenarios ----------
fig, axs = plt.subplots(1, 3, figsize=(12.1, 5.6), dpi=200)
dm = dci.set_index(["cuenca", "escenario"])
for a, (i, esc) in zip(axs, enumerate(dci.escenario.unique(), 1)):
    base(a)
    red_estado(a, f"estado_e{i}", 0.8)
    if i >= 2:
        e = ejes[(ejes.en_red == 1) & ((ejes.definitiva == 1) | (i == 3))].to_crs(UTM)
        a.scatter(e.geometry.x, e.geometry.y, s=10, facecolor="white", edgecolor=CONCESION, lw=1, zorder=9)
    g = gdw[gdw.COUNTRY == "Peru"].to_crs(UTM)
    a.scatter(g.geometry.x, g.geometry.y, s=26, marker="^", color=PRESA, edgecolor="white", lw=0.6, zorder=9)
    v = dm.loc[("Marañón", esc)]
    a.set_title(esc.split(" · ")[0] + "\n" + esc.split(" · ")[1], fontsize=9.5, loc="left", color=INK)
    a.text(0.02, 0.02, f"DCI potamódromo {coma(v.dci_potamodromo)}\nDCI diádromo {coma(v.dci_diadromo)}",
           transform=a.transAxes, fontsize=8.5, family=MONO, color=INK, va="bottom", path_effects=HALO)
fig.subplots_adjust(wspace=0.02)
fig.savefig(OUT / "fig6_dci_mapas.png", bbox_inches="tight", pad_inches=0.05, transparent=True)
plt.close(fig)

# ---------- Fig. 7 · DCI por cuenca ----------
fig, axs = plt.subplots(1, 2, figsize=(6.8, 3.6), dpi=300, sharey=True)  # web: se lee a unos 670 px
cols_e = [LINE3, CONCESION, ARCILLA]
for a, ind, tit in zip(axs, ("dci_potamodromo", "dci_diadromo"), ("DCI potamódromo", "DCI diádromo")):
    for j, cu in enumerate(("Marañón", "Huallaga")):
        t = dci[dci.cuenca == cu]
        for k, (v, esc) in enumerate(zip(t[ind], t.escenario)):
            x = j * 4 + k
            a.bar(x, v, color=cols_e[k], width=0.82)
            a.text(x, v + 1.5, coma(v), ha="center", fontsize=8.5, family=MONO, color=INK)
    a.set_xticks([1, 5], ["Marañón", "Huallaga"])
    a.set_title(tit, fontsize=10, loc="left", color=INK)
    a.set_ylim(0, 108)
    a.grid(axis="y", color=GRID)
    a.tick_params(labelsize=9, length=0)
axs[0].set_ylabel("0 = fragmentada · 100 = conectada", fontsize=9)
fig.legend(handles=[Line2D([], [], color=c, lw=7) for c in cols_e], labels=[e.split(" · ")[0] + " " + e.split(" · ")[1] for e in dci.escenario.unique()],
           frameon=False, fontsize=9, loc="upper left", ncol=1, bbox_to_anchor=(0.08, 0.0))
fig.savefig(OUT / "fig7_dci_barras.png", bbox_inches="tight", pad_inches=0.05, transparent=True)
plt.close(fig)

# ---------- Fig. 2 · régimen y referencias (serie depurada; web: paneles apilados para 670 px) ----------
fig, axs = plt.subplots(2, 1, figsize=(6.6, 6.6), dpi=300)
inicio = np.cumsum([1, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30])
largo_mes = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
x = np.arange(1, 366)
for a, n in zip(axs, (TM_N, CH_N)):
    t = tramos[n]
    q = qc[(qc.tramo == n) & (qc.estado == "válido")].set_index("fecha").q
    d = q.groupby(q.index.day_of_year)
    p10, p50, p90 = (d.quantile(v).reindex(x) for v in (0.1, 0.5, 0.9))
    a.fill_between(x, p10, p90, color=SEQ3, alpha=0.55, lw=0, label="Percentiles 10 a 90 del caudal diario")
    a.plot(x, p50, color=SEQ6, lw=2, label="Mediana diaria 1982–2025\n(modelo PISCO-ARNOVIC)")
    for i in range(12):
        xs = [inicio[i], inicio[i] + largo_mes[i]]
        a.plot(xs, [t["q95_mensual"][i]] * 2, color=INK, lw=1.4, ls=(0, (3, 2)), label="Q95 de cada mes" if i == 0 else None)
        a.plot(xs, [t["ref_15pct_mensual"][i]] * 2, color=CONCESION, lw=2,
               label="15\u00a0% del caudal medio mensual\n(Anexo I, R.J. 267-2019-ANA)" if i == 0 else None)
    a.set_title(f"{n} · caudal medio {coma(t['q_medio'])} m³/s", fontsize=10, loc="left", color=INK)
    a.set_xticks(inicio, MESES)
    a.set_xlim(1, 365)
    a.set_ylabel("m³/s", fontsize=9)
    a.set_ylim(0, None)
    a.grid(axis="y", color=GRID)
    a.tick_params(labelsize=9)
    a.yaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda v, _: coma(v)))
axs[0].legend(frameon=False, fontsize=8.5, loc="upper right", handlelength=1.8)
fig.subplots_adjust(hspace=0.38)
fig.savefig(OUT / "fig2_regimen.png", bbox_inches="tight", pad_inches=0.05, transparent=True)
plt.close(fig)

# ---------- Insignia B · 15 % frente al Q95, Tingo María ----------
t = tramos[TM_N]
fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=240)
m = np.arange(1, 13)
ax.bar(m, t["q95_mensual"], color=SEQ6, width=0.7, label="Q95 de cada mes: caudal superado el 95 % de los días", zorder=2)
ax.bar(m, t["ref_15pct_mensual"], color=CONCESION, width=0.38, label="15 % del caudal medio mensual (Anexo I)", zorder=3)
for i in (7,):
    ax.annotate(f"{coma(t['q95_mensual'][i])}", (m[i], t["q95_mensual"][i]), xytext=(0, 4), textcoords="offset points",
                ha="center", fontsize=9, family=MONO, color=SEQ6)
    ax.annotate(f"{coma(t['ref_15pct_mensual'][i])}", (m[i], t["ref_15pct_mensual"][i]), xytext=(0, 4), textcoords="offset points",
                ha="center", fontsize=9, family=MONO, color=CONCESION, fontweight="bold")
ax.set_xticks(m, MESES)
ax.set_ylabel("m³/s")
ax.grid(axis="y", color=GRID, zorder=0)
ax.tick_params(labelsize=9, length=0)
ax.legend(frameon=False, fontsize=8.5, loc="upper right")
ax.set_ylim(0, max(t["q95_mensual"]) * 1.3)
ax.set_title("Huallaga en Tingo María · caudal modelado 1982–2025", fontsize=10, loc="left", color=INK)
fig.savefig(OUT / "insignia_b_15_q95.png", bbox_inches="tight", pad_inches=0.05, transparent=True)
plt.close(fig)

# ---------- Fig. 5 · artefactos de estiaje en Tingo María ----------
d = qc[qc.tramo == TM_N].set_index("fecha")
rev = d.estado == "en revisión"
fig = plt.figure(figsize=(12.1, 3.7), dpi=200)
gs = fig.add_gridspec(1, 2, width_ratios=[1.25, 1], wspace=0.22)
a1, a2 = fig.add_subplot(gs[0]), fig.add_subplot(gs[1])
v = d.loc["1988-07-15":"1988-10-15"]
a1.plot(v.index, v.q_aguas_abajo, color=LINE3, lw=1.6, label="Tramo aguas abajo")
a1.plot(v.index, v.q, color=SEQ6, lw=1.8, label="Tramo de Tingo María")
vr = v[v.estado == "en revisión"]
a1.scatter(vr.index, vr.q, s=18, color=CONCESION, zorder=4, label="Día en revisión")
a1.set_ylabel("m³/s")
a1.set_title("Estiaje de 1988, caudal diario modelado", fontsize=10, loc="left", color=INK)
a1.legend(frameon=False, fontsize=8.5, loc="upper right")
a1.grid(axis="y", color=GRID)
a1.xaxis.set_major_formatter(mpl.dates.DateFormatter("%d/%m"))
a1.tick_params(labelsize=8.5)
a2.hist(d.cociente[~rev], bins=np.arange(0, 1.25, 0.02), color=SEQ6, alpha=0.85, label="Días válidos")
a2.hist(d.cociente[rev], bins=np.arange(0, 1.25, 0.02), color=CONCESION, label=f"En revisión ({int(rev.sum())} días)")
a2.set_yscale("log")
a2.axvline(d.umbral.median(), color=INK, lw=1, ls=(0, (3, 2)))
a2.text(d.umbral.median() - 0.015, 60, "umbral: mitad\nde la mediana\ndel mes", fontsize=8, ha="right", va="center", color=INK)
a2.set_xlabel("Caudal en Tingo María / caudal aguas abajo")
a2.set_ylabel("días (escala log)")
a2.legend(frameon=False, fontsize=8.5, loc="upper right")
a2.tick_params(labelsize=8.5)
a2.xaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda v, _: coma(v, 1)))
fig.savefig(OUT / "fig5_estiaje.png", bbox_inches="tight", pad_inches=0.05, transparent=True)
plt.close(fig)

# ---------- Fig. 3 · cartera (web) ----------
# Dos bloques: las 21 concesiones definitivas (relleno) y, aparte, los 3 mayores derechos de otro tipo (solo borde).
# El color marca la cuenca con tonos que no se usan para escenarios (el rojo queda para «afectado por concesiones»).
from matplotlib.patches import Patch
C_MAR, C_HUA = "#a28300", "#9d74e8"  # --cat-2 / --cat-7
dd = der[der.POTENCIAIN > 0]
defi = dd[dd.definitiva == 1].sort_values("POTENCIAIN")
otros = dd[dd.definitiva == 0].nlargest(3, "POTENCIAIN").sort_values("POTENCIAIN")
assert len(defi) == c3["por_tipo"]["Concesion Definitiva"]["n"] and set(otros.tipo) == {"Autorizacion"}
mwt = c3["por_tipo"]["Concesion Definitiva"]["mw"]
assert abs(defi.POTENCIAIN.sum() - mwt) < 0.01
y_otros = np.arange(len(otros))
y_defi = np.arange(len(defi)) + len(otros) + 1.6
fig, ax = plt.subplots(figsize=(6.6, 7.6), dpi=300)


def limpio(n):
    n = re.sub(r"\(\d{4}\)|\d+ MW|\(PROYECTO\)", "", n.replace("C.H.", "CH")).strip()
    n = " ".join(w if re.fullmatch(r"[IVX]+|I-III|CH", w) else w.capitalize() for w in n.split())
    n = n.replace(" Y ", " y ").replace(" De ", " de ").replace("Marañon", "Marañón").replace("08 de", "8 de")
    return n.replace("(gore Huanuco)", "(GORE Huánuco)").replace("(gore Huánuco)", "(GORE Huánuco)")


for ys, t, relleno in ((y_defi, defi, True), (y_otros, otros, False)):
    for y, r in zip(ys, t.itertuples()):
        col = C_HUA if r.en_huallaga else C_MAR
        if relleno:
            ax.barh(y, r.POTENCIAIN, color=col, height=0.72, lw=0)
        else:
            ax.barh(y, max(r.POTENCIAIN, 0), facecolor="white", edgecolor=col, height=0.72, lw=1.3)
        v = r.POTENCIAIN
        ax.text(v + 8, y, coma(v, 1) if v < 10 and round(v, 1) % 1 else coma(v), va="center", fontsize=8.5, family=MONO, color=INK6)
ax.set_yticks(list(y_otros) + list(y_defi), [limpio(n) for n in otros.CONCESION] + [limpio(n) for n in defi.CONCESION], fontsize=8.5)
ax.text(0, y_defi[-1] + 1.1, f"{len(defi)} concesiones definitivas · {coma(mwt)} MW", fontsize=9.5, color=INK, va="center", fontweight="bold")
ax.text(0, y_otros[-1] + 1.0, "Mayores derechos de otro tipo (autorizaciones)", fontsize=9.5, color=INK, va="center", fontweight="bold")
# corchete sobre las siete mayores concesiones definitivas
top = defi.nlargest(7, "POTENCIAIN")
y0, y1 = y_defi[-7] - 0.4, y_defi[-1] + 0.4
xb = 870
ax.plot([xb - 12, xb, xb, xb - 12], [y0, y0, y1, y1], color=INK, lw=1)
ax.text(xb + 14, (y0 + y1) / 2, f"Las 7 mayores:\n{coma(top.POTENCIAIN.sum())} de\n{coma(mwt)} MW\n= {coma(c3['definitivas_top7_pct_mw'])}\u00a0%",
        va="center", ha="left", fontsize=9, color=INK, linespacing=1.15)
ax.set_xlim(0, 1080)
ax.set_ylim(-0.6, y_defi[-1] + 1.7)
ax.set_xlabel("Potencia instalada declarada, MW", fontsize=9)
ax.grid(axis="x", color=GRID)
ax.set_axisbelow(True)
ax.tick_params(labelsize=8.5, length=0)
ax.xaxis.set_major_formatter(mpl.ticker.FuncFormatter(lambda v, _: coma(v)))
ax.set_xticks([0, 200, 400, 600, 800])
ax.spines["left"].set_visible(False)
ax.legend(handles=[Patch(facecolor=C_MAR, label="Marañón"), Patch(facecolor=C_HUA, label="Huallaga")],
          loc="center right", bbox_to_anchor=(1.0, 0.42), frameon=False, fontsize=9, title="Cuenca", title_fontsize=9, alignment="left")
fig.savefig(OUT / "fig3_cartera.png", bbox_inches="tight", pad_inches=0.05, transparent=True)
plt.close(fig)

print(json.dumps({k: v for k, v in cifras.items() if k not in ("tramos", "ejes")}, ensure_ascii=False, indent=1))
print("figuras ok")
