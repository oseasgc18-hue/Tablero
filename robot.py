import json, sqlite3, datetime, requests, re
from playwright.sync_api import sync_playwright
ENV={}
for ln in open("/opt/tablero/.env"):
    if "=" in ln: k,v=ln.strip().split("=",1); ENV[k]=v
U=ENV["LP_USER"]; C=ENV["LP_PASS"]
LOGIN="https://aplicaciones.grupocassa.com/lanzador/index.php/Login"
BASE="https://fallas.grupocassa.com/api_bitacora/api/bitacoraWeb/TodosLosParos/"
GETEXCEL=BASE+"getExcel"; GETLISTADO=BASE+"getListado"
INICIO="2026-11-03"; HOY=datetime.date.today().isoformat()
DB="/opt/tablero/tablero.db"
WRITER=ENV.get("WRITER",""); TOKEN=ENV.get("TOKEN","")
BODY={"FechaInicio":INICIO,"FechaFinal":HOY,"SinFecha":0,"Etapas":"1,2,3,5,7","SoloSinDependencia":0,"IncluirAnulados":1,"Login":U,"ModoConsulta":0,"IncluirAvisosAbiertos":0}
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
        h={"Content-Type":"application/json"}
        rx=bit.request.post(GETEXCEL,data=json.dumps(BODY),headers=h); dx=json.loads(rx.text())
        rl=bit.request.post(GETLISTADO,data=json.dumps(BODY),headers=h)
        try: dl=json.loads(rl.text())
        except: dl=[]
        b.close(); return dx,dl
def g_raw(v):
    return "" if v is None or str(v).strip().lower() in ("ninguno","none","null") else str(v).strip()
def g(r,k): return g_raw(r.get(k))
def dtp(s):
    s=g_raw(s)
    if not s: return None
    s=s.replace("T"," ").split(".")[0]
    for f in ("%Y-%m-%d %H:%M:%S","%Y-%m-%d","%d/%m/%Y %H:%M:%S","%d/%m/%Y"):
        try: return datetime.datetime.strptime(s,f)
        except: pass
    return None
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
def horas(s):
    s=g_raw(s)
    if not s: return 0.0
    try: return float(s.replace(",","."))
    except: return 0.0
dx,dl=get_data()
# mapa getListado por IdParo: inicio real, etapa(nombre), inicio de etapa actual, tiempo estandar
LM={}
for r in (dl if isinstance(dl,list) else []):
    idp=g(r,"IdParo")
    if not idp: continue
    fi=g(r,"FechaInicio"); hi=g(r,"HoraInicio")
    ini=(fi+" "+hi) if fi and hi else fi
    LM[idp]={"ini":dtp(ini),"etapa":g(r,"NomEstado"),"fetapa":dtp(g(r,"FechaInicioEtapa")),"std":horas(r.get("TiempoEstandarOk"))}
def row_of(r):
    idp=g(r,"IdParo"); m=LM.get(idp,{})
    # INICIO: preferir hora real de getListado
    s=m.get("ini") or dtp(r.get("FechaInicio"))
    # FIN: real -> duracion -> inicio de etapa de cierre -> tiempo estandar
    e=None; origen=""
    ef=dtp(r.get("FechaFin"))
    sec=dur_secs(r.get("Duracion"))
    fet=m.get("fetapa"); std=m.get("std",0)
    if s and ef and ef>s: e=ef; origen="real"
    elif s and sec>0: e=s+datetime.timedelta(seconds=sec); origen="dur"
    elif s and fet and (fet-s).total_seconds()>60: e=fet; origen="etapa"
    elif s and std>0: e=s+datetime.timedelta(hours=std); origen="std"
    elif s: e=s; origen="cero"
    dh=round((e-s).total_seconds()/3600,2) if (s and e) else 0
    etapa=m.get("etapa") or g(r,"Estado")
    # El campo "Anulado" de getExcel no es fiable (marcaba como anulados los paros Cerrado).
    # Todos los paros devueltos estan en un estado real (Sin atencion..Cerrado) = validos.
    anu="No"
    return ([g(r,"IdParo"), g(r,"IdLog"), g(r,"CodEquipo"), g(r,"NomFlota"), g(r,"NomLegal"),
            g(r,"TipoParo"), etapa, iso(s), iso(e), dh, g(r,"Mecanico"),
            g(r,"Dependencia"), g(r,"NomRazon"), g(r,"Paro"), g(r,"DsMunici"), g(r,"DsDepto"),
            g(r,"NomRegion"), g(r,"NombreEquipo"), g(r,"TallerMovil"), anu], origen)
pares=[row_of(r) for r in dx if g(r,"IdParo")]
rows=[p[0] for p in pares]
rows.sort(key=lambda x: x[7] or "")   # ordenado por fecha de inicio
# diagnostico
from collections import Counter
orig=Counter(p[1] for p in pares)
cf=sum(1 for x in rows if x[9]>0)
dias=sorted(set(x[7][:10] for x in rows if x[7]))
print("N getExcel:",len(dx),"N getListado:",len(dl) if isinstance(dl,list) else "?")
print("FILAS:",len(rows),"CON DURACION>0:",cf)
print("ORIGEN FIN:",dict(orig))
print("DIAS CON PAROS:",len(dias),"->",dias[:4],"...",dias[-3:] if len(dias)>6 else "")
print("MAS RECIENTE:",max((x[7] for x in rows if x[7]),default=""))
con=sqlite3.connect(DB); cur=con.cursor()
cur.execute("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT)")
cur.execute("INSERT OR REPLACE INTO meta VALUES('n',?)",(str(len(rows)),)); con.commit(); con.close()
resp=requests.post(WRITER,json={"token":TOKEN,"rows":rows},timeout=180)
print("RESPUESTA HOJA:",resp.status_code,resp.text[:150])
