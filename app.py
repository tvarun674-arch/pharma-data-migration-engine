import json,os,csv
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from migration import Migration
def handler(service):
    class Handler(BaseHTTPRequestHandler):
        def reply(self,status,data,kind="application/json"):
            self.send_response(status);self.send_header("Content-Type",kind);self.end_headers()
            self.wfile.write((json.dumps(data) if kind=="application/json" else data).encode())
        def do_GET(self):
            try:
                if self.path=="/": return self.reply(200,PAGE,"text/html; charset=utf-8")
                if self.path=="/batches": return self.reply(200,service.batches())
                if self.path.startswith("/batches/"): return self.reply(200,service.report(int(self.path.split("/")[-1])))
                self.reply(404,{"error":"Unknown endpoint"})
            except ValueError as e: self.reply(400,{"error":str(e)})
        def do_POST(self):
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0<size<=2000000: raise ValueError("Invalid request size")
                d=json.loads(self.rfile.read(size))
                if self.path=="/ingest": return self.reply(201,service.ingest(**d))
                if self.path=="/rollback": return self.reply(200,service.rollback(d["batch"]))
                self.reply(404,{"error":"Unknown endpoint"})
            except (ValueError,TypeError,KeyError,csv.Error) as e: self.reply(400,{"error":str(e)})
    return Handler
PAGE="""<!doctype html><meta charset=utf-8><title>Pharma Migration</title><style>body{font:16px system-ui;background:#edf2f7;color:#18334c;max-width:1000px;margin:30px auto;padding:20px}section{background:white;padding:20px;margin:15px 0;border-radius:8px}textarea{width:95%;height:140px}input,button,select{padding:9px;margin:5px}button{background:#176b78;color:white;border:0}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><h1>Pharmaceutical Migration Console</h1><p>Synthetic records only. Local educational prototype.</p><section><h2>Source and mapping</h2><input type=file id=file><select id=fmt><option>csv</option><option>json</option></select><textarea id=source>product_code,product_name
A01,Sample Drug
A01,Duplicate
A02,</textarea><input id=key value=product_code><input id=name value=product_name><input id=hash placeholder="Expected SHA-256 (optional)"><button onclick="ingest()">Validate and migrate</button></section><section><h2>Batch reconciliation</h2><button onclick="load()">Refresh batches</button><input id=batch type=number placeholder="Batch ID"><button onclick="report()">Inspect batch</button><button onclick="rollback()">Rollback batch</button><pre id=inventory></pre></section><section><h2>Execution result and quarantine</h2><pre id=out></pre></section><script>const el=x=>document.getElementById(x),v=x=>el(x).value;el('file').onchange=async()=>{const f=el('file').files[0];if(f){el('source').value=await f.text();el('fmt').value=f.name.endsWith('.json')?'json':'csv'}};async function api(p,d){const r=await fetch(p,d===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)});const j=await r.json();if(!r.ok)throw Error(JSON.stringify(j));return j}async function run(fn){try{el('out').textContent=JSON.stringify(await fn(),null,2);await load()}catch(e){el('out').textContent=e.message}}function ingest(){run(()=>api('/ingest',{source:v('source'),fmt:v('fmt'),mapping:{id:v('key'),name:v('name')},expected:v('hash')||null}))}function report(){run(()=>api('/batches/'+v('batch')))}function rollback(){if(confirm('Rollback this batch?'))run(()=>api('/rollback',{batch:Number(v('batch'))}))}async function load(){try{el('inventory').textContent=JSON.stringify(await api('/batches'),null,2)}catch(e){el('inventory').textContent=e.message}}load()</script>"""
if __name__=="__main__":
    ThreadingHTTPServer((os.environ.get("HOST","127.0.0.1"),int(os.environ.get("PORT","8000"))),handler(Migration(os.environ.get("APP_DB","migration.db")))).serve_forever()
