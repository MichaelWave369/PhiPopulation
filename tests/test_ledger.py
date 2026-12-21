from concurrent.futures import ThreadPoolExecutor
import random
import tempfile
import unittest
from pathlib import Path

from phipopulation.ledger import CAP, Ledger, Witness

class Accounting(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = Path(self.dir.name,"ledger.sqlite")
        self.l = Ledger.create(self.path,"world",{"A":100,"B":50,"Z":0})
        self.a,self.b,self.z = (self.l.witness(k) for k in ("A","B","Z"))

    def offer(self, nonce="offer",**changes):
        terms = {"payer":"A","recipient":"B","amount":20,"gift":True,"condition":"none","expiry":3,**changes}
        o = self.l.transition(self.a,"offer",nonce,terms=terms)["value"]
        return {"contract":o["contract"],"terms_sha":o["terms_sha256"]}

    def agree(self,k, prefix=""):
        for who,n in ((self.a,"A"),(self.b,"B")):
            self.l.transition(who,"accept",prefix+n,**k)

    def test_gift_duplicate_and_concurrent(self):
        k = self.offer()
        self.agree(k)
        def pay():
            return self.l.transition(self.a,"settle","gift",**k)
        with ThreadPoolExecutor(2) as pool:
            x,y = list(pool.map(lambda _:pay(),range(2)))
        self.assertEqual(x,y)
        self.assertEqual(self.l.inspect()["balances"],{"A":80,"B":70,"Z":0})
        self.assertEqual(len(self.l.receipts()),4)
        with self.assertRaises(ValueError):
            self.l.transition(self.a,"settle","gift2",**k)

    def test_refusal_spoof_counter_and_exact_terms(self):
        k = self.offer()
        duplicate_terms = self.offer("also-offer")
        self.assertNotEqual(k["terms_sha"],duplicate_terms["terms_sha"])
        for fake in (self.z,Witness("B",self.a.scope),Witness("B",object())):
            with self.assertRaises(ValueError):
                self.l.transition(fake,"accept","bad",**k)
        self.l.transition(self.a,"accept","A",**k)
        counter = self.l.transition(self.b,"counter","change",contract=k["contract"],
                    terms={"payer":"A","recipient":"B","amount":19,"gift":True,"condition":"none","expiry":3})["value"]
        self.assertEqual(counter["acceptances"],[])
        with self.assertRaises(ValueError):
            self.l.transition(self.b,"accept","old",**k)
        self.l.transition(self.b,"refuse","no",contract=k["contract"],terms_sha=counter["terms_sha256"])
        self.assertEqual(self.l.inspect()["balances"],{"A":100,"B":50,"Z":0})

    def test_conditional_fault_and_expiry(self):
        k = self.offer(gift=False,condition="receipt")
        self.agree(k)
        with self.assertRaises(ValueError):
            self.l.transition(self.a,"settle","before-delivery",**k)
        self.l.transition(self.a,"mark-delivered","confirmed",**k)
        def fault():
            raise RuntimeError("between debit and credit")
        with self.assertRaises(RuntimeError):
            self.l.transition(self.a,"settle","transaction-test",fault=fault,**k)
        self.assertEqual(self.l.inspect()["balances"]["A"],100)
        self.l.transition(self.a,"reserve","reserve",**k)
        self.assertEqual(self.l.inspect()["balances"]["A"],80)
        self.assertEqual(self.l.transition(None,"advance","expiry",tick=3)["value"]["expired"],[k["contract"]])
        self.assertEqual(self.l.inspect()["balances"],{"A":100,"B":50,"Z":0})

    def test_bounded_random_ledger_conservation(self):
        rng = random.Random(369)
        for i in range(24):
            n=rng.choice([1,5,20,80,101])
            k=self.offer(f"offer{i}",amount=n,expiry=25+i)
            self.agree(k,prefix=f"{i}-")
            if rng.randrange(2):
                try:
                    self.l.transition(self.a,"settle",f"pay{i}",**k)
                except ValueError:
                    self.assertLess(self.l.inspect()["balances"]["A"],n)
            else:
                self.l.transition(self.b,"dispute",f"dispute{i}",**k)
            state = self.l.inspect()
            self.assertEqual(sum(state["balances"].values())+sum(c["reserved"] for c in state["contracts"].values()),150)
        with self.assertRaises(ValueError):
            self.offer("too-big",amount=CAP+1)
        with self.assertRaises(ValueError):
            self.offer("negative",amount=-1)
        self.assertEqual(len(self.l.receipts()), self.l.inspect()["sequence"])
