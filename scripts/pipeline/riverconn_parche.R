# Parche de riverconn 0.3.31 · set_B_directionality
#
# Con dplyr/tidyselect actuales, la segunda unión de la función original no trae el largo del nodo
# de destino (`contains(field_B, vars = field_B)` no selecciona nada) y la distancia entre dos
# eslabones queda igual al largo del eslabón de origen en lugar de (L_origen + L_destino) / 2.
# Afecta a B_ij (IIC, índices con dispersión); no afecta al DCI sin dispersión.
# Comprobado: eslabones 343 → 337, esperado 52,19 km, original 85,31 km.
set_B_directionality_corregida <- function(graph, dir_distance_type = "symmetric", field_B = "length") {
  v <- igraph::as_data_frame(graph, what = "vertices")
  e <- igraph::as_data_frame(graph, what = "edges")
  lb <- setNames(v[[field_B]], v$name)
  e$d_att <- (lb[e$from] + lb[e$to]) / 2
  inv <- e; inv$from <- e$to; inv$to <- e$from
  e$flag_dir <- if (dir_distance_type == "symmetric") "n" else "d"
  inv$flag_dir <- if (dir_distance_type == "symmetric") "n" else "u"
  v <- v[, c("name", setdiff(names(v), "name"))]
  igraph::graph_from_data_frame(d = rbind(e, inv), vertices = v)
}
utils::assignInNamespace("set_B_directionality", set_B_directionality_corregida, ns = "riverconn")
