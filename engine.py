def reconcile(rows):
    accepted, rejected, seen = [], [], set()
    for row in rows:
        key=str(row.get("id","")).strip()
        name=str(row.get("name","")).strip()
        if not key or not name or key in seen:
            rejected.append(row)
        else:
            seen.add(key)
            accepted.append({"id":key,"name":name})
    return {"accepted":accepted,"rejected":rejected,"balanced":len(rows)==len(accepted)+len(rejected)}

import unittest

class EngineTests(unittest.TestCase):
  def test_core(self):
    r=reconcile([{"id":"1","name":"Drug A"},{"id":"1","name":"Duplicate"},{"id":"2"}])
    self.assertEqual(len(r["accepted"]),1)
    self.assertEqual(len(r["rejected"]),2)
    self.assertTrue(r["balanced"])

if __name__ == '__main__':
    unittest.main()
