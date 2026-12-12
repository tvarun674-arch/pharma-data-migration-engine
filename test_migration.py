import unittest,tempfile,os,hashlib,json,threading,urllib.request,urllib.error
from http.server import ThreadingHTTPServer
from migration import Migration
from app import handler
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.m=Migration(os.path.join(self.tmp.name,"db"))
        self.mapping={"id":"code","name":"label"}
    def tearDown(self): self.tmp.cleanup()
    def test_csv(self):
        s="code,label\nA,Drug\nA,Duplicate\nB,\n"
        r=self.m.ingest(s,"csv",self.mapping,hashlib.sha256(s.encode()).hexdigest())
        self.assertEqual((r["accepted"],r["rejected"]),(1,2))
        self.assertTrue(r["balanced"])
        self.assertEqual(len(r["quarantine"]),2)
        self.assertEqual(Migration(self.m.path).report(r["id"])["active_records"],1)
    def test_json_duplicates_rollback(self):
        s='[{"code":"A","label":"Drug"}]'
        a=self.m.ingest(s,"json",self.mapping)
        b=self.m.ingest(s,"json",self.mapping)
        self.assertEqual(b["rejected"],1)
        self.assertTrue(self.m.rollback(a["id"])["balanced"])
        self.assertEqual(self.m.report(a["id"])["active_records"],0)
        with self.assertRaises(ValueError): self.m.rollback(a["id"])
        self.assertEqual(self.m.ingest(s,"json",self.mapping)["accepted"],1)
    def test_integrity(self):
        with self.assertRaises(ValueError): self.m.ingest("[]","json",self.mapping,"bad")
        with self.assertRaises(ValueError): self.m.ingest("{}","json",self.mapping)
        with self.assertRaises(ValueError): self.m.ingest("[]","json",{})
        self.assertEqual(self.m.batches(),[])
    def test_invalid_rows(self):
        r=self.m.ingest('[null,{"code":null,"label":"X"},{"code":1,"label":"X"}]',"json",self.mapping)
        self.assertEqual((r["accepted"],r["rejected"]),(1,2))
    def test_http(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),handler(self.m))
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        base="http://127.0.0.1:"+str(server.server_port)
        def call(path,data=None):
            req=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=3) as r: return r.status,r.read()
        try:
            self.assertEqual(call("/")[0],200)
            status,raw=call("/ingest",{"source":"code,label\nA,Drug","fmt":"csv","mapping":self.mapping})
            self.assertEqual(status,201)
            b=json.loads(raw)["id"]
            self.assertTrue(json.loads(call("/batches/"+str(b))[1])["balanced"])
            self.assertEqual(json.loads(call("/rollback",{"batch":b})[1])["status"],"rolled_back")
        finally: server.shutdown();server.server_close();t.join()
