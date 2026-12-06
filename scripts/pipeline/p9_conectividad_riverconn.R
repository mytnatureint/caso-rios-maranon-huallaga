# Paso 9 · Conectividad hidrológica con riverconn (Baldan et al. 2022), reemplaza el modelo de hábitat.
#
# Red: tramos HydroRIVERS del atlas de ríos libres (red_ffr.gpkg) que drenan a la salida del Marañón
# (incluye Huallaga y Ecuador), con caudal medio >= 5 m³/s, agrupados en eslabones: un eslabón
# termina en una confluencia, en una barrera o en la salida de una cuenca. Las barreras van en el
# extremo aguas abajo de su tramo (como en p6). Barreras sobre tramos de menos de 5 m³/s quedan fuera
# y se listan en el control.
# Escenarios (como p6): E1 presas GDW; E2 = E1 + concesiones definitivas; E3 = E1 + todos los derechos
# en red. Barrera impasable (pass_u = pass_d = 0) en el escenario donde existe; 1 en los demás.
# Índices por cuenca (Marañón y Huallaga) y escenario:
#   dci_largo     DCI potamódromo, pesos = largo (c_ij, sin dispersión)
#   dci_caudal    igual, pesos = largo × caudal medio (los ríos grandes pesan más)
#   dci_dispersion c_ij y dispersión exponencial B_ij = p^d, p = 0,5^(1/200): 50 % a 200 km
#   dci_diadromo  fracción del peso (largo) conectada a la salida
#   pci           PCI (Saura y Pascual-Hortal 2007) con pesos = largo × HSI de tierras bajas, exp(-0,001 × altitud),
#                 y la misma dispersión exponencial; se reporta también como % del PCI sin barreras
# Prioridad de barreras: d_index_calculation (leave-one-out) sobre E3, para dci_largo y dci_dispersion.
# Índice por eslabón (index_type = "reach", pesos = largo) en E1 y E2, para el mapa.
#
# Uso: Rscript p9_conectividad_riverconn.R <datos/procesados>
suppressPackageStartupMessages({library(sf); library(igraph); library(riverconn); library(jsonlite)})
source(file.path(dirname(sub("--file=", "", grep("--file=", commandArgs(FALSE), value = TRUE))), "riverconn_parche.R"))
args <- commandArgs(TRUE)
P <- args[1]
Q_MIN <- 5
P_DISP <- 0.5^(1 / 200)

red <- st_drop_geometry(st_read(file.path(P, "red_ffr.gpkg"), quiet = TRUE))[, c("GOID", "NDOID", "LENGTH_KM", "DIS_AV_CMS")]
gdw <- st_drop_geometry(st_read(file.path(P, "presas_gdw.gpkg"), quiet = TRUE))
ejes <- st_drop_geometry(st_read(file.path(P, "ejes_derechos.gpkg"), quiet = TRUE))
ejes <- ejes[ejes$en_red == 1, ]
ctl6 <- fromJSON(file.path(P, "p6_dci_control.json"))
SAL <- c("Marañón" = ctl6$salida_maranon_goid, "Huallaga" = ctl6$salida_huallaga_goid)

# ---- red de la cuenca, umbral de caudal ----
g_all <- graph_from_data_frame(data.frame(from = red$GOID, to = red$NDOID), directed = TRUE)
cuenca <- as.numeric(names(subcomponent(g_all, as.character(SAL["Marañón"]), mode = "in")))
r <- red[red$GOID %in% cuenca & red$DIS_AV_CMS >= Q_MIN, ]
rownames(r) <- as.character(r$GOID)

# ---- barreras (todas las posiciones de E3; el escenario fija el paso) ----
nombre_gdw <- ifelse(is.na(gdw$DAM_NAME), paste0("Presa GDW ", gdw$GDW_ID), gdw$DAM_NAME)
bar <- rbind(
  data.frame(goid = gdw$goid_tramo, nombre = nombre_gdw, grupo = "existente", mw = NA, tipo = "Presa GDW"),
  data.frame(goid = ejes$goid_tramo, nombre = trimws(gsub("  +", " ", ejes$CONCESION)),
             grupo = ifelse(ejes$definitiva == 1, "definitiva", "otro"), mw = ejes$mw, tipo = ejes$tipo))
bar <- bar[!is.na(bar$goid), ]
# un derecho que coincide con una presa GDW existente (mismo tramo) es la presa existente
bar$grupo[bar$goid %in% bar$goid[bar$grupo == "existente"] & bar$grupo != "existente"] <- "existente"
bar$q <- red$DIS_AV_CMS[match(bar$goid, red$GOID)]
fuera <- bar[!(bar$goid %in% r$GOID), ]
bar <- bar[bar$goid %in% r$GOID, ]
# una fila por tramo con barrera: el grupo más antiguo manda (existente < definitiva < otro)
orden <- c(existente = 1, definitiva = 2, otro = 3)
bt <- do.call(rbind, lapply(split(bar, bar$goid), function(x) {
  x <- x[order(orden[x$grupo]), ]
  data.frame(goid = x$goid[1], grupo = x$grupo[1], nombre = paste(unique(x$nombre), collapse = " / "),
             mw = sum(x$mw, na.rm = TRUE), q = x$q[1])
}))
bt$id_barrier <- paste0("B", bt$goid)

# ---- eslabones ----
arriba <- split(r$GOID, r$NDOID)
n_arriba <- function(g) length(arriba[[as.character(g)]])
corte <- with(r, GOID %in% SAL | GOID %in% bt$goid | !(NDOID %in% GOID) |
                vapply(NDOID, function(d) n_arriba(d) != 1, logical(1)))
names(corte) <- rownames(r)
esl <- setNames(rep(NA_integer_, nrow(r)), rownames(r))
cola <- as.character(SAL["Marañón"]); esl[cola] <- 1L; k <- 1L
while (length(cola)) {
  g <- cola[1]; cola <- cola[-1]
  for (u in as.character(arriba[[g]])) {
    if (corte[[u]]) { k <- k + 1L; esl[u] <- k } else esl[u] <- esl[[g]]
    cola <- c(cola, u)
  }
}
r$esl <- esl[rownames(r)]
r <- r[!is.na(r$esl), ]
nodos <- do.call(rbind, lapply(split(r, r$esl), function(x)
  data.frame(name = as.character(x$esl[1]), length = sum(x$LENGTH_KM),
             vol = sum(x$LENGTH_KM * x$DIS_AV_CMS), q_max = max(x$DIS_AV_CMS))))
# extremo aguas abajo de cada eslabón = el tramo cuyo NDOID está en otro eslabón (o fuera)
r$esl_abajo <- r$esl[match(r$NDOID, r$GOID)]
fin <- r[is.na(r$esl_abajo) | r$esl_abajo != r$esl, ]
aristas <- fin[!is.na(fin$esl_abajo), ]
aristas <- data.frame(from = as.character(aristas$esl), to = as.character(aristas$esl_abajo), goid = aristas$GOID)
aristas$id_barrier <- ifelse(aristas$goid %in% bt$goid, paste0("B", aristas$goid), NA_character_)
G0 <- graph_from_data_frame(aristas, vertices = nodos, directed = FALSE)
G0 <- set_graph_directionality(G0, field_name = "name", outlet_name = as.character(esl[as.character(SAL["Marañón"])]))
esl_hua <- as.character(esl[as.character(SAL["Huallaga"])])
# hábitat de tierras bajas (función «lowland» del tutorial de riverconn): HSI = exp(-0,001 × altitud)
alt <- read.csv(file.path(P, "riverconn_eslabon_altitud.csv"))
V(G0)$alt <- alt$altitud_m[match(V(G0)$name, as.character(alt$esl))]
V(G0)$hsi <- exp(-0.001 * V(G0)$alt)
V(G0)$wul <- V(G0)$length * V(G0)$hsi  # largo útil ponderado (weighted usable length)
pci <- function(G, ...) index_calculation(G, weight = "wul", field_B = "length", B_ij_flag = TRUE,
                                          disp_type = "exponential", param = P_DISP, ...)
saveRDS(list(G0 = G0, bt = bt, tramos = r[, c("GOID", "esl", "DIS_AV_CMS")], salida = as.character(esl[as.character(SAL["Marañón"])]), esl_hua = esl_hua),
        file.path(P, "riverconn_grafo.rds"))

con_paso_nada <- function(G) { E(G)$pass_u <- E(G)$pass_d <- 1; G }
con_paso <- function(G, esc) {
  activos <- bt$id_barrier[bt$grupo %in% switch(esc, E1 = "existente", E2 = c("existente", "definitiva"),
                                                E3 = c("existente", "definitiva", "otro"))]
  ib <- E(G)$id_barrier
  E(G)$pass_u <- E(G)$pass_d <- ifelse(!is.na(ib) & ib %in% activos, 0, 1)
  G
}
sub_cuenca <- function(G, cu) {
  if (cu == "Marañón") return(G)
  v <- subcomponent(G, esl_hua, mode = "in")
  induced_subgraph(G, v)
}
diadromo <- function(G, salida) {
  x <- index_calculation(G, weight = "length", B_ij_flag = FALSE, index_type = "reach", index_mode = "to")
  100 * x$index[x$name == salida]
}

res <- list()
for (cu in names(SAL)) for (esc in c("E1", "E2", "E3")) {
  G <- sub_cuenca(con_paso(G0, esc), cu)
  sal <- if (cu == "Marañón") as.character(esl[as.character(SAL["Marañón"])]) else esl_hua
  t0 <- Sys.time()
  res[[length(res) + 1]] <- data.frame(
    cuenca = cu, escenario = esc, eslabones = vcount(G),
    barreras = sum(E(G)$pass_u == 0), largo_km = sum(V(G)$length),
    dci_largo = 100 * index_calculation(G, weight = "length", B_ij_flag = FALSE)$index,
    dci_caudal = 100 * index_calculation(G, weight = "vol", B_ij_flag = FALSE)$index,
    dci_dispersion = 100 * index_calculation(G, weight = "length", field_B = "length", B_ij_flag = TRUE,
                                             disp_type = "exponential", param = P_DISP)$index,
    dci_diadromo = diadromo(G, sal),
    pci = pci(G)$index,
    pci_pct_sin_barreras = 100 * pci(G)$index / pci(sub_cuenca(con_paso_nada(G0), cu))$index)
  message(cu, " ", esc, " ", round(difftime(Sys.time(), t0, units = "secs"), 1), " s")
}
ind <- do.call(rbind, res)
write.csv(ind, file.path(P, "riverconn_indices.csv"), row.names = FALSE)
pt <- data.frame(esl = V(G0)$name, wul = V(G0)$wul, alt = V(G0)$alt)
for (esc in c("E1", "E2")) { x <- pci(con_paso(G0, esc), index_type = "reach", index_mode = "from"); pt[[paste0("pci_", esc)]] <- x$index[match(pt$esl, x$name)] }
write.csv(pt, file.path(P, "riverconn_pci_eslabones.csv"), row.names = FALSE)
print(ind, digits = 4)

# ---- prioridad de barreras (Marañón, E3, quitando una a la vez) ----
G3 <- con_paso(G0, "E3")
meta <- data.frame(id_barrier = bt$id_barrier[bt$id_barrier %in% E(G3)$id_barrier], pass_u_updated = 1, pass_d_updated = 1)
d_largo <- d_index_calculation(G3, weight = "length", B_ij_flag = FALSE, barriers_metadata = meta, parallel = FALSE)
d_disp <- d_index_calculation(G3, weight = "length", field_B = "length", B_ij_flag = TRUE, disp_type = "exponential",
                              param = P_DISP, barriers_metadata = meta, parallel = FALSE)
pri <- merge(bt, setNames(d_largo[, c("id_barrier", "d_index")], c("id_barrier", "d_dci_largo")), by = "id_barrier")
pri <- merge(pri, setNames(d_disp[, c("id_barrier", "d_index")], c("id_barrier", "d_dci_dispersion")), by = "id_barrier")
pri <- pri[order(-pri$d_dci_largo), ]
write.csv(pri, file.path(P, "riverconn_barreras.csv"), row.names = FALSE)
print(head(pri[, c("nombre", "grupo", "mw", "q", "d_dci_largo", "d_dci_dispersion")], 15), digits = 3)

# ---- efecto de cada proyecto construido solo, sobre las presas existentes (E1 + uno) ----
base <- con_paso(G0, "E1")
b1 <- index_calculation(base, weight = "length", B_ij_flag = FALSE)$index
b1d <- index_calculation(base, weight = "length", field_B = "length", B_ij_flag = TRUE, disp_type = "exponential", param = P_DISP)$index
proy <- bt[bt$grupo != "existente" & bt$id_barrier %in% E(base)$id_barrier, ]
solo <- do.call(rbind, lapply(proy$id_barrier, function(b) {
  G <- base
  i <- which(E(G)$id_barrier == b)
  E(G)$pass_u[i] <- 0; E(G)$pass_d[i] <- 0
  data.frame(id_barrier = b,
             perdida_dci_largo = 100 * (b1 - index_calculation(G, weight = "length", B_ij_flag = FALSE)$index),
             perdida_dci_dispersion = 100 * (b1d - index_calculation(G, weight = "length", field_B = "length", B_ij_flag = TRUE,
                                                                       disp_type = "exponential", param = P_DISP)$index))
}))
solo <- merge(proy[, c("id_barrier", "nombre", "grupo", "mw", "q")], solo, by = "id_barrier")
solo <- solo[order(-solo$perdida_dci_largo), ]
write.csv(solo, file.path(P, "riverconn_proyecto_solo.csv"), row.names = FALSE)
print(head(solo, 12), digits = 3)

# ---- índice por eslabón para el mapa (Marañón, pesos = largo) ----
tr <- data.frame(GOID = r$GOID, esl = r$esl)
for (esc in c("E1", "E2", "E3")) {
  x <- index_calculation(con_paso(G0, esc), weight = "length", B_ij_flag = FALSE, index_type = "reach", index_mode = "to")
  tr[[paste0("conect_", esc)]] <- x$index[match(as.character(tr$esl), x$name)]
}
write.csv(tr, file.path(P, "riverconn_tramos.csv"), row.names = FALSE)

ctl <- list(q_min_m3s = Q_MIN, p_dispersion = P_DISP, km_mitad_dispersion = 200,
            tramos = nrow(r), eslabones = vcount(G0), largo_km = sum(V(G0)$length),
            largo_km_red_completa = sum(red$LENGTH_KM[red$GOID %in% cuenca]),
            barreras_en_red = as.list(table(bt$grupo)), barreras_fuera_por_umbral = fuera[, c("nombre", "grupo", "q")],
            indices = ind, prioridad = pri[, c("nombre", "grupo", "mw", "q", "d_dci_largo", "d_dci_dispersion")],
            proyecto_solo = solo[, -1],
            riverconn = as.character(packageVersion("riverconn")))
write_json(ctl, file.path(P, "p9_riverconn_control.json"), auto_unbox = TRUE, pretty = TRUE, digits = 6)
