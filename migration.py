import csv,io,json,hashlib,sqlite3
from contextlib import contextmanager
class Migration:
    def __init__(self,path):
        self.path=path
        with self.db() as c:
            c.executescript("""CREATE TABLE IF NOT EXISTS batches(id INTEGER PRIMARY KEY,digest TEXT,source_count INTEGER,accepted INTEGER,rejected INTEGER,status TEXT);
CREATE TABLE IF NOT EXISTS products(id TEXT PRIMARY KEY,name TEXT,batch INTEGER);
CREATE TABLE IF NOT EXISTS quarantine(id INTEGER PRIMARY KEY,batch INTEGER,raw TEXT,reason TEXT);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,batch INTEGER,action TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);""")
    @contextmanager
    def db(self):
        c=sqlite3.connect(self.path)
        c.row_factory=sqlite3.Row
        try:
            with c: yield c
        finally: c.close()
    def ingest(self,source,fmt,mapping,expected=None):
        if not isinstance(source,str): raise ValueError("Source must be text")
        digest=hashlib.sha256(source.encode()).hexdigest()
        if expected is not None and expected.lower()!=digest: raise ValueError("SHA-256 mismatch")
        if not isinstance(mapping,dict) or set(mapping)!={"id","name"} or any(not isinstance(v,str) or not v for v in mapping.values()): raise ValueError("Map id and name")
        if fmt=="csv":
            reader=csv.DictReader(io.StringIO(source),strict=True)
            if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames): raise ValueError("Invalid CSV header")
            rows=list(reader)
        elif fmt=="json": rows=json.loads(source)
        else: raise ValueError("Unsupported format")
        if not isinstance(rows,list): raise ValueError("Expected row array")
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            b=c.execute("INSERT INTO batches VALUES(NULL,?,?,0,0,'committed')",(digest,len(rows))).lastrowid
            accepted=rejected=0
            for row in rows:
                reason=None
                if not isinstance(row,dict): reason="Invalid row"
                else:
                    key=row.get(mapping["id"])
                    name=row.get(mapping["name"])
                    if not isinstance(key,(str,int)) or isinstance(key,bool) or not str(key).strip() or not isinstance(name,str) or not name.strip() or None in row: reason="Invalid required fields"
                    elif c.execute("SELECT 1 FROM products WHERE id=?",(str(key).strip(),)).fetchone(): reason="Duplicate ID"
                if reason:
                    c.execute("INSERT INTO quarantine(batch,raw,reason) VALUES(?,?,?)",(b,json.dumps(row),reason));rejected+=1
                else:
                    c.execute("INSERT INTO products VALUES(?,?,?)",(str(key).strip(),name.strip(),b));accepted+=1
            c.execute("UPDATE batches SET accepted=?,rejected=? WHERE id=?",(accepted,rejected,b))
            c.execute("INSERT INTO audit(batch,action) VALUES(?,'ingest')",(b,))
        return self.report(b)
    def report(self,b):
        with self.db() as c:
            row=c.execute("SELECT * FROM batches WHERE id=?",(b,)).fetchone()
            if row is None: raise ValueError("Unknown batch")
            d=dict(row)
            d["active_records"]=c.execute("SELECT count(*) FROM products WHERE batch=?",(b,)).fetchone()[0]
            d["quarantine"]=[dict(x) for x in c.execute("SELECT raw,reason FROM quarantine WHERE batch=?",(b,))]
            d["balanced"]=d["source_count"]==d["accepted"]+len(d["quarantine"]) and d["active_records"]==(d["accepted"] if d["status"]=="committed" else 0)
            return d
    def rollback(self,b):
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            if not c.execute("SELECT 1 FROM batches WHERE id=? AND status='committed'",(b,)).fetchone(): raise ValueError("Batch not active")
            c.execute("DELETE FROM products WHERE batch=?",(b,))
            c.execute("UPDATE batches SET status='rolled_back' WHERE id=?",(b,))
            c.execute("INSERT INTO audit(batch,action) VALUES(?,'rollback')",(b,))
        return self.report(b)
    def batches(self):
        with self.db() as c: return [dict(x) for x in c.execute("SELECT * FROM batches ORDER BY id DESC")]
