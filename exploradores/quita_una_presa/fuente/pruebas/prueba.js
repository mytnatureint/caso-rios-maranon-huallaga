const fs = require("fs"), { crearRed, segmentos, dci, iic } = require(process.argv[2] + "/nucleo.js");
const G = JSON.parse(fs.readFileSync(process.argv[2] + "/grafo.json"));
const R = crearRed(G), B = G.barreras;
const esc = { E1: B.filter(b => b.grupo === "existente"), E2: B.filter(b => b.grupo !== "otro"), E3: B };
for (const [e, bs] of Object.entries(esc)) {
  const seg = segmentos(R, new Set(bs.map(b => b.id_barrier)));
  const m = dci(R, seg, false), h = dci(R, seg, true);
  console.log(e, "Marañón", m.pot.toFixed(3), m.dia.toFixed(3), "Huallaga", h.pot.toFixed(3), h.dia.toFixed(3));
  if (e !== "E3") {
    const t0 = Date.now(), km = iic(R, seg, 200), dt = Date.now() - t0;
    const ref = fs.readFileSync(process.argv[3], "utf8").trim().split("\n").slice(1).map(l => l.split(","));
    let maxd = 0; for (const r of ref) { const i = R.idx.get(r[1].replace(/"/g, "")); const v = +r[e === "E1" ? 3 : 4]; maxd = Math.max(maxd, Math.abs(km[i] - v)); }
    console.log("  IIC", dt, "ms · diferencia máxima con riverconn", maxd.toExponential(2), "km");
  }
}
