"""Integer ANC ledger, scoped exclusively to synthetic worlds."""
from dataclasses import dataclass
import json
from pathlib import Path
import re

from .journal import connect, transaction
from .population import canonical, digest

CAP = 2**53-1
MAX_CONTRACTS = 128
MAX_RECEIPTS = 2048
TERMINAL = frozenset(("settled","refused","cancelled","expired","disputed"))
IDENT = re.compile(r"[A-Za-z0-9_-]{1,96}\Z")

def _id(value):
    if type(value) is not str or not IDENT.fullmatch(value):
        raise ValueError("invalid identifier")
    return value

def _units(n, minimum=0):
    if type(n) is not int or not minimum <= n <= CAP:
        raise ValueError("invalid integer units")
    return n

def _conserve(s):
    wallet_total = sum(_units(x) for x in s["balances"].values())
    escrow_total = sum(_units(c["reserved"]) for c in s["contracts"].values())
    if wallet_total+escrow_total != s["genesis"]:
        raise RuntimeError("ledger conservation failed")

@dataclass(frozen=True,slots=True)
class Witness:
    participant: str
    scope: object

class Ledger:
    """Trusted local harness only. Witnesses are simulator capabilities, not human signatures."""
    def __init__(self,path, namespace):
        self.path = Path(path)
        self.namespace = _id(namespace)
        self._scopes = {}
        with connect(self.path) as db:
            raw, pin = db.execute("SELECT doc,sha FROM ledger WHERE id=1").fetchone()
            self._read(raw,pin)

    @classmethod
    def create(cls,path,namespace,balances):
        _id(namespace)
        if type(balances) is not dict or not 2 <= len(balances) <= 10000:
            raise ValueError("invalid genesis balances")
        amounts = {_id(p):_units(n) for p,n in balances.items()}
        s = {"schema":"phipopulation.anc.v1","namespace":namespace,"balances":amounts,
             "contracts":{},"genesis":_units(sum(amounts.values())),"sequence":0,
             "tick":0,"tail":None,"authority":"none","classification":"RULE_SIMULATION"}
        path = Path(path)
        with path.open("xb"):
            pass
        with connect(path) as db:
            db.execute("PRAGMA journal_mode=WAL")
            with transaction(db):
                db.execute("CREATE TABLE ledger(id INTEGER PRIMARY KEY CHECK(id=1),doc BLOB NOT NULL,sha TEXT NOT NULL)")
                db.execute("CREATE TABLE receipts(sequence INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,doc BLOB NOT NULL)")
                db.execute("INSERT INTO ledger VALUES (1,?,?)",(canonical(s),digest(s)))
        return cls(path,namespace)

    def _read(self,raw,pin):
        s = json.loads(raw)
        if (s.get("schema"),s.get("namespace"),s.get("authority")) != ("phipopulation.anc.v1",self.namespace,"none") or canonical(s)!=raw or digest(s)!=pin:
            raise ValueError("ledger integrity or scope mismatch")
        _conserve(s)
        return s

    def inspect(self):
        with connect(self.path) as db:
            return self._read(*db.execute("SELECT doc,sha FROM ledger WHERE id=1").fetchone())

    def witness(self,participant):
        # Only the trusted experiment harness calls this. Untrusted models cannot access this object.
        if participant not in self.inspect()["balances"]:
            raise ValueError("unknown simulated participant")
        if participant not in self._scopes:
            self._scopes[participant] = object()
        return Witness(participant,self._scopes[participant])

    def _receipt(self, db, s, actor, command, nonce, request_pin, value):
        s["sequence"] += 1
        if s["sequence"] > MAX_RECEIPTS:
            raise ValueError("ledger receipt cap")
        previous = s["tail"]
        _conserve(s)
        receipt = {"schema":"phipopulation.anc.receipt.v1","namespace":self.namespace,"authority":"none",
                   "classification":"RULE_SIMULATION","sequence":s["sequence"],"previous":previous,
                   "command":command,"actor":actor,"request_sha256":request_pin,"tick":s["tick"],
                   "value":value}
        receipt["sha256"] = digest(receipt)
        s["tail"] = receipt["sha256"]
        db.execute("INSERT INTO receipts VALUES (?,?,?)",(s["sequence"],nonce,canonical(receipt)))
        db.execute("UPDATE ledger SET doc=?,sha=? WHERE id=1",(canonical(s),digest(s)))
        return receipt

    def receipts(self):
        with connect(self.path) as db:
            db.execute("BEGIN")
            state = self._read(*db.execute("SELECT doc,sha FROM ledger WHERE id=1").fetchone())
            results = []
            tail = None
            for seq,raw in db.execute("SELECT sequence,doc FROM receipts ORDER BY sequence LIMIT ?",(MAX_RECEIPTS+1,)):
                row = json.loads(raw)
                pin = row.pop("sha256")
                if seq != len(results)+1 or seq != row["sequence"] or row["previous"] != tail or digest(row)!=pin:
                    raise ValueError("receipt chain damaged")
                tail = pin
                results.append({**row,"sha256":pin})
            if tail != state["tail"] or len(results) != state["sequence"]:
                raise ValueError("receipt chain incomplete")
            return results

    def transition(self, auth, command, nonce, *, terms=None, contract=None, terms_sha=None, tick=None, fault=None):
        _id(nonce)
        if command == "advance":
            if auth is not None or terms is not None or contract is not None or terms_sha is not None:
                raise ValueError("invalid local clock operation")
            actor = None
        else:
            if type(auth) is not Witness or type(auth.participant) is not str or auth.participant not in self._scopes or self._scopes[auth.participant] is not auth.scope:
                raise ValueError("untrusted simulated principal")
            if tick is not None:
                raise ValueError("participant cannot advance clock")
            actor = auth.participant
            if command in ("offer","counter"):
                if type(terms) is not dict or terms_sha is not None or ((contract is None) != (command=="offer")):
                    raise ValueError("wrong offer parameters")
            elif command not in ("accept","refuse","cancel","reserve","mark-delivered","settle","dispute") or terms is not None or type(terms_sha) is not str:
                raise ValueError("unknown or incomplete operation")
            if contract is not None:
                _id(contract)
        request_pin = digest([actor,command,nonce,terms,contract,terms_sha,tick])
        with connect(self.path) as db, transaction(db):
            s = self._read(*db.execute("SELECT doc,sha FROM ledger WHERE id=1").fetchone())
            old = db.execute("SELECT doc FROM receipts WHERE nonce=?",(nonce,)).fetchone()
            if old:
                old = json.loads(old[0])
                if old["request_sha256"] != request_pin or digest({k:v for k,v in old.items() if k!="sha256"}) != old.get("sha256"):
                    raise ValueError("conflicting nonce replay")
                return old
            if command == "advance":
                if type(tick) is not int or not s["tick"] < tick <= 1000000:
                    raise ValueError("stale or invalid ledger clock")
                s["tick"] = tick
                expired = []
                for key,c in s["contracts"].items():
                    if c["status"] not in TERMINAL and c["terms"]["expiry"] <= tick:
                        self._release(s,c,"expired")
                        expired.append(key)
                value = {"expired":expired}
            elif command == "offer":
                if len(s["contracts"]) >= MAX_CONTRACTS:
                    raise ValueError("contract cap")
                key = f"a-{s['sequence']+1}"
                checked = self._terms(s,terms)
                if actor not in (checked["payer"],checked["recipient"]):
                    raise ValueError("offer principal not a party")
                c = self._contract(checked,1,key)
                s["contracts"][key] = c
                value = {"contract":key,**c}
            else:
                c = s["contracts"].get(contract)
                if c is None or actor not in (c["terms"]["payer"],c["terms"]["recipient"]) or c["status"] in TERMINAL:
                    raise ValueError("missing, foreign or terminal agreement")
                t = c["terms"]
                if command == "counter":
                    next_terms = self._terms(s,terms)
                    if any(next_terms[k]!=t[k] for k in ("payer","recipient")) or c["reserved"]:
                        raise ValueError("counteroffer changes parties or reserved agreement")
                    c = self._contract(next_terms,c["revision"]+1,contract)
                    s["contracts"][contract] = c
                else:
                    if c["terms_sha256"] != terms_sha:
                        raise ValueError("wrong terms or revision")
                    self._apply(s,c,actor,command,fault)
                value = {"contract":contract,**c}
            receipt = self._receipt(db,s,actor,command,nonce,request_pin,value)
        return receipt

    def _terms(self,s,t):
        if set(t) != {"payer","recipient","amount","gift","condition","expiry"}:
            raise ValueError("invalid terms")
        a,b = _id(t["payer"]),_id(t["recipient"])
        if a == b or a not in s["balances"] or b not in s["balances"]:
            raise ValueError("distinct funded or unfunded parties required")
        _units(t["amount"],1)
        if type(t["gift"]) is not bool or t["condition"] not in ("none","receipt") or (t["gift"] and t["condition"]!="none") or (not t["gift"] and t["condition"]!="receipt"):
            raise ValueError("gift or reciprocal conditions invalid")
        if type(t["expiry"]) is not int or not s["tick"] < t["expiry"] <= 1000000:
            raise ValueError("invalid expiry")
        return dict(t)

    def _contract(self,t,rev,key):
        return {"terms":t,"revision":rev,"terms_sha256":digest([self.namespace,key,rev,t]),"acceptances":[],
                "reserved":0,"delivery_witness":None,"status":"proposed"}

    @staticmethod
    def _release(s,c,status):
        s["balances"][c["terms"]["payer"]] += c["reserved"]
        c["reserved"] = 0
        c["status"] = status

    def _apply(self,s,c,actor,kind,fault):
        t = c["terms"]
        payer,receiver,amount = t["payer"],t["recipient"],t["amount"]
        agreed = len(c["acceptances"]) == 2
        if kind == "accept":
            if actor in c["acceptances"]:
                raise ValueError("already accepted")
            c["acceptances"].append(actor)
            c["status"] = "agreed" if len(c["acceptances"])==2 else "accepted_by_one"
        elif kind in ("refuse","cancel","dispute"):
            self._release(s,c,{"refuse":"refused","cancel":"cancelled","dispute":"disputed"}[kind])
        elif kind in ("reserve","settle"):
            if not agreed or actor != payer:
                raise ValueError("requires payer and two acceptances")
            if kind=="settle" and t["condition"]=="receipt" and c["delivery_witness"]!=payer:
                raise ValueError("independent modeled delivery confirmation required")
            if not c["reserved"]:
                if s["balances"][payer] < amount:
                    raise ValueError("insufficient balance")
                s["balances"][payer] -= amount
                c["reserved"] = amount
                if fault is not None:
                    fault()
            if kind=="settle":
                s["balances"][receiver] = _units(s["balances"][receiver]+amount)
                c["reserved"] = 0
                c["status"] = "settled"
            else:
                c["status"] = "reserved"
        elif kind == "mark-delivered":
            if not agreed or actor != payer or t["condition"]!="receipt" or c["delivery_witness"] is not None:
                raise ValueError("wrong delivery witness")
            c["delivery_witness"] = actor
