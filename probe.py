import json, re
from playwright.sync_api import sync_playwright
ENV={}
for ln in open("/opt/tablero/.env"):
    if "=" in ln: k,v=ln.strip().split("=",1); ENV[k]=v
U=ENV["LP_USER"]; C=ENV["LP_PASS"]
LOGIN="https://aplicaciones.grupocassa.com/lanzador/index.php/Login"
caps=[]; resps={}
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); ctx=b.new_context(); pg=ctx.new_page()
    def onreq(r):
        if "api_bitacora" in r.url:
            d=None
            try: d=r.post_data
            except: pass
            caps.append((r.method,r.url,d))
    def onresp(rr):
        if "api_bitacora" in rr.url and rr.url not in resps:
            try: resps[rr.url]=rr.text()[:500]
            except: pass
    ctx.on("request",onreq); ctx.on("response",onresp)
    pg.goto(LOGIN,wait_until="domcontentloaded",timeout=60000)
    pg.fill("#usuario",U); pg.fill("#clave",C)
    pg.get_by_role("button",name="Ingresar").click(); pg.wait_for_timeout(7000)
    try: pg.get_by_text(re.compile("Bit.cora de Fallas",re.I)).first.click(timeout=8000)
    except Exception as e: print("tile:",e)
    pg.wait_for_timeout(7000)
    bit=None
    for pp in ctx.pages:
        if "fallas.grupocassa.com" in pp.url: bit=pp
    bit.goto("https://fallas.grupocassa.com/bitacora/Paros?soloParo=1",wait_until="networkidle",timeout=45000)
    bit.wait_for_timeout(6000)
    n0=len(caps)
    print("endpoints antes del clic:",n0, "->",sorted(set(u.split('api_bitacora')[-1].split('?')[0] for m,u,d in caps)))
    clicked=False
    for sel in ["table tbody tr","tr[role='row']",".p-datatable-tbody tr","tbody tr",".ag-row",".grid-row","[role='row']"]:
        try:
            loc=bit.locator(sel)
            if loc.count()>1:
                loc.nth(1 if loc.count()>1 else 0).click(timeout=4000); clicked=True; print("clic en fila con selector:",sel,"(",loc.count(),"filas)"); break
        except Exception as e: pass
    if not clicked:
        for t in ["Ver","Detalle","Seguimiento","Etapas","detalle"]:
            try:
                el=bit.get_by_text(re.compile(t,re.I)).first
                if el.count()>0: el.click(timeout=3000); clicked=True; print("clic texto:",t); break
            except: pass
    print("clic hecho?",clicked)
    bit.wait_for_timeout(7000)
    print("=== NUEVOS endpoints tras clic ===")
    seen=set()
    for m,u,d in caps[n0:]:
        key=u.split('api_bitacora')[-1].split('?')[0]
        print(" ",m,u.split('api_bitacora')[-1][:90])
        if d: print("   body:",d[:200])
        if u in resps and key not in seen: print("   resp:",resps[u]); seen.add(key)
    b.close()
print("=== FIN ===")
