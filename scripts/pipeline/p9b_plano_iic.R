# Paso 9b · Plano del IIC por tramo (riverconn), hoy (E1) y con las concesiones definitivas (E2).
#
# IIC como en el tutorial de riverconn (Baldan): paso binario en barreras (0 = impasable), dispersión
# con umbral de distancia (disp_type = "threshold") e índice por eslabón (index_type = "reach",
# index_mode = "from"), pesos = largo. Umbral: 200 km entre puntos medios de eslabones.
# Con esos pesos, IIC_i × largo total = km de río que un pez puede alcanzar desde el eslabón i
# recorriendo 200 km o menos sin cruzar una barrera. Eso es lo que se dibuja.
#
# Uso: Rscript p9b_plano_iic.R <datos/procesados> <salida.png>
suppressPackageStartupMessages({library(sf); library(igraph); library(riverconn); library(ggplot2)
  library(patchwork); library(ragg); library(jsonlite)})
source(file.path(dirname(sub("--file=", "", grep("--file=", commandArgs(FALSE), value = TRUE))), "riverconn_parche.R"))
args <- commandArgs(TRUE)
P <- args[1]; OUT <- args[2]
UMBRAL_KM <- 200
x <- readRDS(file.path(P, "riverconn_grafo.rds"))
G0 <- x$G0; bt <- x$bt; tr <- x$tramos
L <- sum(V(G0)$length)

con_paso <- function(G, esc) {
  activos <- bt$id_barrier[bt$grupo %in% switch(esc, E1 = "existente", E2 = c("existente", "definitiva"))]
  ib <- E(G)$id_barrier
  E(G)$pass_u <- E(G)$pass_d <- ifelse(!is.na(ib) & ib %in% activos, 0, 1)
  G
}
iic <- function(esc) {
  t0 <- Sys.time()
  v <- index_calculation(con_paso(G0, esc), weight = "length", field_B = "length", B_ij_flag = TRUE,
                         disp_type = "threshold", param = UMBRAL_KM, index_type = "reach", index_mode = "from")
  message(esc, " ", round(difftime(Sys.time(), t0, units = "secs")), " s")
  setNames(v$index * L, v$name)
}
k1 <- iic("E1"); k2 <- iic("E2")
tr$km_E1 <- k1[as.character(tr$esl)]; tr$km_E2 <- k2[as.character(tr$esl)]
write.csv(tr, file.path(P, "riverconn_iic_tramos.csv"), row.names = FALSE)

# ---- geometría ----
red <- st_read(file.path(P, "red_ffr.gpkg"), quiet = TRUE)
red <- merge(red[, "GOID"], tr, by = "GOID")
red$ancho <- cut(red$DIS_AV_CMS, c(0, 20, 100, 500, 2000, Inf), labels = FALSE)
amb <- st_read(file.path(P, "ambito_ana.gpkg"), quiet = TRUE)
gdw <- st_read(file.path(P, "presas_gdw.gpkg"), quiet = TRUE)
ejes <- st_read(file.path(P, "ejes_derechos.gpkg"), quiet = TRUE)
pt <- rbind(st_sf(goid = gdw$goid_tramo, geometry = st_geometry(gdw)),
            st_sf(goid = ejes$goid_tramo, geometry = st_geometry(st_transform(ejes, st_crs(gdw)))))
pt <- pt[!duplicated(pt$goid) & !is.na(pt$goid), ]
bar <- merge(pt, bt, by = "goid")
bar$etq <- c("CH VERACRUZ" = "Veracruz", "CH CHADÍN 2" = "Chadín 2")[bar$nombre]
bar$etq[grepl("Chaglla", bar$nombre)] <- "Chaglla"

# ---- marca ----
INK <- "#132019"; INK6 <- "#56615a"; ROJO <- "#af2b25"; FONDO <- "#f5f4f0"
SEQ <- c("#d0faf6", "#8ad4cd", "#56bfb6", "#04a69d", "#008a82", "#006c66", "#02524d", "#0a3835")
ANCHOS <- c(0.15, 0.3, 0.55, 0.85, 1.2)
lim <- c(0, ceiling(max(tr$km_E1, tr$km_E2, na.rm = TRUE) / 500) * 500)
tema <- theme_void(base_family = "IBM Plex Sans") +
  theme(plot.title = element_text(face = "bold", size = 12, colour = INK),
        plot.subtitle = element_text(size = 9, colour = INK6, margin = margin(b = 4)),
        legend.position = "bottom", legend.title = element_text(size = 9, colour = INK6),
        legend.text = element_text(size = 8, colour = INK6), plot.background = element_rect(fill = FONDO, colour = NA))

panel <- function(esc, titulo, sub) {
  col <- paste0("km_", esc)
  activos <- if (esc == "E1") "existente" else c("existente", "definitiva")
  b_on <- bar[bar$grupo %in% activos, ]
  b_off <- bar[!(bar$grupo %in% activos) & bar$grupo == "definitiva", ]
  ggplot() +
    geom_sf(data = amb, fill = "#ffffff", colour = "#c9c6bc", linewidth = 0.3) +
    geom_sf(data = red[order(red[[col]]), ], aes(colour = .data[[col]], linewidth = factor(ancho)), lineend = "round") +
    scale_colour_gradientn(colours = SEQ, limits = lim, name = sprintf("Km de río alcanzables a %d km o menos, sin cruzar barreras", UMBRAL_KM),
                           labels = function(v) format(v, big.mark = " "),
                           guide = guide_colourbar(title.position = "top", barwidth = unit(9, "cm"), barheight = unit(0.3, "cm"))) +
    scale_linewidth_manual(values = ANCHOS, guide = "none") +
    geom_sf(data = b_off, shape = 21, size = 2.2, fill = NA, colour = "#b9a99c", stroke = 0.6) +
    geom_sf(data = b_on[b_on$grupo == "definitiva", ], aes(size = pmax(mw, 20)), shape = 21, fill = "white", colour = ROJO, stroke = 1.1) +
    geom_sf(data = b_on[b_on$grupo == "existente", ], shape = 24, size = 2.4, fill = INK, colour = "white", stroke = 0.5) +
    scale_size_area(max_size = 6, guide = "none") +
    geom_sf_text(data = bar[!is.na(bar$etq) & bar$grupo %in% activos, ], aes(label = etq), family = "IBM Plex Sans", size = 3,
                 colour = ROJO, nudge_x = 0.32, hjust = 0, fontface = "bold") +
    labs(title = titulo, subtitle = sub) + tema
}
ind <- read.csv(file.path(P, "riverconn_indices.csv"))
m <- function(esc) round(ind$dci_largo[ind$cuenca == "Marañón" & ind$escenario == esc])
p1 <- panel("E1", "Hoy: presas existentes", sprintf("%d presas en la red · DCI %d", sum(bt$grupo == "existente"), m("E1")))
p2 <- panel("E2", "Con las concesiones definitivas", sprintf("%d barreras en la red · DCI %d", sum(bt$grupo %in% c("existente", "definitiva")), m("E2")))
fig <- (p1 | p2) + plot_layout(guides = "collect") &
  theme(legend.position = "bottom", plot.background = element_rect(fill = FONDO, colour = NA))
fig <- fig + plot_annotation(
  caption = "IIC por tramo con riverconn (Baldan et al. 2022): barreras impasables y dispersión hasta 200 km. Ríos de 5 m³/s o más (HydroRIVERS).\nTriángulos: presas existentes (GDW). Círculos rojos: concesiones definitivas (MINEM), tamaño según MW; en gris, sin construir en ese escenario. Elaboración: M&T.",
  theme = theme(plot.caption = element_text(family = "IBM Plex Sans", size = 7.5, colour = INK6, hjust = 0),
                plot.background = element_rect(fill = FONDO, colour = NA)))
agg_png(OUT, width = 2000, height = 1500, res = 200, background = FONDO)
print(fig)
invisible(dev.off())
write_json(list(umbral_km = UMBRAL_KM, largo_total_km = L,
                km_alcanzables_mediana = list(E1 = median(tr$km_E1), E2 = median(tr$km_E2)),
                km_alcanzables_media_ponderada = list(E1 = sum(k1 * V(G0)$length[match(names(k1), V(G0)$name)]) / L,
                                                     E2 = sum(k2 * V(G0)$length[match(names(k2), V(G0)$name)]) / L)),
           file.path(P, "p9b_iic_control.json"), auto_unbox = TRUE, pretty = TRUE)
