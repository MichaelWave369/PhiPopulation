"""Rule-only world transition. No worker owns canonical state."""
from dataclasses import dataclass
from .population import digest, draw, generate

MAX_TICKS = 1000
MAX_ADMISSIONS = 512
KINDS = ("abstain", "observe", "explore", "join", "leave")

@dataclass(frozen=True, slots=True)
class Observation:
    tick: int
    index: int
    entity: str
    policy: str
    home: int
    participating: bool
    graph_size: int

    def pin(self):
        return digest([self.tick,self.index,self.entity,self.policy,self.home,self.participating,self.graph_size])

class World:
    def __init__(self, scenario):
        self.genesis = generate(scenario)
        self.seed = self.genesis["scenario"]["seed"]
        self.tick = 0
        self.facts = [[e["home"],False] for e in self.genesis["entities"]]
        self.size = len(self.facts)
        self.graph_size = self.genesis["topology"]["nodes"]

    def observe(self, i):
        entity = self.genesis["entities"][i]
        return Observation(self.tick,i,entity["id"],entity["policy"],*self.facts[i],self.graph_size)

    def choices(self, cap):
        if type(cap) is not int or not 1 <= cap <= MAX_ADMISSIONS:
            raise ValueError("invalid admission cap")
        width = min(cap,self.size)
        return [(self.tick*width+j)%self.size for j in range(width)]

    def plan(self, cap, proposed=None):
        indexes = self.choices(cap)
        observations = [self.observe(i) for i in indexes]
        if proposed is None:
            proposed = [rule(self.seed,o) for o in observations]
        if type(proposed) is not list or len(proposed) != len(indexes):
            raise ValueError("need one response per admitted observation")
        by_actor = {}
        for item in proposed:
            if type(item) is not dict or set(item) != {"actor","observation","kind"}:
                raise ValueError("unknown action fields")
            actor = item["actor"]
            if type(actor) is not str or actor in by_actor:
                raise ValueError("bad actor or duplicate proposal")
            by_actor[actor] = item
        rows = []
        for obs in observations:
            item = by_actor.get(obs.entity)
            if not item or item["observation"] != obs.pin() or item["kind"] not in KINDS:
                raise ValueError("unauthorized or stale action")
            rows.append([obs.index,item["kind"]])
        return rows

    def apply(self, rows):
        for i, kind in rows:
            if kind == "explore":
                self.facts[i][0] = (self.facts[i][0] + 1) % self.graph_size
            elif kind == "join":
                self.facts[i][1] = True
            elif kind == "leave":
                self.facts[i][1] = False
        self.tick += 1

    def summary(self):
        return {"tick":self.tick,"population":self.size,"participating":sum(x[1] for x in self.facts),
                "state_sha256":digest([self.genesis["scenario"],self.tick,self.facts])}

def rule(seed, obs):
    preference = {"solitude":("abstain","observe","leave"),"explore":("observe","explore","leave"),
                  "commons":("observe","join","explore","leave")}[obs.policy]
    kind = preference[draw(seed,obs.index,f"tick:{obs.tick}",len(preference))]
    return {"actor":obs.entity,"observation":obs.pin(),"kind":kind}
