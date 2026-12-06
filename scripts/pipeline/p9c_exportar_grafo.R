# Paso 9c · Exporta el grafo de riverconn (p9) a JSON para la app de barreras.
# Uso: Rscript p9c_exportar_grafo.R <datos/procesados> <salida.json>
suppressPackageStartupMessages({library(igraph); library(jsonlite)})
a <- commandArgs(TRUE); x <- readRDS(file.path(a[1], "riverconn_grafo.rds")); G <- x$G0
el <- as_data_frame(G, "edges"); v <- as_data_frame(G, "vertices")
stopifnot(!any(el$from == x$salida), all(table(el$from) == 1))  # cada eslabón tiene un solo eslabón aguas abajo
padre <- setNames(el$to, el$from); bar <- setNames(el$id_barrier, el$from)
nodos <- data.frame(n = v$name, l = round(v$length, 3), q = round(v$q_max, 1), a = round(v$alt, 1),
                    p = unname(padre[v$name]), b = unname(bar[v$name]))
write_json(list(nodos = nodos, salida = x$salida, esl_hua = x$esl_hua,
                barreras = x$bt[, c("id_barrier", "goid", "grupo", "nombre", "mw", "q")],
                tramos = x$tramos[, c("GOID", "esl")]), a[2], auto_unbox = TRUE, digits = NA, na = "null")
