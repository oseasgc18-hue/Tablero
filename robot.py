import json, sqlite3, datetime, requests, re
from playwright.sync_api import sync_playwright
ENV={}
for ln in open("/opt/tablero/.env"):
    if "=" in ln: k,v=ln.strip().split("=",1); ENV[k]=v
U=ENV["LP_USER"]; C=ENV["LP_PASS"]
LOGIN="https://aplicaciones.grupocassa.com/lanzador/index.php/Login"
GETEXCEL="https://fallas.grupocassa.com/api_bitacora/api/bitacoraWeb/TodosLosParos/getExcel"
INICIO="2026-11-03"; HOY=datetime.date.today().isoformat()
DB="/opt/tablero/tablero.db"
WRITER=ENV.get("WRITER",""); TOKEN=ENV.get("TOKEN","")
def get_data():
    with sync_playwright() as p:
        b=p.chromium.launch(args=["--no-sandbox"]); ctx=b.new_context(); pg=ctx.new_page()
        pg.goto(LOGIN,wait_until="domcontentloaded",timeout=60000)
        pg.fill("#usuario",U); pg.fill("#clave",C)
        pg.get_by_role("button",name="Ingresar").click(); pg.wait_for_timeout(7000)
        if "Inicio" not in pg.url: raise SystemExit("LOGIN FALLO "+pg.url)
        try: pg.get_by_text(re.compile("Bit.cora de Fallas",re.I)).first.click(timeout=8000)
        except Exception as e: print("tile:",e)
        pg.wait_for_timeout(7000)
        bit=None
        for pp in ctx.pages:
            if "fallas.grupocassa.com" in pp.url: bit=pp
        bit.goto("https://fallas.grupocassa.com/bitacora/Paros?soloParo=1",wait_until="networkidle",timeout=45000)
        bit.wait_for_timeout(5000)
        body={"FechaInicio":INICIO,"FechaFinal":HOY,"SinFecha":0,"Etapas":"1,2,3,5,7","SoloSinDependencia":0,"IncluirAnulados":1,"Login":U,"ModoConsulta":0,"IncluirAvisosAbiertos":0}
        r=bit.request.post(GETEXCEL,data=json.dumps(body),headers={"Content-Type":"application/json"})
        data=json.loads(r.text()); b.close(); return data
def g(r,k):
    v=r.get(k)
    return "" if v is None or str(v).strip().lower() in ("ninguno","none") else str(v).strip()
def dtp(s):
    s=g_raw(s)
    if not s: return None
    s=s.replace("T"," ").split(".")[0]
    for f in ("%Y-%m-%d %H:%M:%S","%Y-%m-%d","%d/%m/%Y %H:%M:%S","%d/%m/%Y"):
        try: return datetime.datetime.strptime(s,f)
        except: pass
    return None
def g_raw(v):
    return "" if v is None or str(v).strip().lower() in ("ninguno","none") else str(v).strip()
def iso(d): return d.strftime("%Y-%m-%dT%H:%M:%S") if d else ""
def dur_secs(s):
    s=g_raw(s)
    if not s: return 0
    try:
        if ":" in s:
            p=[float(x) for x in s.split(":")]
            if len(p)==3: return int(p[0]*3600+p[1]*60+p[2])
            if len(p)==2: return int(p[0]*60+p[1])
        return int(float(s.replace(",","."))*3600)
    except: return 0
def row_of(r):
    s=dtp(r.get("FechaInicio")); e=dtp(r.get("FechaFin"))
    if s and (not e or e<=s):
        sec=dur_secs(r.get("Duracion"))
        if sec>0: e=s+datetime.timedelta(seconds=sec)
    anu="No" if g(r,"Anulado") in ("0","","No") else "Si"
    return [g(r,"IdParo"), g(r,"IdLog"), g(r,"CodEquipo"), g(r,"NomFlota"), g(r,"NomLegal"),
            g(r,"TipoParo"), g(r,"Estado"), iso(s), iso(e), g(r,"Duracion"), g(r,"Mecanico"),
            g(r,"Dependencia"), g(r,"NomRazon"), g(r,"Paro"), g(r,"DsMunici"), g(r,"DsDepto"),
            g(r,"NomRegion"), g(r,"NombreEquipo"), g(r,"TallerMovil"), anu]
data=get_data()
print("N:",len(data))
rows=[row_of(r) for r in data if g(r,"IdParo")]
cf=sum(1 for x in rows if x[8] and x[8]!=x[7])
con_dur=sum(1 for r in data if dur_secs(r.get("Duracion"))>0)
dias=sorted(set(x[7][:10] for x in rows if x[8] and x[8]!=x[7]))
print("FILAS:",len(rows),"CON DURACION REAL:",cf,"(campo Duracion>0:",con_dur,")")
print("DIAS CON PAROS:",len(dias),"->",dias[:6],"...",dias[-3:] if len(dias)>6 else "")
print("MAS RECIENTE:",max((x[7] for x in rows if x[7]),default=""))
ej=[x for x in rows if x[8] and x[8]!=x[7] and x[13] in ("CORRECTIVO","PREVENTIVO")][:1]
print("EJEMPLO MECANICO:",ej[0] if ej else "NINGUNO")
con=sqlite3.connect(DB); cur=con.cursor()
cur.execute("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT)")
cur.execute("INSERT OR REPLACE INTO meta VALUES('n',?)",(str(len(rows)),)); con.commit(); con.close()
resp=requests.post(WRITER,json={"token":TOKEN,"rows":rows},timeout=180)
print("RESPUESTA HOJA:",resp.status_code,resp.text[:150])
