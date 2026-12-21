import http.client
from http.server import HTTPServer
import json
from pathlib import Path
import tempfile
from threading import Thread
import unittest

from phipopulation.observatory import make_handler,operate

class Studio(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.scene=Path("examples/commons.json")

    def call(self,op,**kwargs):
        return operate({"op":op,**kwargs},self.root,self.scene)

    def test_actual_projection_and_replay(self):
        run=self.call("start",seed=369,size=27)
        self.assertEqual(run["summary"]["tick"],0)
        self.assertEqual(len(run["entities"]),27)
        self.assertEqual(run["ledger"]["genesis"],150)
        self.assertEqual(run["ledger"]["balances"],{"A":60,"B":90,"C":0})
        statuses={r["value"].get("status") for r in run["receipts"]}
        self.assertTrue({"refused","settled"}<=statuses)
        key=run["run"]
        stepped=self.call("step",run=key,tick=0)
        self.assertEqual(stepped["summary"]["tick"],1)
        with self.assertRaises(ValueError):
            self.call("step",run=key,tick=0)
        later=self.call("resume",run=key,tick=1)
        self.assertEqual(later["summary"]["tick"],6)
        fork=self.call("branch",run=key)
        self.assertNotEqual(fork["run"],key)
        self.assertEqual(fork["summary"]["state_sha256"],later["summary"]["state_sha256"])
        payload=json.loads(self.call("export",run=key))
        imported=self.call("import",bundle=payload)
        self.assertEqual(imported["summary"]["state_sha256"],later["summary"]["state_sha256"])
        payload["body"]["tick"]+=1
        with self.assertRaises(ValueError):
            self.call("import",bundle=payload)
        with self.assertRaises(ValueError):
            self.call("view",run="../../")

    def test_network_isolation_and_csp(self):
        server=HTTPServer(("127.0.0.1",0),make_handler(self.root,self.root,0))
        port=server.server_port
        server.RequestHandlerClass=make_handler(self.root,self.root,port)
        worker=Thread(target=server.serve_forever,daemon=True)
        worker.start()
        try:
            conn=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
            conn.request("GET","/api/startup")
            r=conn.getresponse()
            self.assertEqual(r.status,200)
            self.assertIn("frame-ancestors 'none'",r.headers["Content-Security-Policy"])
            token=json.load(r)["token"]
            tests=[("https://invalid.example",token,403),(f"http://127.0.0.1:{port}","bad",403),(f"http://127.0.0.1:{port}",token,200)]
            for origin,pin,expected in tests:
                conn.request("POST","/api/operate",json.dumps({"op":"start","seed":9,"size":9}),
                        {"Origin":origin,"X-Phi-Local":pin,"Content-Type":"application/json"})
                r=conn.getresponse()
                self.assertEqual(r.status,expected)
                r.read()
            self.assertEqual(len(list(self.root.iterdir())),1)
            conn.close()
        finally:
            server.shutdown()
            server.server_close()
            worker.join(2)
