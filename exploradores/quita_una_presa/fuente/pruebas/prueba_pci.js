const fs = require("fs"), { construir, segmentos, pesos, pci } = require(process.argv[2] + "/nucleo2.js");
const D = JSON.parse(fs.readFileSync(process.argv[2] + "/datos.json")), B = D.barreras, P = 0.5 ** (1 / 200);
const ref = fs.readFileSync(process.argv[3], "utf8").trim().split("\n"), cab = ref[0].replace(/"/g, "").split(",");
const filas = ref.slice(1).map(l => Object.fromEntries(l.split(",").map((x, k) => [cab[k], x.replace(/"/g, "")])));
const R = construir(D, []), w = pesos(R, D), nada = segmentos(R, new Set());
const base = { m: pci(R, nada, w, P, false).indice, h: pci(R, nada, w, P, true).indice };
for (const [e, g] of [["E1", ["existente"]], ["E2", ["existente", "definitiva"]]]) {
  const seg = segmentos(R, new Set(B.filter(b => g.includes(b.grupo)).map(b => b.id_barrier)));
  const t0 = Date.now(), m = pci(R, seg, w, P, false), dt = Date.now() - t0, h = pci(R, seg, w, P, true);
  let md = 0; for (const f of filas) { const i = R.idx.get(f.esl); md = Math.max(md, Math.abs(m.al[i] / m.W - +f["pci_" + e])); }
  console.log(e, "PCI", m.indice.toFixed(5), "(" + (100 * m.indice / base.m).toFixed(2) + " %)", "Huallaga", (100 * h.indice / base.h).toFixed(2), "%", "·", dt, "ms · dif. máx. por eslabón", md.toExponential(1));
}
