// Núcleo con barreras nuevas: cada barrera nueva {id, esl, f} corta el eslabón esl en la fracción f
// (0 = extremo aguas arriba, 1 = aguas abajo). La pieza de aguas abajo conserva el índice original
// (y su arista al padre, con su barrera de base si la tiene); las piezas de aguas arriba son nodos nuevos;
// los afluentes del eslabón cuelgan de la pieza más alta.
function construir(D, nuevas) {
  const idx = new Map(D.nodos.map((n, i) => [n.n, i]));
  const N0 = D.nodos.length, L = [], padre = [], bar = [], Q = [], hijos = [], orig = [], f0 = [], f1 = [];
  D.nodos.forEach((n, i) => { L.push(n.l); Q.push(n.q); padre.push(n.p != null ? idx.get(n.p) : -1); bar.push(n.p != null ? n.b : null); orig.push(i); f0.push(0); f1.push(1); });
  const porEsl = new Map();
  for (const b of nuevas) { const i = idx.get(b.esl); if (!porEsl.has(i)) porEsl.set(i, []); porEsl.get(i).push(b); }
  const tope = new Map();  // eslabón original -> pieza más alta (de la que cuelgan sus afluentes)
  for (const [i, bs] of porEsl) {
    bs.sort((a, b) => b.f - a.f);  // de aguas abajo hacia arriba
    const Lt = L[i]; let abajo = i, fInf = 1;
    f0[i] = bs[0].f; L[i] = Lt * (1 - bs[0].f);
    bs.forEach((b, k) => {
      const fSup = k + 1 < bs.length ? bs[k + 1].f : 0, v = L.length;
      L.push(Lt * (b.f - fSup)); Q.push(Q[i]); padre.push(abajo); bar.push(b.id); orig.push(i); f0.push(fSup); f1.push(b.f);
      abajo = v; fInf = b.f;
    });
    tope.set(i, abajo);
  }
  const N = L.length; for (let v = 0; v < N; v++) hijos.push([]);
  for (let v = 0; v < N; v++) {
    let p = padre[v]; if (p < 0) continue;
    if (v < N0 && tope.has(p)) p = padre[v] = tope.get(p);  // afluente original: cuelga de la pieza más alta
    hijos[p].push(v);
  }
  const SAL = idx.get(D.salida), HUA = idx.get(D.esl_hua);
  const orden = [SAL]; for (let k = 0; k < orden.length; k++) for (const h of hijos[orden[k]]) orden.push(h);
  const enHua = new Uint8Array(N); { const p = [HUA]; while (p.length) { const v = p.pop(); enHua[v] = 1; p.push(...hijos[v]); } }
  const Lf = Float64Array.from(L);
  return { N, N0, L: Lf, Q, padre, hijos, bar, orig, f0, f1, SAL, HUA, orden, enHua, LT: Lf.reduce((a, b) => a + b, 0), idx };
}
function segmentos(R, act) {
  const seg = new Int32Array(R.N); let k = 0;
  for (const v of R.orden) if (v !== R.SAL) seg[v] = (R.bar[v] && act.has(R.bar[v])) ? ++k : seg[R.padre[v]];
  return seg;
}
function dci(R, seg, soloHua) {
  const suma = new Map(); let tot = 0;
  for (let v = 0; v < R.N; v++) { if (soloHua && !R.enHua[v]) continue; suma.set(seg[v], (suma.get(seg[v]) || 0) + R.L[v]); tot += R.L[v]; }
  let s2 = 0; for (const x of suma.values()) s2 += (x / tot) ** 2;
  return { pot: 100 * s2, dia: 100 * suma.get(soloHua ? seg[R.HUA] : seg[R.SAL]) / tot };
}
function iic(R, seg, umbral) {
  const km = new Float64Array(R.N), dist = new Float64Array(R.N).fill(-1), vis = [];
  for (let i = 0; i < R.N; i++) {
    const cola = [i]; dist[i] = 0; vis.length = 0; vis.push(i); let s = 0;
    for (let q = 0; q < cola.length; q++) {
      const v = cola[q]; s += R.L[v];
      const vec = R.padre[v] >= 0 ? [R.padre[v], ...R.hijos[v]] : R.hijos[v];
      for (const w of vec) {
        if (dist[w] >= 0 || seg[w] !== seg[v]) continue;
        const d = dist[v] + (R.L[v] + R.L[w]) / 2;
        if (d <= umbral) { dist[w] = d; cola.push(w); vis.push(w); }
      }
    }
    km[i] = s; for (const v of vis) dist[v] = -1;
  }
  return km;
}
// PCI (Saura y Pascual-Hortal 2007) como riverconn: I_ij = c_ij · p^d_ij, pesos w = L · exp(-0,001 · altitud).
// Devuelve por eslabón Σ_j I_ij w_j (hábitat al alcance) y el índice de cuenca Σ_i Σ_j w_i w_j I_ij / W².
function pesos(R, D) { const w = new Float64Array(R.N); for (let v = 0; v < R.N; v++) w[v] = R.L[v] * Math.exp(-0.001 * D.nodos[R.orig[v]].a); return w; }
function pci(R, seg, w, p, soloHua) {
  const lp = Math.log(p), corte = Math.log(1e-9) / lp, al = new Float64Array(R.N), dist = new Float64Array(R.N).fill(-1), vis = [];
  let W = 0, s2 = 0;
  for (let v = 0; v < R.N; v++) if (!soloHua || R.enHua[v]) W += w[v];
  for (let i = 0; i < R.N; i++) {
    if (soloHua && !R.enHua[i]) continue;
    const cola = [i]; dist[i] = 0; vis.length = 0; vis.push(i); let s = 0;
    for (let q = 0; q < cola.length; q++) {
      const v = cola[q]; s += w[v] * Math.exp(lp * dist[v]);
      const vec = R.padre[v] >= 0 ? [R.padre[v], ...R.hijos[v]] : R.hijos[v];
      for (const x of vec) {
        if (dist[x] >= 0 || seg[x] !== seg[v] || (soloHua && !R.enHua[x])) continue;
        const d = dist[v] + (R.L[v] + R.L[x]) / 2;
        if (d <= corte) { dist[x] = d; cola.push(x); vis.push(x); }
      }
    }
    al[i] = s; s2 += w[i] * s; for (const v of vis) dist[v] = -1;
  }
  return { al, indice: s2 / (W * W), W };
}
if (typeof module !== "undefined") module.exports = { construir, segmentos, dci, iic, pesos, pci };
