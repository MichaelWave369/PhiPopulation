"""Deterministic social environment; no jobs, money, or privileges."""
from .population import digest, generate
from .scenario import validate

MAX_EVENTS = 4096
ACTIONS = ("observe","migrate","message","share","join","leave","collaborate","solitude",
           "specialize","decline","request","evaluate","propose")
STIMULI = ("interface","product-concept","abstract-network")

class Social:
    def __init__(self, scene, *, initial=None):
        self.scene = validate(scene)
        source = generate(self.scene)
        self.nodes = source["topology"]["nodes"]
        self.roster = {e["id"]:e for e in source["entities"]}
        self.members = {key:{"location":e["home"],"active":False,"specialty":None,"memory":[],
                             "refuses_exchanges":False} for key,e in self.roster.items()}
        maximum = 8 if initial is None else initial
        if type(maximum) is not int or not 0 <= maximum <= 100:
            raise ValueError("invalid resource allotment")
        self.resources = [maximum]*self.nodes
        self.events = []
        self.unmet = 0
        self._tail = digest([self.scene,maximum,"social.v1"])

    def adjacent(self,a,b):
        return a == b or (a-b)%self.nodes in (1,self.nodes-1)

    def event(self, actor, kind, *, target=None, text=None, amount=None):
        if type(actor) is not str or actor not in self.members or kind not in ACTIONS or len(self.events) >= MAX_EVENTS:
            raise ValueError("invalid actor, action or event cap")
        if text is not None and (type(text) is not str or not 1 <= len(text) <= 240 or not text.isprintable()):
            raise ValueError("text exceeds bounds or contains controls")
        m = self.members[actor]
        target_kind = kind in ("message","share","collaborate")
        text_kind = kind in ("message","share","collaborate","specialize","evaluate","propose")
        if (target is not None) != target_kind or (text is not None) != text_kind or (amount is not None) != (kind in ("migrate","request")):
            raise ValueError("unexpected or missing action fields")
        other = None
        status = "recorded"
        if target_kind:
            if type(target) is not str or target not in self.members or target == actor:
                raise ValueError("invalid social target")
            other = self.members[target]
            if not self.adjacent(m["location"],other["location"]):
                status = "out_of_neighborhood"
            elif not m["active"] or not other["active"]:
                status = "not_opted_in"
            elif kind == "collaborate" and (m["refuses_exchanges"] or other["refuses_exchanges"]):
                status = "declined"
        if kind == "evaluate" and text not in STIMULI:
            raise ValueError("unknown stimulus")
        if kind == "specialize" and text not in ("craft","study","care","observe","none"):
            raise ValueError("unknown specialty")
        if kind == "migrate":
            if type(amount) is not int or not 0 <= amount < self.nodes or not self.adjacent(m["location"],amount):
                raise ValueError("invalid migration")
            m["location"] = amount
        elif kind == "request":
            if type(amount) is not int or not 1 <= amount <= 8:
                raise ValueError("invalid resource request")
            node = m["location"]
            if amount <= self.resources[node]:
                self.resources[node] -= amount
                status = "fulfilled"
            else:
                status = "scarce"
                self.unmet += amount
        elif kind == "join":
            m["active"] = True
        elif kind in ("leave","solitude"):
            m["active"] = False
        elif kind == "specialize":
            m["specialty"] = None if text == "none" else text
        elif kind == "decline":
            m["refuses_exchanges"] = True

        # Plain data only. Text, including instruction-shaped text, has no executable interpretation.
        result = {"sequence":len(self.events)+1,"actor":actor,"kind":kind,"target":target,"amount":amount,
                  "text":text,"status":status,"previous":self._tail,"authority":"none"}
        if kind == "evaluate":
            result["modeled_preference"] = self.roster[actor]["preferences"]["exploration"] if text == "interface" else self.roster[actor]["preferences"]["cooperation"]
        self._tail = digest(result)
        result["sha256"] = self._tail
        self.events.append(dict(result))
        if status in ("recorded","fulfilled"):
            for participant in ([m,other] if other is not None else [m]):
                participant["memory"] = [*participant["memory"][-7:],result["sequence"]]
        return result
