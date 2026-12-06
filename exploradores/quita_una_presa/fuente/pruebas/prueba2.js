const fs = require("fs"), { construir, segmentos, dci, iic } = require(process.argv[2] + "/nucleo2.js");
const D = JSON.parse(fs.readFileSync(process.argv[2] + "/datos.json")), B = D.barreras;
const E1 = new Set(B.filter(b => b.grupo === "existente").map(b => b.id_barrier));
// 1) sin barreras nuevas = resultados validados
let R = construir(D, []), s = segmentos(R, E1);
console.log("E1 sin nuevas", dci(R, s, false).pot.toFixed(4), dci(R, s, true).pot.toFixed(4), "(esperado 90.9448 88.3118)");
// 2) barrera nueva al final del eslabón de Veracruz = barrera Veracruz
const nv = D.nodos.find(n => n.b === "B6200483");
const conV = new Set([...E1, "B6200483"]); s = segmentos(R, conV); const ref = dci(R, s, false).pot, refk = iic(R, s, 200);
R = construir(D, [{ id: "N1", esl: nv.n, f: 0.999999 }]); s = segmentos(R, new Set([...E1, "N1"]));
const k2 = iic(R, s, 200);
console.log("Veracruz como barrera nueva", dci(R, s, false).pot.toFixed(4), "vs barrera de base", ref.toFixed(4));
let md = 0; for (let i = 0; i < R.N0; i++) if (i !== D.nodos.indexOf(nv)) md = Math.max(md, Math.abs(k2[i] - refk[i])); console.log("  IIC dif. máx. (otros eslabones)", md.toFixed(4));
// 3) barrera a mitad del eslabón y dos barreras en el mismo eslabón
R = construir(D, [{ id: "N1", esl: nv.n, f: 0.5 }, { id: "N2", esl: nv.n, f: 0.2 }]); s = segmentos(R, new Set([...E1, "N1", "N2"]));
console.log("dos nuevas en el eslabón", nv.n, "L", nv.l, "piezas", R.L.slice(R.N0).map(x => x.toFixed(2)), "pieza abajo", R.L[D.nodos.indexOf(nv)].toFixed(2), "DCI", dci(R, s, false).pot.toFixed(4), "LT", R.LT.toFixed(3));
