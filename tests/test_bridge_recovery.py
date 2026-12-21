from pathlib import Path
import tempfile
import unittest

from phipopulation import journal
from phipopulation.bridge import check_fixture,fixture,MAPPINGS
from phipopulation.recovery import copy_verified
from phipopulation.scenario import load

class Handoff(unittest.TestCase):
    def test_bridge_scope_is_fail_closed(self):
        for name in MAPPINGS:
            x=fixture(name)
            self.assertEqual(check_fixture(x)["live_status"],"UNAVAILABLE")
            for patch in ({"revision":True},{"revision":2},{"authority":"dispatch"},
                          {"classification":"LIVE"},{"payload":{"credentials":"disallowed"}},{"kind":"wrong"}):
                with self.subTest(name=name,patch=patch),self.assertRaises(ValueError):
                    check_fixture({**x,**patch})

    def test_backup_corruption_and_clone(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b,c = [Path(tmp,filename) for filename in ("a.sqlite","b.sqlite","c.sqlite")]
            journal.create(a,load(Path("examples/commons.json")))
            journal.step(a,0)
            digest=journal.inspect(a)["state_sha256"]
            self.assertEqual(copy_verified(a,b)["state_sha256"],digest)
            with self.assertRaises(ValueError):
                copy_verified(a,b)
            self.assertEqual(copy_verified(b,c)["state_sha256"],digest)
            journal.step(c,1)
            self.assertEqual(journal.inspect(a)["tick"],1)
            with journal.connect(a) as db:
                db.execute("UPDATE events SET sha='broken'")
            d=Path(tmp,"refused.sqlite")
            with self.assertRaises(ValueError):
                copy_verified(a,d)
            self.assertFalse(d.exists())
