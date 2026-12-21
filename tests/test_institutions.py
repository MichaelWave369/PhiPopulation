from pathlib import Path
import unittest

from phipopulation.institutions import Lab
from phipopulation.scenario import load

class Institutions(unittest.TestCase):
    def test_rejected_amendment_branch(self):
        lab=Lab(load(Path("examples/commons.json")))
        a,b,c=list(lab.base.members)[:3]
        original=lab.submit(a,"project-pool",contribution=2)
        lab.vote(original,a,"join")
        lab.vote(original,b,"dissent")
        with self.assertRaises(ValueError):
            lab.fork(original,369)
        k=lab.submit(a,"project-pool",prior=original,contribution=1)
        with self.assertRaises(ValueError):
            lab.vote(original,c,"join")
        lab.vote(k,a,"join")
        lab.vote(k,b,"join")
        lab.vote(k,c,"dissent")
        result=lab.fork(k,369)
        self.assertEqual(result,lab.fork(k,369))
        self.assertEqual((result["revision"],result["dissent"]),(2,[c]))
        self.assertTrue(result["nonparticipant_stipends_unchanged"])
        self.assertEqual(lab.base.events,[])

    def test_paired_adverse_negative_retained(self):
        lab=Lab(load(Path("examples/commons.json")))
        keys=list(lab.base.members)
        result={}
        for policy in ("no-anc","gifting","bilateral","project-pool","adverse-overhead"):
            k=lab.submit(keys[0],policy,contribution=2 if policy in ("project-pool","adverse-overhead") else 0)
            for who in keys[:8]:
                lab.vote(k,who,"join")
            result[policy]=lab.fork(k,369)
        self.assertEqual(len({r["parent_snapshot_sha256"] for r in result.values()}),1)
        self.assertEqual(result["adverse-overhead"]["overhead_units"],16)
        self.assertEqual(result["no-anc"]["overhead_units"],0)
        self.assertTrue(all(r["nonparticipant_stipends_unchanged"] for r in result.values()))
        self.assertEqual(len({r["unmet_simulated_resource_units"] for r in result.values()}),1)
        with self.assertRaises(ValueError):
            lab.submit(keys[0],"activate-real-ledger")
