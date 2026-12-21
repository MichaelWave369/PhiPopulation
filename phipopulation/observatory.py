"""Same-origin, loopback-only Observatory. Run with python -m phipopulation.observatory."""
import argparse
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
from uuid import uuid4

from . import journal
from .institutions import Lab
from .ledger import Ledger
from .population import canonical, digest
from .scenario import load, unique, validate
from .social import Social

RUN = re.compile(r"[a-f0-9]{32}\Z")
ASSET = re.compile(r"/assets/[a-zA-Z0-9_.-]+\.(?:js|css)\Z")
WIRE = 32768
RUN_CAP = 64

def demo(scene,folder):
    social = Social(scene,initial=2)
    folks = list(social.members)
    a,b,c = folks[:3]
    for who in (a,b):
        social.event(who,"join")
    social.event(a,"collaborate",target=b,text="Compare simulated field notes")
    social.event(b,"decline")
    social.event(a,"collaborate",target=b,text="Offer another optional project")
    social.event(c,"request",amount=3)
    lab = Lab(scene)
    report = []
    for choice in ("no-anc","project-pool","adverse-overhead"):
        key = lab.submit(a,choice,contribution=0 if choice=="no-anc" else 2)
        lab.vote(key,a,"join")
        lab.vote(key,b,"join")
        report.append(lab.fork(key,scene["seed"]))
    ledger_path = folder/"ledger.sqlite"
    if not ledger_path.exists():
        pending = folder/(uuid4().hex+".staged.sqlite")
        ledger = Ledger.create(pending,"demo",{"A":100,"B":50,"C":0})
        A,B = ledger.witness("A"),ledger.witness("B")
        for i in range(3):
            terms = {"payer":"A","recipient":"B","amount":20,"gift":i!=2,"condition":"none" if i!=2 else "receipt","expiry":3}
            offer = ledger.transition(A,"offer",f"offer-{i}",terms=terms)["value"]
            k = {"contract":offer["contract"],"terms_sha":offer["terms_sha256"]}
            ledger.transition(A,"accept",f"accept-a-{i}",**k)
            if i==0:
                ledger.transition(B,"refuse","gift-refused",**k)
                continue
            ledger.transition(B,"accept",f"accept-b-{i}",**k)
            if i==2:
                ledger.transition(A,"mark-delivered","modeled-delivery",**k)
            ledger.transition(A,"settle",f"pay-{i}",**k)
        os.replace(pending,ledger_path)
    ledger = Ledger(ledger_path,"demo")
    return {"social":social.events,"institution":report,"ledger":ledger.inspect(),"receipts":ledger.receipts(),
            "resource_balance":social.resources,"unmet":social.unmet}

def make_handler(dist, root, port):
    origin = f"http://127.0.0.1:{port}"
    host = f"127.0.0.1:{port}"
    token = secrets.token_urlsafe(24)
    scene_path = Path(__file__).resolve().parent.parent/"examples"/"commons.json"

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"
        def setup(self):
            self.request.settimeout(3)
            super().setup()

        def emit(self,data, status=200, content="application/json; charset=utf-8"):
            self.send_response(status)
            self.send_header("Content-Type",content)
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(data)

        def reply(self,body,status=200):
            self.emit(canonical(body)+b"\n",status)

        def guard(self,mutating):
            if self.headers.get_all("Host") != [host]:
                return False
            if mutating:
                return (self.headers.get_all("Origin")==[origin] and
                        self.headers.get_all("X-Phi-Local")==[token] and
                        self.headers.get_all("Content-Type")==["application/json"] and
                        not self.headers.get_all("Transfer-Encoding"))
            return self.headers.get("Origin") in (None,origin)

        def do_GET(self):
            if not self.guard(False):
                return self.reply({"error":"origin refused"},403)
            if self.path == "/api/startup":
                return self.reply({"token":token,"scenario":load(scene_path),"classification":"RULE_SIMULATION",
                                   "model":"UNAVAILABLE (no live verification in this Studio)"})
            if self.path=="/" or ASSET.fullmatch(self.path):
                source=dist/("index.html" if self.path=="/" else self.path[1:])
                if source.is_file():
                    mime="text/html" if self.path=="/" else ("text/css" if self.path.endswith(".css") else "text/javascript")
                    return self.emit(source.read_bytes(),content=mime+"; charset=utf-8")
            self.reply({"error":"no such route"},404)

        def do_POST(self):
            if self.path!="/api/operate" or not self.guard(True):
                return self.reply({"error":"local session or origin refused"},403)
            try:
                length = self.headers.get_all("Content-Length")
                if length is None or len(length)!=1 or not length[0].isdigit() or not 0<int(length[0])<=WIRE:
                    raise ValueError("invalid request size")
                data=json.loads(self.rfile.read(int(length[0])).decode("utf-8"),object_pairs_hook=unique)
                body=operate(data,root,scene_path)
            except (OSError,ValueError,TypeError,KeyError,RecursionError,sqlite3.Error) as exc:
                return self.reply({"error":str(exc)[:240] if isinstance(exc,ValueError) else "invalid local request"},400)
            if isinstance(body,bytes):
                return self.emit(body)
            self.reply(body)
    return Handler

def operate(data,root,scene_path):
    if type(data) is not dict:
        raise ValueError("invalid request")
    op=data.get("op")
    allowed={"start":{"op","seed","size"},"view":{"op","run"},"step":{"op","run","tick"},
             "resume":{"op","run","tick"},"pause":{"op","run"},"replay":{"op","run"},
             "branch":{"op","run"},"export":{"op","run"},"import":{"op","bundle"}}
    if type(op) is not str or op not in allowed or set(data)!=allowed[op]:
        raise ValueError("invalid operation or extra fields")
    if op in ("start","branch","import") and sum(1 for x in root.iterdir() if RUN.fullmatch(x.name))>=RUN_CAP:
        raise ValueError("local run limit reached")
    if op in ("start","import"):
        if op=="start":
            scene=validate({**load(scene_path),"seed":data["seed"],"size":data["size"]})
            ticks=0
        else:
            bundle=data["bundle"]
            if type(bundle) is not dict or set(bundle)!={"body","sha256"} or digest(bundle["body"])!=bundle["sha256"]:
                raise ValueError("bundle integrity check failed")
            payload=bundle["body"]
            if type(payload) is not dict or set(payload)!={"schema","authority","scenario","tick","state_sha256"} or (payload["schema"],payload["authority"])!=("phipopulation.studio.export.v1","none"):
                raise ValueError("unsupported bundle")
            scene=validate(payload["scenario"])
            if not 3<=scene["size"]<=369:
                raise ValueError("import population outside Studio limits")
            ticks=payload["tick"]
            if type(ticks) is not int or not 0<=ticks<=journal.MAX_BURST:
                raise ValueError("invalid replay cursor")
            preview=journal.World(scene)
            for _ in range(ticks):
                preview.apply(preview.plan(96))
            if preview.summary()["state_sha256"] != payload["state_sha256"]:
                raise ValueError("import replay differs")
        if not 3<=scene["size"]<=369:
            raise ValueError("Studio size must be 3–369; use bounded CLI for larger runs")
        key=uuid4().hex
        folder=root/key
        folder.mkdir(mode=0o700)
        path=folder/"world.sqlite"
        journal.create(path,scene)
        if ticks:
            journal.mode(path,"running")
            journal.step(path,0,ticks)
            journal.mode(path,"paused")
    else:
        key=data["run"]
        if type(key) is not str or not RUN.fullmatch(key):
            raise ValueError("bad run identifier")
        folder=root/key
        path=folder/"world.sqlite"
        if not path.is_file():
            raise ValueError("unknown run")
        scene,_,summary,_=project(path,compact=True)
        if op=="step" and summary["tick"]>=journal.MAX_BURST:
            raise ValueError("Studio tick cap")
        if op=="step":
            if journal.inspect(path)["mode"]!="paused":
                raise ValueError("pause before a manual step")
            journal.step(path,data["tick"])
        if op=="resume":
            expected=data["tick"]
            if type(expected) is not int or expected!=summary["tick"]:
                raise ValueError("stale cursor")
            if expected>=journal.MAX_BURST:
                raise ValueError("Studio tick cap")
            journal.mode(path,"running")
            try:
                journal.step(path,expected,min(5,journal.MAX_BURST-expected))
            finally:
                journal.mode(path,"paused")
        if op=="pause":
            journal.mode(path,"paused")
        if op=="branch":
            key=uuid4().hex
            folder=root/key
            folder.mkdir(mode=0o700)
            target=folder/"world.sqlite"
            journal.branch(path,target)
            path=target
        if op=="export":
            export={"schema":"phipopulation.studio.export.v1","authority":"none","scenario":scene,
                    "tick":summary["tick"],"state_sha256":summary["state_sha256"]}
            return canonical({"body":export,"sha256":digest(export)})+b"\n"
    scene,people,summary,events=project(path)
    return {"run":key,"summary":summary,"scenario":scene,"entities":people,"timeline":events,**demo(scene,folder)}

def project(path,compact=False):
    with journal.connect(path) as db:
        db.execute("BEGIN")
        header,w,chain=journal._replay(db)
        mode,=db.execute("SELECT mode FROM control WHERE id=1").fetchone()
        summary={**w.summary(),"chain_sha256":chain,"mode":mode,"parent":header["parent"]}
        if compact:
            return header["scenario"],[],summary,[]
        entities=[{**e,"location":w.facts[i][0],"participating":w.facts[i][1]} for i,e in enumerate(w.genesis["entities"])]
        trail=[]
        for seq,raw,pin in db.execute("SELECT seq,doc,sha FROM events ORDER BY seq DESC LIMIT 12"):
            e=json.loads(raw)
            trail.append({"sequence":seq,"admissions":len(e["actions"]),"pin":pin})
        return header["scenario"],entities,summary,list(reversed(trail))

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--port",type=int,default=8769)
    cli.add_argument("--dist",type=Path,default=Path("studio/dist"))
    cli.add_argument("--work",type=Path,default=Path("work"))
    args=cli.parse_args()
    if not 1024<=args.port<=65535 or not (args.dist/"index.html").is_file():
        cli.error("use a nonprivileged port and build the Studio first")
    args.work.mkdir(mode=0o700,parents=True,exist_ok=True)
    with closing(HTTPServer(("127.0.0.1",args.port),make_handler(args.dist,args.work,args.port))) as server:
        print(f"Local Observatory http://127.0.0.1:{args.port}",flush=True)
        server.serve_forever()

if __name__=="__main__":
    main()
