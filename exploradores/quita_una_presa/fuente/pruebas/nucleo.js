// Núcleo de cálculo: réplica de riverconn::index_calculation para un árbol de eslabones.
// DCI = Σ_s (L_s/L)² (c_ij binario, sin dispersión); diádromo = L del segmento de la salida / L;
// IIC por eslabón = Σ_j L_j con j en el mismo segmento y distancia entre puntos medios ≤ umbral
// (distancia = Σ (L_a + L_b)/2 por cada paso, como set_B_directionality de riverconn).
function crearRed(G) {
  const idx = new Map(G.nodos.map((n, i) => [n.n, i]));
  const N = G.nodos.length, L = new Float64Array(N), padre = new Int32Array(N).fill(-1), bar = new Array(N).fill(null);
  const hijos = Array.from({ length: N }, () => []);
  G.nodos.forEach((n, i) => { L[i] = n.l; if (n.p != null) { padre[i] = idx.get(n.p); hijos[padre[i]].push(i); bar[i] = n.b; } });
  const sal = idx.get(G.salida), hua = idx.get(G.esl_hua);
  // orden de recorrido desde la salida y pertenencia al Huallaga
  const orden = [sal]; for (let k = 0; k < orden.length; k++) for (const h of hijos[orden[k]]) orden.push(h);
  const enHua = new Uint8Array(N); const pila = [hua]; while (pila.length) { const v = pila.pop(); enHua[v] = 1; pila.push(...hijos[v]); }
  return { N, L, padre, hijos, bar, sal, hua, orden, enHua, idx };
}
function segmentos(R, activas) {   // activas: Set de id_barrier
  const seg = new Int32Array(R.N); let k = 0; seg[R.sal] = 0;
  for (const v of R.orden) if (v !== R.sal) seg[v] = (R.bar[v] && activas.has(R.bar[v])) ? ++k : seg[R.padre[v]];
  return seg;
}
function dci(R, seg, soloHua) {
  const suma = new Map(); let tot = 0;
  for (let v = 0; v < R.N; v++) { if (soloHua && !R.enHua[v]) continue; suma.set(seg[v], (suma.get(seg[v]) || 0) + R.L[v]); tot += R.L[v]; }
  let s2 = 0; for (const x of suma.values()) s2 += (x / tot) ** 2;
  const salida = soloHua ? seg[R.hua] : seg[R.sal];
  return { pot: 100 * s2, dia: 100 * suma.get(salida) / tot, tot };
}
function iic(R, seg, umbral) {     // km alcanzables desde cada eslabón
  const km = new Float64Array(R.N), dist = new Float64Array(R.N).fill(-1), visit = [];
  for (let i = 0; i < R.N; i++) {
    const cola = [i]; dist[i] = 0; visit.length = 0; visit.push(i); let s = 0;
    for (let q = 0; q < cola.length; q++) {
      const v = cola[q]; s += R.L[v];
      const vec = R.padre[v] >= 0 ? [R.padre[v], ...R.hijos[v]] : R.hijos[v];
      for (const w of vec) {
        if (dist[w] >= 0 || seg[w] !== seg[v]) continue;
        const d = dist[v] + (R.L[v] + R.L[w]) / 2;
        if (d <= umbral) { dist[w] = d; cola.push(w); visit.push(w); }
      }
    }
    km[i] = s; for (const v of visit) dist[v] = -1;
  }
  return km;
}
if (typeof module !== "undefined") module.exports = { crearRed, segmentos, dci, iic };
