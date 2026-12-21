"""Bounded policy proposals. Only the core may commit worlds."""
from dataclasses import dataclass
import http.client
import json
import re
import socket
from threading import Timer
from time import monotonic
from .scenario import unique
from .population import digest
from .world import Observation, rule, KINDS

LIMIT = 64 * 1024
MAX_BATCH = 25
MAX_JOBS = 1000
TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}\Z")
PIN = re.compile(r"(?:sha256:)?[0-9a-f]{64}\Z")

@dataclass(frozen=True,slots=True)
class Budget:
    max_seconds: float = 2
    tokens: int = 48
    context: int = 1024

    def check(self):
        if type(self.max_seconds) not in (int,float) or not .1 <= self.max_seconds <= 15:
            raise ValueError("deadline outside bound")
        if type(self.tokens) is not int or type(self.context) is not int or not 8 <= self.tokens <= 128 or not 512 <= self.context <= 2048:
            raise ValueError("token or context bound")

def _strict(data):
    if len(data) > LIMIT:
        raise ValueError("response size cap")
    return json.loads(data,object_pairs_hook=unique)

def _shape(raw):
    doc = _strict(raw)
    if type(doc) is not dict or set(doc) != {"kind"} or doc["kind"] not in KINDS:
        raise ValueError("unknown action or fields")
    return doc["kind"]

class Ollama:
    """Explicit local opt-in only; never discovered or activated by a world automatically."""
    classification = "MODEL_SIMULATION"
    def __init__(self, model, pin, *, port=11434, approved=False, budget=Budget()):
        if approved is not True:
            raise ValueError("local provider requires explicit approval")
        budget.check()
        if type(port) is not int or not 1024 <= port <= 65535 or type(model) is not str or type(pin) is not str or not TAG.fullmatch(model) or not PIN.fullmatch(pin):
            raise ValueError("invalid loopback configuration or model pin")
        # Approval is only a prerequisite to construction, never authenticates a provider.
        self.port,self.model,self.pin,self.budget = port,model,pin.removeprefix("sha256:"),budget

    def _request(self, path, payload=None, deadline=None):
        if deadline is None:
            deadline = monotonic() + self.budget.max_seconds
        left = deadline-monotonic()
        if left <= 0:
            raise TimeoutError("deadline expired")
        conn = http.client.HTTPConnection("127.0.0.1",self.port,timeout=left)
        conn.connect()
        owned = conn.sock
        def close_owned():
            try:
                owned.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        timer = Timer(max(0,deadline-monotonic()), close_owned)
        timer.daemon = True
        timer.start()
        resp = None
        try:
            conn.request("POST" if payload is not None else "GET",path,None if payload is None else json.dumps(payload),
                         {"Content-Type":"application/json","Connection":"close"})
            resp = conn.getresponse()
            if resp.status != 200:
                raise ValueError("provider refused or redirected")
            if resp.length is not None and resp.length > LIMIT:
                raise ValueError("provider response exceeds cap")
            chunks = bytearray()
            while True:
                left = deadline-monotonic()
                if left <= 0:
                    raise TimeoutError("provider deadline expired")
                # Response may own the socket after Connection: close.
                if conn.sock is not None:
                    conn.sock.settimeout(left)
                part = resp.read1(min(4096,LIMIT+1-len(chunks)))
                if not part:
                    break
                chunks.extend(part)
                if len(chunks) > LIMIT:
                    raise ValueError("provider response exceeds cap")
            if monotonic() > deadline:
                raise TimeoutError("provider deadline expired")
            return _strict(chunks)
        except (OSError,http.client.HTTPException) as exc:
            if monotonic() >= deadline:
                raise TimeoutError("provider deadline expired") from exc
            raise
        finally:
            timer.cancel()
            if resp is not None:
                resp.close()
            conn.close()

    def discover(self, deadline=None):
        doc = self._request("/api/tags",deadline=deadline)
        if type(doc) is not dict or type(doc.get("models")) is not list:
            raise ValueError("invalid catalog")
        result = {}
        for row in doc["models"]:
            if type(row) is not dict:
                raise ValueError("invalid catalog entry")
            tag,pin = row.get("name"),row.get("digest")
            if type(tag) is not str or type(pin) is not str or not TAG.fullmatch(tag) or not PIN.fullmatch(pin) or tag in result:
                raise ValueError("invalid or duplicate model inventory")
            result[tag] = pin.removeprefix("sha256:")
        return result

    def propose(self, obs):
        deadline = monotonic()+self.budget.max_seconds
        if self.discover(deadline).get(self.model) != self.pin:
            raise ValueError("advertised pin mismatch")
        query = {"model":self.model,"stream":False,"format":"json","keep_alive":0,
                 "prompt":json.dumps({"task":"Select one listed action; reply with JSON object having kind only.",
                 "allowed":KINDS,"observation":{"policy":obs.policy,"participating":obs.participating,"location":obs.home}}),
                 "options":{"num_predict":self.budget.tokens,"num_ctx":self.budget.context,"temperature":0}}
        result = self._request("/api/generate",query,deadline)
        if (type(result) is not dict or result.get("done") is not True or result.get("model") != self.model
                or type(result.get("response")) is not str or result.get("done_reason") != "stop"):
            raise ValueError("incomplete or invalid model result")
        if self.discover(deadline).get(self.model) != self.pin:
            raise ValueError("model changed during request")
        return result["response"].encode("utf-8")

class Fixture:
    classification = "MOCK_FIXTURE"
    def __init__(self, data=b'{"kind":"observe"}'):
        self.data = data
    def propose(self, obs):
        return self.data

def batches(seed, observations, provider=None, *, fallback=False, cancelled=lambda:False):
    if not isinstance(observations,(tuple,list)) or len(observations) > MAX_JOBS or any(type(o) is not Observation for o in observations):
        raise ValueError("invalid job list")
    if len({(o.tick,o.entity) for o in observations}) != len(observations):
        raise ValueError("duplicate job list")
    if provider is not None and type(provider) not in (Fixture,Ollama):
        raise ValueError("unknown policy provider")
    for offset in range(0,len(observations),MAX_BATCH):
        block = []
        for number,obs in enumerate(observations[offset:offset+MAX_BATCH],offset):
            status = "completed"
            classification = "RULE_SIMULATION" if provider is None else provider.classification
            begin = monotonic()
            if cancelled():
                status, kind = "cancelled","abstain"
            elif provider is None:
                kind = rule(seed,obs)["kind"]
            else:
                try:
                    kind = _shape(provider.propose(obs))
                except TimeoutError:
                    status = "timeout"
                except (ValueError,OSError,TypeError,KeyError,RecursionError,http.client.HTTPException):
                    status = "refused"
                if status != "completed":
                    kind = rule(seed,obs)["kind"] if fallback else "abstain"
                    if fallback:
                        classification = "RULE_SIMULATION_FALLBACK"
            action = {"actor":obs.entity,"observation":obs.pin(),"kind":kind}
            receipt = {"job":number,"classification":classification,"authority":"none","status":status,
                       "elapsed_ms":round((monotonic()-begin)*1000,3),"action_sha256":digest(action),
                       "provider": "loopback-ollama" if type(provider) is Ollama else ("fixture" if provider else "rule"),
                       "model":getattr(provider,"model",None),"advertised_digest":getattr(provider,"pin",None),
                       "sampling":({"context":provider.budget.context,"max_output":provider.budget.tokens,"temperature":0} if type(provider) is Ollama else None)}
            block.append((action,receipt))
        yield block
