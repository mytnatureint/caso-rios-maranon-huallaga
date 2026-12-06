import json, sys
from playwright.sync_api import sync_playwright
url, datos, out = sys.argv[1], sys.argv[2], sys.argv[3]
D = json.load(open(datos))
nv = next(n for n in D["nodos"] if n["b"] == "B6200483")
otro = max((n for n in D["nodos"] if 200 < n["q"] < 1500 and n["l"] > 30), key=lambda n: n["l"])
def punto(n, f=0.5):
    g = D["geo"][n["n"]]; return g[int(len(g) * f)]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1350, "height": 1000}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    pg.goto(url); pg.wait_for_timeout(1200)
    box = pg.locator("#mapa").bounding_box(); k = box["width"] / D["mapa"]["ancho"]
    k0 = pg.inner_text("#kpis").split("\n")[1]
    x, y = punto(otro); pg.mouse.move(box["x"] + x * k, box["y"] + y * k); pg.wait_for_timeout(200)
    print("tooltip:", pg.inner_text("#tip"))
    pg.mouse.click(box["x"] + x * k, box["y"] + y * k); pg.wait_for_timeout(400)
    print("DCI antes", k0, "· después de barrera nueva en río de", otro["q"], "m³/s:", pg.inner_text("#kpis").split("\n")[1])
    print("lista nuevas:", pg.inner_text(".lista").split("BARRERAS NUEVAS")[-1][:80].replace("\n", " "))
    pg.click('label[for="b2"]'); pg.wait_for_timeout(400)
    pg.uncheck('input[data-grupo="definitiva"]'); pg.wait_for_timeout(400)
    print("E2 con grupo definitivas desmarcado:", pg.inner_text("#kpis").split("\n")[1], "| cabecera:", pg.inner_text(".lista .grupo:nth-child(2) .cab"))
    pg.check('input[data-grupo="definitiva"]'); pg.wait_for_timeout(400)
    print("y marcado de nuevo:", pg.inner_text("#kpis").split("\n")[1])
    pg.screenshot(path=out, full_page=True); print("errores", errs)
    b.close()
