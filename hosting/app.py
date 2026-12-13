import json, base64, os, re
from tempfile import TemporaryDirectory
from io import BytesIO
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool
os.environ["OMP_NUM_THREADS"]="1"
os.environ["OPENBLAS_NUM_THREADS"]="1"
from inventory.store import Store
from inventory.webserver import ASSETS, handler_for, SHEET
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
def invoke(path, body, headers, store):
    class Adapter(handler_for(store)):
        def __init__(self):
            self.path = path
            self.rfile = BytesIO(body)
            self.wfile = BytesIO()
            self.headers = headers
            self.server = type("Server", (), {"server_port": 80})()
            self.response_headers = {}

        def send_response(self, code):
            self.status = int(code)

        def send_header(self, key, value):
            self.response_headers[key] = value

        def end_headers(self):
            pass

    handler = Adapter()
    if body:
        handler.do_POST()
    else:
        handler.do_GET()
    return Response(handler.wfile.getvalue(), handler.status, handler.response_headers)


def dispatch(path, body):
    with TemporaryDirectory() as name:
        store=Store(name)
        match=SHEET.fullmatch(path.split('?')[0])
        if match:
            data=json.loads(body)
            report=data["report"]
            history=report.pop("history",[])
            with store.connect() as db:
                db.execute("INSERT INTO sheets VALUES (?,?)",(match[1],json.dumps(report)))
                db.executemany("INSERT INTO history(sheet,event) VALUES (?,?)",[(match[1],json.dumps(event)) for event in history])
            body=json.dumps(data["change"]).encode() if match[2]=="review" else b""
        res=invoke(path,body,{"Content-Length":str(len(body))},store)
        if path=="/api/sheets" and res.status_code==201:
            item=json.loads(res.body)
            image=(store.directory/(item["sheet"]+".png")).read_bytes()
            if len(image)>2600000:
                return error("Try a smaller scan or an example sheet.")
            item["aligned"]=base64.b64encode(image).decode()
            return JSONResponse(item,201,headers={"Cache-Control":"no-store"})
        return res

def error(message):
    return JSONResponse({"error":message},400)

@app.api_route("/{path:path}",methods=["GET","POST"])
async def route(request:Request):
    path=request.url.path
    if path=="/check" and request.headers.get("host")==os.getenv("VERCEL_URL") and os.getenv("VERCEL_ENV")=="preview":
        return await run_in_threadpool(smoke_check)
    body=bytearray()
    if request.method=="GET":
        if path in ("/", "/app.js"):
            from pathlib import Path
            asset = Path(__file__).parent / "web" / ASSETS[path][0]
            if asset.is_file():
                return Response(asset.read_bytes(), media_type=ASSETS[path][1],
                    headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff",
                             "Content-Security-Policy":"default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"})
        if path not in ASSETS and not path.startswith("/api/example"):
            return error("Open the workspace first.")
    else:
        if request.headers.get("origin")!="https://"+request.headers.get("host",""):
            return error("Reopen the hosted workspace.")
        m=SHEET.fullmatch(path)
        if path not in ("/api/quality","/api/sheets") and not (m and m[2] in ("review","csv","json")):
            return error("Unknown operation.")
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body)>3800000:
                return error("Use an image smaller than 2.7 MB.")
        if not body: return error("Missing request.")
    try:
        # Only downloads consume query parameters. Asset paths must be stable
        # when a shared URL includes campaign tags or Vercel preview tokens.
        if path.endswith(("/csv", "/json")) and request.url.query:
            path += "?" + request.url.query
        return await run_in_threadpool(dispatch,path,bytes(body))
    except (ValueError,KeyError,AttributeError,TypeError,IndexError,OSError):
        return error("Check the scan or reopen the example.")

def smoke_check():
    image=dispatch("/api/example",b"").body
    created=dispatch("/api/sheets",json.dumps({"image":base64.b64encode(image).decode()}).encode())
    assert created.status_code==201
    obj=json.loads(created.body)
    report=obj["report"]
    path="/api/sheets/"+obj["sheet"]
    change=dict(action="approve",row=report["rows"][0]["id"],sku=next(iter(report["catalogue"]["items"])),quantity="3",revision=0)
    reviewed=dispatch(path+"/review",json.dumps(dict(report=report,change=change)).encode())
    assert reviewed.status_code==200
    result=json.loads(reviewed.body)
    payload=json.dumps(dict(report=result['report'])).encode()
    return dict(rows=len(report["rows"]),approved=result["reconciliation"]["approved_sum"],csv=dispatch(path+"/csv?revision=1",payload).status_code,export=dispatch(path+"/json?revision=1",payload).status_code)
