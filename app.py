import os, json, sqlite3, time, threading, logging
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import urlparse
from flask import Flask, jsonify, request, send_from_directory, abort
import requests

app = Flask(__name__, static_folder="static")
VERSION = Path(__file__).with_name("VERSION").read_text().strip()
DB = Path(os.getenv("DATA_DIR", "./data")) / "traffic.sqlite3"
PARIS = ZoneInfo("Europe/Paris")
lock = threading.Lock()
last_attempt = 0
last_diagnostic = None
log = logging.getLogger("mobility")

def db():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    return c

def init():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with db() as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("CREATE TABLE IF NOT EXISTS incidents(id TEXT PRIMARY KEY, payload TEXT NOT NULL, first_seen INTEGER, last_seen INTEGER, active INTEGER)")
        c.execute("CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")

def meta(c, key, value):
    c.execute("INSERT INTO meta VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,str(value)))

def parse_rows(value, name):
    if isinstance(value, dict):
        if any(not isinstance(v, dict) for v in value.values()):
            raise ValueError("Format PRIM inattendu: "+name)
        value = [dict(v, id=v.get("id", k)) for k,v in value.items()]
    if not isinstance(value,list) or any(not isinstance(x,dict) for x in value):
        raise ValueError("Format PRIM inattendu: "+name)
    return value


def normalize(data):
    if not isinstance(data,dict) or not all(k in data for k in ("disruptions","lines")):
        raise ValueError("Réponse PRIM non reconnue")
    disruptions = parse_rows(data["disruptions"], "disruptions")
    line_rows = parse_rows(data["lines"], "lines")
    lines = {str(x["id"]): x for x in line_rows if x.get("id")}
    objects_by_disruption = {}
    lines_by_disruption = {}

    def associate(o, parent_id=None):
        ids = o.get("disruptionIds", [])
        if not isinstance(ids, list):
            raise ValueError("Format PRIM inattendu: disruptionIds")
        obj_id = o.get("id")
        obj_type = o.get("type")
        # A stop-level disruption still belongs to the enclosing line.
        line_id = parent_id
        if line_id is None and obj_id is not None and str(obj_id) in lines:
            line_id = str(obj_id)
        obj = {"id": obj_id, "name": o.get("name"), "type": obj_type}
        for disruption_id in ids:
            ident = str(disruption_id)
            object_key = (str(obj_type), str(obj_id), str(o.get("name")) if obj_id is None else "")
            objects_by_disruption.setdefault(ident, {})[object_key] = obj
            if line_id is not None and line_id in lines:
                line = lines[line_id]
                lines_by_disruption.setdefault(ident, {})[line_id] = {
                    "id": line_id,
                    "name": line.get("shortName") or line.get("name") or line_id,
                    "mode": line.get("mode"),
                    "networkId": line.get("networkId")
                }

    # PRIM v2: impactedObjects nested under each line. Keep compatibility
    # with the earlier flat structure when it is explicitly provided.
    if disruptions and line_rows and "impactedObjects" not in data and not any("impactedObjects" in line for line in line_rows):
        raise ValueError("Format PRIM inattendu: lines.impactedObjects")
    for line in line_rows:
        if not line.get("id"):
            raise ValueError("Format PRIM inattendu: line.id")
        for obj in parse_rows(line.get("impactedObjects", []), "lines.impactedObjects"):
            associate(obj, str(line["id"]))
    if "impactedObjects" in data:
        for obj in parse_rows(data["impactedObjects"], "impactedObjects"):
            associate(obj)

    result = []
    for d in disruptions:
        if not d.get("id"):
            raise ValueError("Format PRIM inattendu: disruption.id")
        ident = str(d["id"])
        result.append({
            "id": ident,
            "title": str(d.get("title") or "Information trafic"),
            "message": str(d.get("message") or d.get("shortMessage") or ""),
            "severity": str(d.get("severity") or "INFORMATION"),
            "cause": str(d.get("cause") or ""),
            "updated": str(d.get("lastUpdate") or ""),
            "periods": d.get("applicationPeriods") or [],
            "objects": list(objects_by_disruption.get(ident, {}).values()),
            "lines": list(lines_by_disruption.get(ident, {}).values())
        })
    return result


def diagnostic_sample(value, depth=0):
    """Bounded sample: retain mapping keys and representative nested records."""
    if depth >= 9:
        return {"type": type(value).__name__, "count": len(value)} if isinstance(value, (dict, list)) else str(value)[:300]
    if isinstance(value, dict):
        limit = 30 if depth == 0 else 8
        sample = {}
        for k, v in list(value.items())[:limit]:
            name = str(k)[:200]
            if any(word in name.lower().replace("_", "").replace("-", "") for word in ("apikey", "authorization", "password", "secret", "token", "cookie", "credential")):
                sample[name] = "[masqué]"
            else:
                sample[name] = diagnostic_sample(v, depth+1)
        if len(value) > limit:
            sample["__diagnostic_omitted_keys__"] = len(value)-limit
        return sample
    if isinstance(value, list):
        return [diagnostic_sample(v, depth+1) for v in value[:2]]
    if isinstance(value, str):
        return value[:700] + ("…" if len(value)>700 else "")
    return value


def diagnostic_report(data, status, content_type, size, key):
    structure = []
    if isinstance(data, dict):
        for k, v in list(data.items())[:50]:
            structure.append({"key": str(k)[:200], "type": type(v).__name__,
                              "count": len(v) if isinstance(v, (dict, list)) else None})
    report = {"timestamp": datetime.now(PARIS).isoformat(),
              "http": status, "content_type": content_type[:100], "bytes": size,
              "root_type": type(data).__name__, "structure": structure}
    sample = diagnostic_sample(data)
    # Keep valid JSON even when the response is very large.
    excerpt = json.dumps(sample, ensure_ascii=False, indent=2)
    if len(excerpt) > 16000 and isinstance(sample, dict):
        excerpt = json.dumps({k: diagnostic_sample(v, 5) for k,v in sample.items()}, ensure_ascii=False, indent=2)
    report["sample"] = excerpt[:16000]
    report["sample_truncated"] = len(excerpt)>16000
    output = json.dumps(report, ensure_ascii=False, indent=2)
    if key:
        output = output.replace(key, "[masqué]")
        output = output.replace(json.dumps(key, ensure_ascii=False)[1:-1], "[masqué]")
    return output


def refresh():
    global last_attempt, last_diagnostic
    if not lock.acquire(False): return "Collecte déjà en cours"
    try:
        if time.monotonic()-last_attempt<30 and last_attempt: return "Collecte récente"
        last_attempt=time.monotonic()
        last_diagnostic = None
        url=os.getenv("PRIM_URL","").strip() or "https://prim.iledefrance-mobilites.fr/marketplace/disruptions_bulk/disruptions/v2"
        if url.rstrip("/") == "https://prim.iledefrance-mobilites.fr/marketplace/disruptions_bulk":
            url = "https://prim.iledefrance-mobilites.fr/marketplace/disruptions_bulk/disruptions/v2"
        key=os.getenv("PRIM_API_KEY","").strip()
        if not key: raise ValueError("Configurer PRIM_API_KEY")
        parsed=urlparse(url)
        if parsed.scheme!="https" or parsed.hostname!="prim.iledefrance-mobilites.fr" or parsed.username or parsed.password or parsed.port not in (None,443):
            raise ValueError("URL PRIM invalide")
        with requests.get(url,headers={"apiKey":key,"Accept":"application/json"},timeout=(5,25),allow_redirects=False,stream=True) as response:
            status = response.status_code
            content_type = response.headers.get("Content-Type","")
            if status!=200:
                last_diagnostic = json.dumps({"timestamp":datetime.now(PARIS).isoformat(),"http":status,"content_type":content_type[:100],"message":"Réponse HTTP non valide; corps non conservé."},ensure_ascii=False,indent=2).replace(key,"[masqué]")
                raise ValueError("PRIM HTTP "+str(status))
            chunks=bytearray()
            for chunk in response.iter_content(65536):
                chunks.extend(chunk)
                if len(chunks)>20_000_000: raise ValueError("Réponse PRIM trop volumineuse")
        data = json.loads(chunks)
        last_diagnostic = diagnostic_report(data, status, content_type, len(chunks), key)
        rows=normalize(data)
        now=int(time.time())
        with db() as c:
            c.execute("UPDATE incidents SET active=0 WHERE active=1")
            for row in rows:
                c.execute("INSERT INTO incidents VALUES (?,?,?,?,1) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,last_seen=excluded.last_seen,active=1",(row["id"],json.dumps(row,ensure_ascii=False),now,now))
            c.execute("DELETE FROM incidents WHERE active=0 AND last_seen<?",(now-365*86400,))
            meta(c,"success",now)
            meta(c,"error","")
        return "OK"
    except Exception as exc:
        # Never log headers, URL query, key or response body.
        message=str(exc) if isinstance(exc,ValueError) and not isinstance(exc,json.JSONDecodeError) else "Collecte ou format PRIM indisponible"
        if len(message)>160: message="Format PRIM invalide"
        with db() as c: meta(c,"error",message)
        return "Erreur de collecte"
    finally:
        lock.release()

def worker():
    while True:
        try: refresh()
        except Exception: log.error("Collecte indisponible")
        time.sleep(300)

@app.after_request
def headers(response):
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Content-Security-Policy"]="default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
    response.headers["Cache-Control"]="no-store"
    return response

@app.get("/")
def index(): return send_from_directory(app.static_folder,"index.html")
@app.get("/sw.js")
def sw(): return send_from_directory(app.static_folder,"sw.js")
@app.get("/healthz")
def health():
    with db() as c: c.execute("SELECT 1 FROM meta LIMIT 1")
    return jsonify(ok=True,version=VERSION)
@app.get("/api/traffic")
def traffic():
    history=request.args.get("history")=="1"
    with db() as c:
        m=dict(c.execute("SELECT key,value FROM meta").fetchall())
        records=c.execute("SELECT * FROM incidents WHERE active=? ORDER BY last_seen DESC LIMIT 3000",(0 if history else 1,)).fetchall()
    return jsonify(version=VERSION,build="0007",last_success=int(m.get("success",0)),error=m.get("error",""),collecting=lock.locked(),incidents=[dict(json.loads(r["payload"]),first_seen=r["first_seen"],last_seen=r["last_seen"],active=bool(r["active"])) for r in records])
@app.get("/api/diagnostic/prim")
def prim_diagnostic():
    # Protected by the same Authelia router as the rest of the app.
    # No outbound request, no full payload, no database persistence.
    with db() as c:
        m=dict(c.execute("SELECT key,value FROM meta").fetchall())
    snapshot=last_diagnostic
    result="2N Mobilité v"+VERSION+" · build 0007\n"
    result+="Collecte en cours : "+("oui" if lock.locked() else "non")+"\n"
    result+="Erreur de collecte : "+(m.get("error") or "aucune")+"\n"
    result+=snapshot or "Aucun échantillon JSON disponible. Actualiser le trafic et réessayer."
    key=os.getenv("PRIM_API_KEY","").strip()
    if key: result=result.replace(key,"[masqué]")
    return jsonify(available=snapshot is not None,collecting=lock.locked(),report=result)

@app.post("/api/refresh")
def manual():
    if request.headers.get("Origin")!="https://idf.deuzenne.net" and not (os.getenv("DEV")=="1" and request.headers.get("Origin")==request.host_url.rstrip("/")): abort(403)
    if request.headers.get("X-2N-Request")!="refresh": abort(403)
    threading.Thread(target=refresh,daemon=True).start()
    return jsonify(accepted=True),202

if __name__=="__main__":
    from waitress import serve
    init()
    threading.Thread(target=worker,daemon=True).start()
    serve(app,host="0.0.0.0",port=8080,threads=6)
