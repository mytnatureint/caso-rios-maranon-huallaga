# Caudal ecológico y conectividad de los ríos Marañón y Huallaga

¿Qué caudal deja el 15 % en estiaje y cuánta red quedaría aislada con las concesiones? Este repositorio contiene el código, los datos procesados, las figuras y los dos exploradores interactivos del caso. Página del caso: <https://mytnature.com/lab-rios-maranon-huallaga.html>.

## Resultados

- En agosto, en Tingo María, el 15 % del caudal medio son 22 m³/s. El río modelado supera 86 m³/s el 95 % de los días de ese mes.
- 21 concesiones definitivas suman 3 470 MW. Son 21 de los 56 derechos de generación del ámbito; las siete mayores concentran el 94 % de esa potencia.
- Con las concesiones definitivas como barreras, el índice DCI para peces que migran dentro de la red baja de 88 a 72 en el Marañón y de 87 a 72 en el Huallaga.
- La probabilidad de conectividad (PCI), ponderada por hábitat de tierras bajas, pasa de 99,6 a 97,2 % de la red sin barreras en el Marañón y de 98,8 a 90,0 % en el Huallaga. Es un resultado exploratorio: el hábitat sale de una función de la altitud y la distancia de dispersión es un supuesto.

El caudal es **modelado** con PISCO-ARNOVIC v1.1 (SENAMHI), sin aforos. Los ejes de presa de los derechos son aproximados, porque la ficha del MINEM solo trae los vértices del polígono. El 15 % es la referencia del Anexo I de la R.J. 267-2019-ANA (categoría I, DIA); para EIA-sd y EIA-d rige el Anexo II.

## Datos

| Fuente | Qué se usa | Licencia | Enlace | ¿Se redistribuye aquí? |
|---|---|---|---|---|
| PISCO-ARNOVIC v1.1 (Llauca et al. 2023), SENAMHI | Caudal diario modelado 1981–2025 y red de ríos | CC BY 4.0 | [doi:10.1016/j.ejrh.2023.101381](https://doi.org/10.1016/j.ejrh.2023.101381), [HydroShare](https://www.hydroshare.org/resource/f723d6c762ca45b6936dd9489bc44842/) | Sí: series de los tramos (`caudal_tramos_*.csv`) e indicadores |
| PISCO-HyM GR2M v1.1 (Llauca et al. 2021) | Caudal mensual, control del paso 4 | CC BY 4.0 | [doi:10.6084/m9.figshare.14382758.v5](https://doi.org/10.6084/m9.figshare.14382758.v5) | No |
| Ríos libres (Grill et al. 2019), sobre HydroRIVERS | Red de ríos con caudal medio | CC BY 4.0 | [doi:10.6084/m9.figshare.7688801.v1](https://doi.org/10.6084/m9.figshare.7688801.v1) | Derivado: `red_ffr*.gpkg`, `red_dci_segmentos.gpkg` |
| HydroBASINS (HydroSHEDS) | Máscara de las cuencas del Marañón y el Huallaga | Acuerdo de licencia HydroSHEDS | [hydrosheds.org](https://www.hydrosheds.org/products/hydrobasins) | No |
| Global Dam Watch v1.0 (Lehner et al. 2024) | Presas existentes | CC BY 4.0 | [doi:10.6084/m9.figshare.25988293.v1](https://doi.org/10.6084/m9.figshare.25988293.v1) | Sí: `presas_gdw.gpkg` |
| MINEM | Concesiones y autorizaciones de generación eléctrica | Open Data Commons Attribution (ODC-By) | [Geoportal MINEM](https://geoportal.minem.gob.pe/minem/rest/services/WMS/DGE_GENERACION_ELECTRICA/MapServer/0) | Sí: `derechos.*`, `ejes_derechos.*` |
| ANA | Unidades hidrográficas 498 y 4984 (ámbito del caso) | Servicio público sin licencia publicada | [IDEP, ANA_WMS, capa 7](https://www.idep.gob.pe/geoportal/rest/services/INSTITUCIONALES/ANA_WMS/FeatureServer/7) | No: `descargar_ambito_ana.py` la descarga y arma `ambito_ana.gpkg` y `red_ffr_ambito_ana.gpkg` |
| Copernicus DEM GLO-30 | Relieve de los mapas y altitud de los tramos | Licencia Copernicus DEM, uso libre con atribución | [Copernicus DEM](https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model) | Derivado: `riverconn_eslabon_altitud.csv` |
| Natural Earth 1:50m, Admin 0 | Contorno del Perú del mapa de ubicación de los exploradores | Dominio público | [naturalearthdata.com](https://www.naturalearthdata.com/downloads/50m-cultural-vectors/) | Sí, simplificado dentro del HTML |

`datos/FUENTES.json` lista cada archivo descargado el 2026-10-28 con su URL, tamaño, SHA-256, licencia y cita.

Métodos citados: DCI (Cote et al. 2009, [doi:10.1007/s10980-008-9283-y](https://doi.org/10.1007/s10980-008-9283-y)); IHA (Richter et al. 1996, [doi:10.1046/j.1523-1739.1996.10041163.x](https://doi.org/10.1046/j.1523-1739.1996.10041163.x)); riverconn (Baldan et al. 2022, [doi:10.1016/j.envsoft.2022.105470](https://doi.org/10.1016/j.envsoft.2022.105470)); PCI (Saura y Pascual-Hortal 2007).

**Corrección de riverconn.** riverconn 0.3.31 calcula la distancia entre tramos vecinos con el largo del tramo de origen. `scripts/pipeline/riverconn_parche.R` la reemplaza por la media de los largos de los dos tramos, como en la definición del método, y los scripts p9 la cargan antes de calcular.

## Reproducir

Requisitos: [uv](https://docs.astral.sh/uv/) (Python 3.10 o más), R 4.5 con [renv](https://rstudio.github.io/renv/) para el paso 9 y, si se regeneran los crudos, unos 3 GB libres.

`renv::restore()` instala las versiones de `renv.lock` (riverconn 0.3.31, igraph 2.3.1, sf 1.1.0, R 4.5.3). Cuando no hay binarios para esas versiones, R compila igraph, s2 y systemfonts desde el código fuente y necesita las bibliotecas de sistema: en macOS, las herramientas de línea de comandos de Xcode, gfortran y OpenSSL (`brew install openssl gcc`); en Debian o Ubuntu, `libssl-dev`, `gfortran`, `libgdal-dev`, `libgeos-dev`, `libproj-dev`, `libudunits2-dev` y `libfontconfig1-dev`.

1. Clonar y preparar los entornos:

   ```bash
   git clone https://github.com/mytnatureint/caso-rios-maranon-huallaga.git
   cd caso-rios-maranon-huallaga
   uv sync
   Rscript -e 'install.packages("renv"); renv::restore()'
   ```

2. Ámbito de la ANA y figuras. El primer comando baja las 33 unidades hidrográficas 498* del IDEP (unos 9 MB) y arma el ámbito y la red recortada, que el resto del pipeline necesita. Sin el DEM, los mapas salen sin relieve:

   ```bash
   uv run python scripts/descarga/descargar_ambito_ana.py
   uv run python scripts/figuras/figuras.py datos salidas/figuras
   ```

3. Conectividad (DCI y PCI con riverconn) desde los datos incluidos y el ámbito del paso 2:

   ```bash
   Rscript scripts/pipeline/p9_conectividad_riverconn.R datos/procesados
   Rscript scripts/pipeline/p9b_plano_iic.R datos/procesados salidas/plano_iic.png
   Rscript scripts/pipeline/p9c_exportar_grafo.R datos/procesados salidas/grafo.json
   ```

4. Datos crudos, en `datos/crudos/`. El listado muestra cada archivo con su tamaño; `--bajar` descarga las carpetas elegidas y comprueba el SHA-256:

   ```bash
   uv run python scripts/descarga/descargar_originales.py
   uv run python scripts/descarga/descargar_originales.py --bajar pisco_arnovic hydrosheds limites centrales
   uv run python scripts/descarga/descargar_pendientes.py --fuente minem
   ```

   Los archivos de figshare (ríos libres, Global Dam Watch, PISCO-HyM) se descargan desde su DOI a la ruta que indica el programa.

5. Preparar los crudos. Estos recortes se hicieron una vez y se documentan aquí:
   - **Máscaras:** de `hybas_sa_lev05_v1c`, `PFAF_ID == 62298` (Marañón); de nivel 6, `PFAF_ID == 622984` (Huallaga). Se guardan en `limites/ambito_hydrobasins.gpkg`, capas `maranon` y `huallaga`.
   - **PISCO-ARNOVIC:** los ríos completos que tocan la máscara del Marañón (2 891 COMID, 703 en el Huallaga) van a `pisco_arnovic/red_maranon_huallaga.gpkg`; del NetCDF nacional se copia `flow` de esos COMID, con todas las fechas, a `pisco_arnovic/PISCO_ARNOVIC_diario_ambito.nc`.
   - **PISCO-HyM GR2M:** se extraen los RAR como datos (sin ejecutar los `.R` que traen), se seleccionan las subcuencas por la máscara (876; 216 en el Huallaga) y se guardan en `pisco_hym/mensual_maranon_huallaga.nc` y `pisco_hym/red_maranon_huallaga.gpkg`. El NetCDF se abre con `decode_times=False` porque su calendario se llama `360`.
   - **Ríos libres y Global Dam Watch:** selección por intersección con la máscara, con los campos originales: `free_flowing/ffr_tramos_completos_ambito.gpkg` (capa `FFR_river_network_v1` de la GDB) y `centrales/gdw_maranon_huallaga.gpkg`.
   - **DEM:** las 49 teselas GLO-30 que tocan la cuenca, reproyectadas por promedio a EPSG:32718 con celdas de 90 m y origen en múltiplos de 90 m, en mosaico y enmascaradas fuera de la cuenca (nodata −9999): `dem/Copernicus_GLO30_remuestreado_90m_maranon_huallaga.tif`.

6. Pipeline completo:

   ```bash
   for p in p1_caudal p2_red p3_derechos p4_estiaje p5_ejes p6_dci p9a_altitud_eslabones; do
     uv run python scripts/pipeline/$p.py datos/crudos datos/procesados
   done
   Rscript scripts/pipeline/p9_conectividad_riverconn.R datos/procesados
   uv run python scripts/figuras/figuras.py datos salidas/figuras
   ```

   Cada paso deja un JSON de control (`p1_caudal_control.json` … `p9_riverconn_control.json`) con los conteos y las reglas aplicadas.

7. Exploradores:

   ```bash
   # Explorador principal
   uv run python scripts/pipeline/p8_preparar_app.py datos/procesados salidas/figuras/cifras.json exploradores/explorador/fuente/datos.json
   uv run python scripts/pipeline/p8b_preparar_mapa.py datos exploradores/explorador/fuente/datos.json salidas/mapa_base.png
   uv run python scripts/ensamblar_explorador.py exploradores/explorador/fuente/plantilla.html exploradores/explorador/fuente/datos.json exploradores/explorador/index.html
   # Quita una presa
   Rscript scripts/pipeline/p9c_exportar_grafo.R datos/procesados salidas/grafo.json
   uv run python scripts/pipeline/p9d_preparar_app_barreras.py datos salidas/grafo.json salidas/mapa_base.png exploradores/quita_una_presa/fuente/datos.json
   uv run python scripts/ensamblar_explorador.py exploradores/quita_una_presa/fuente/plantilla.html exploradores/quita_una_presa/fuente/datos.json exploradores/quita_una_presa/index.html
   ```

   `exploradores/quita_una_presa/fuente/pruebas/` contiene las pruebas en Node que comparan el cálculo del navegador con riverconn corregido, tramo por tramo.

## Estructura

```
caso-rios-maranon-huallaga/
├── datos/
│   ├── procesados/        caudal de los tramos, red, derechos, ejes, DCI, PCI y controles por paso
│   └── FUENTES.json       archivos de origen con URL, SHA-256 y licencia
├── scripts/
│   ├── descarga/          descarga de originales y capas ArcGIS de MINEM y ANA
│   ├── pipeline/          p1 a p6 (caudal, red, derechos, estiaje, ejes, DCI), p8 (explorador) y p9 (riverconn, con su corrección)
│   ├── figuras/           figuras.py
│   └── ensamblar_explorador.py
├── figuras/               figuras publicadas en la página del caso
├── exploradores/
│   ├── explorador/        index.html (un solo archivo) y fuente/
│   └── quita_una_presa/   index.html (un solo archivo), fuente/ y pruebas
├── pyproject.toml, uv.lock, renv.lock
├── CITATION.cff
└── LICENSE
```

## Exploradores

Los dos son archivos únicos con los datos incrustados. Se abren con doble clic o desde cualquier hosting estático, y dentro de la página del caso toman el tema claro u oscuro del sitio. Un mapa pequeño del Perú, en la esquina inferior derecha del panel del mapa, marca el ámbito; se oculta en pantallas de menos de 520 px. Con `?lang=en` al final de la dirección (por ejemplo `index.html?lang=en`) se muestran en inglés; `scripts/pruebas/prueba_ingles.py` comprueba que no queden textos en español.

- `exploradores/explorador/index.html`: mapa de la red con el relieve en tres escenarios de barreras (E1 presas existentes, E2 más concesiones definitivas, E3 más todos los derechos), caudal diario de los tramos, tabla de derechos, conectividad, y método y fuentes.
- `exploradores/quita_una_presa/index.html` (≈ 0,8 MB): quita o pon presas, por grupo o una a una, o pon una barrera nueva en cualquier río, y mira cómo cambian el DCI y el PCI del Marañón y el Huallaga. El cálculo corre en el navegador con el método de riverconn. El mapa tiene el mismo recorte que el explorador, al ámbito ANA del Marañón: los ríos de Ecuador y sus 7 presas existentes quedan fuera del dibujo, pero cuentan en el DCI, el PCI y el ranking, donde llevan la nota «fuera del mapa».

## Cómo citar

Moya, D. y Tapia, F. (2026). *Caudal ecológico y conectividad de los ríos Marañón y Huallaga* (versión 1.0.0). M&T Nature Intelligence SAC. https://github.com/mytnatureint/caso-rios-maranon-huallaga

Los metadatos están en `CITATION.cff`. Cita también las fuentes de datos de la tabla anterior.

## Licencia

El código se publica con licencia MIT (`LICENSE`), © 2026 M&T Nature Intelligence SAC. Figuras y textos: CC BY 4.0. Los datos conservan la licencia de su fuente.
