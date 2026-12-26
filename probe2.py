import json, re
from playwright.sync_api import sync_playwright
ENV={}
for ln in open("/opt/tablero/.env"):
    if "=" in ln: k,v=ln.strip().split("=",1); ENV[k]=v
U=ENV["LP_USER"]; C=ENV["LP_PASS"]
LOGIN="https://aplicaciones.grupocassa.com/lanzador/index.php/Login"
FRENTE={"7300001011","7300001012","7300001013","7300001821","7300001822","7300001823","7300001824","7300001955","7300001956","7300001636","7300001916","7300001915","7300000899","7300000900","7300001900","7300001995"}
cap={"body":None,"resp":None}
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); ctx=b.new_context(); pg=ctx.new_page()
    def onreq(r):
        if "getListado" in r.url and cap["body"] is None:
            try: cap["body"]=r.post_data
            except: pass
    def onresp(rr):
        if "getListado" in rr.url and cap["resp"] is None:
            try: cap["resp"]=rr.text()
            except: pass
    ctx.on("request",onreq); ctx.on("response",onresp)
    pg.goto(LOGIN,wait_until="domcontentloaded",timeout=60000)
    pg.fill("#usuario",U); pg.fill("#clave",C)
    pg.get_by_role("button",name="Ingresar").click(); pg.wait_for_timeout(7000)
    try: pg.get_by_text(re.compile("Bit.cora de Fallas",re.I)).first.click(timeout=8000)
    except: pass
    pg.wait_for_timeout(7000)
    bit=None
    for pp in ctx.pages:
        if "fallas.grupocassa.com" in pp.url: bit=pp
    bit.goto("https://fallas.grupocassa.com/bitacora/Paros?soloParo=1",wait_until="networkidle",timeout=45000)
    bit.wait_for_timeout(8000)
    b.close()
print("BODY getListado:",cap["body"])
if not cap["resp"]:
    print("NO HUBO RESPUESTA getListado"); raise SystemExit
try: data=json.loads(cap["resp"])
except Exception as e: print("no json:",e); print(cap["resp"][:300]); raise SystemExit
rows=data if isinstance(data,list) else data.get("data") or data.get("Listado") or data.get("rows") or []
print("TOTAL registros getListado:",len(rows))
if not rows: print("vacio; keys:",list(data.keys()) if isinstance(data,dict) else type(data)); raise SystemExit
print("\n=== KEYS de un registro ===")
print(list(rows[0].keys()))
# detectar campo de equipo
eqfields=[k for k in rows[0] if str(rows[0].get(k)) and re.match(r"^73000",str(rows[0].get(k) or ""))]
print("campos con codigo equipo:",eqfields)
def isfrente(r):
    for k in r:
        if str(r.get(k)) in FRENTE: return True
    return False
fr=[r for r in rows if isfrente(r)]
print("paros FRENTE en getListado:",len(fr))
# campos candidatos a fecha/duracion
cand=[k for k in rows[0] if re.search(r"fecha|hora|dur|etapa|fin|tiempo",k,re.I)]
print("\ncampos fecha/hora/dur/etapa:",cand)
print("\n=== cuantos FRENTE traen cada campo poblado ===")
for k in cand:
    n=sum(1 for r in fr if r.get(k) not in (None,"",0,"0"))
    print(f"  {k}: {n}/{len(fr)}")
print("\n=== 2 registros FRENTE completos ===")
for r in fr[:2]:
    print(json.dumps({k:r.get(k) for k in cand+['IdParo','NomEstado','Estado','NomFlota','Paro','TipoParo']},ensure_ascii=False,default=str))
print("=== FIN2 ===")
