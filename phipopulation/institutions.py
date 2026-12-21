"""Bounded decentralized policy experiments over fictional participants."""
from dataclasses import dataclass
from .population import digest, draw
from .social import Social

POLICIES = ("no-anc","gifting","bilateral","project-pool","stewardship","mixed","adverse-overhead")

@dataclass(frozen=True,slots=True)
class Proposal:
    author: str
    policy: str
    revision: int
    parent: str | None
    contribution: int
    withdraw_unspent: bool

    @property
    def pin(self):
        return digest(["institution.v1",self.author,self.policy,self.revision,self.parent,self.contribution,self.withdraw_unspent])

class Lab:
    def __init__(self, scene):
        self.scene = scene
        self.base = Social(scene,initial=4)
        self.proposals = {}
        self.initial_sha256 = digest({"scenario":self.base.scene,"members":self.base.members,"resources":self.base.resources})

    def submit(self,author,policy,*,prior=None,contribution=0,withdraw_unspent=True):
        if author not in self.base.members or policy not in POLICIES or len(self.proposals) >= 64:
            raise ValueError("unknown author/policy or proposal cap")
        if type(contribution) is not int or not 0 <= contribution <= 3 or withdraw_unspent is not True:
            raise ValueError("unbounded contribution or unsupported withdrawal policy")
        if policy not in ("project-pool","mixed","adverse-overhead") and contribution != 0:
            raise ValueError("this policy has no project contribution")
        revision = 1
        if prior is not None:
            old = self.proposals.get(prior)
            if old is None or old["proposal"].author != author or old.get("superseded"):
                raise ValueError("missing, foreign or stale parent proposal")
            old["superseded"] = True
            revision = old["proposal"].revision+1
        proposal = Proposal(author,policy,revision,prior,contribution,withdraw_unspent)
        if proposal.pin in self.proposals:
            raise ValueError("duplicate proposal")
        self.proposals[proposal.pin] = {"proposal":proposal,"ballots":{},"superseded":False}
        return proposal.pin

    def vote(self,key,actor,decision):
        record = self.proposals.get(key)
        if (record is None or record["superseded"] or actor not in self.base.members or
                decision not in ("join","dissent","abstain") or actor in record["ballots"]):
            raise ValueError("invalid, duplicate or stale vote")
        record["ballots"][actor] = decision

    def fork(self,key,seed):
        rec = self.proposals.get(key)
        if rec is None or rec["superseded"]:
            raise ValueError("stale or unknown proposal")
        if type(seed) is not int or not 0 <= seed < 2**64:
            raise ValueError("invalid seed")
        joined = {a for a,d in rec["ballots"].items() if d=="join"}
        dissent = sorted(a for a,d in rec["ballots"].items() if d=="dissent")
        abstentions = sum(d=="abstain" for d in rec["ballots"].values())
        if len(joined) < 2 or len(joined) <= len(dissent):
            raise ValueError("review did not approve activation")
        p = rec["proposal"]
        summary = _run(self.scene,seed,p.policy,joined,p.contribution)
        return {"classification":"RULE_SIMULATION","authority":"none","proposal":key,"revision":p.revision,
                "parent_snapshot_sha256":self.initial_sha256,"policy":p.policy,"seed":seed,
                "affirmative":len(joined),"dissent":dissent,"abstentions":abstentions,
                "no_ballot":len(self.base.members)-len(rec["ballots"]),**summary}

def _run(scene,seed,policy,members,contribution):
    world = Social(scene,initial=4)
    folks = list(world.members)
    keys = {k:i for i,k in enumerate(folks)}
    for k in sorted(members):
        world.event(k,"join")
    # Baseline and alternatives share demand substreams for paired comparison.
    # Only the opt-in participants take part in any intervention.
    stipend = {k:3 for k in folks}
    returned = overhead = helped = gifts = bilateral = intentions = refusals = 0
    base_availability = [4]*world.nodes
    attempts = []
    for k in folks:
        ask = 1+draw(seed,keys[k],"institution-demand",4)
        attempts.append((k,ask))
        world.event(k,"request",amount=ask)
    shortfall = {e["actor"]:e["amount"] for e in world.events if e["status"]=="scarce"}
    reserve = {k:contribution for k in members}
    if policy in ("project-pool","adverse-overhead","mixed"):
        pool = sum(reserve.values())
        for key in reserve:
            stipend[key] -= reserve[key]
        overhead = pool if policy=="adverse-overhead" else 0
        pool -= overhead
        assigned = 0
        for key in sorted(members & shortfall.keys()):
            grant = min(pool,shortfall[key])
            stipend[key] += grant
            helped += grant
            assigned += grant
            pool -= grant
        # In this discrete fixture, withdrawals return one unspent contribution unit at a time.
        while pool:
            for key in sorted(reserve):
                if pool and reserve[key]>0:
                    stipend[key]+=1
                    reserve[key]-=1
                    pool-=1
                    returned+=1
        assert sum(stipend.values())+overhead == 3*len(folks)
    if policy in ("gifting","bilateral","mixed","stewardship"):
        donors = [k for k in sorted(members) if k not in shortfall]
        seekers = [k for k in sorted(members) if k in shortfall]
        for a,b in zip(donors,seekers):
            intentions += 1
            # Independently keyed preferences are modeled decisions, not actual consent.
            yes_a = draw(seed,keys[a],f"out:{b}",100) < 70
            yes_b = draw(seed,keys[b],f"in:{a}",100) < 70
            if yes_a and yes_b and stipend[a]>0:
                if policy=="stewardship":
                    helped += 1
                else:
                    stipend[a]-=1
                    stipend[b]+=1
                    gifts += policy in ("gifting","mixed")
                    bilateral += policy=="bilateral"
                    helped += 1
            else:
                refusals += 1
    return {"helpers_units_proxy":helped,"overhead_units":overhead,"withdrawn_unused_units":returned,
            "initial_physical_resource_units":sum(base_availability),"unmet_simulated_resource_units":world.unmet,
            "gifts_proxy":gifts,"reciprocal_proxy":bilateral,"agreement_attempts":intentions,
            "refusals":refusals,"nonparticipant_stipends_unchanged":all(stipend[k]==3 for k in set(folks)-members),
            "events":len(world.events),"end_sha256":digest([world.events,stipend,overhead])}
