import json, sys
from playwright.sync_api import sync_playwright
url, datos, out = sys.argv[1], sys.argv[2], sys.argv[3]
D = json.load(open(datos))
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1350, "height": 1500}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
    pg.goto(url); pg.wait_for_timeout(1200)
    box = pg.locator("#mapa").bounding_box(); k = box["width"] / D["mapa"]["ancho"]
    ch = next(b for b in D["barreras"] if b["nombre"] == "Chaglla"); cx, cy = box["x"] + ch["xy"][0] * k, box["y"] + ch["xy"][1] * k
    pg.mouse.move(cx, cy)
    for _ in range(4): pg.mouse.wheel(0, -250); pg.wait_for_timeout(60)
    pg.wait_for_timeout(300)
    # tras acercar alrededor de Chaglla, Chaglla sigue bajo el cursor: el clic debe quitarla
    k0 = pg.inner_text("#kpis").split("\n")[1]
    pg.mouse.move(cx + 1, cy + 1); pg.wait_for_timeout(250); print("tooltip tras zoom:", pg.inner_text("#tip")[:70])
    pg.mouse.click(cx, cy); pg.wait_for_timeout(500); print("DCI", k0, "→ tras clic en Chaglla con zoom:", pg.inner_text("#kpis").split("\n")[1])
    # arrastrar no debe poner barreras
    n0 = pg.inner_text("#kpis").split("\n")[-2]
    pg.mouse.move(cx, cy); pg.mouse.down(); pg.mouse.move(cx - 120, cy - 80, steps=8); pg.mouse.up(); pg.wait_for_timeout(400)
    print("barreras activas antes/después de arrastrar:", n0, pg.inner_text("#kpis").split("\n")[-2])
    pg.screenshot(path=out); pg.click("#z-ini"); pg.wait_for_timeout(300)
    print("errores", errs); b.close()
