"""Preregistered, paired, run-level synthetic comparisons and a bounded rule benchmark."""
import argparse
import json
from pathlib import Path
import platform
from random import Random
import statistics
import tempfile
from time import perf_counter
from .institutions import Lab, POLICIES
from .journal import MAX_BURST,create,inspect,mode,step
from .population import canonical,digest
from .scenario import load, validate

FALLBACK = "Preserve one row for every planned arm; pair only when both run-level measures exist."
FIELDS = {"schema","question","seeds","arms","metric","missing_policy"}
METRICS = ("overhead_units","helpers_units_proxy","unmet_simulated_resource_units")

def check(plan):
    if type(plan) is not dict or set(plan)!=FIELDS or plan["schema"]!="phipopulation.experiment.v1":
        raise ValueError("invalid experiment schema")
    if type(plan["question"]) is not str or not 1<=len(plan["question"])<=240 or plan["missing_policy"]!=FALLBACK:
        raise ValueError("question or failure policy missing")
    seeds,arms=plan["seeds"],plan["arms"]
    if type(seeds) is not list or not 3<=len(seeds)<=50 or any(type(x) is not int or not 0<=x<2**64 for x in seeds) or len(set(seeds))!=len(seeds):
        raise ValueError("invalid/duplicate seeds")
    if type(arms) is not list or not 2<=len(arms)<=len(POLICIES) or any(type(a) is not str or a not in POLICIES for a in arms) or arms[0]!="no-anc" or len(set(arms))!=len(arms) or plan["metric"] not in METRICS:
        raise ValueError("invalid arms, baseline or metric")
    return plan

def paired(baseline,alternative,planned=None):
    shared=sorted(baseline.keys()&alternative.keys())
    delta=[alternative[s]-baseline[s] for s in shared]
    count=len(delta)
    receipt={"paired_runs":count,"excluded_pairs":(planned if planned is not None else len(baseline.keys()|alternative.keys()))-count,
             "mean_delta":statistics.mean(delta) if delta else None, "interval":None,
             "method":"95% percentile bootstrap of paired seed runs, 2,000 draws; descriptive"}
    if count>=3:
        rng=Random(369)
        means=sorted(sum(rng.choice(delta) for _ in range(count))/count for _ in range(2000))
        receipt["interval"]=[means[49],means[1949]]
    return receipt

def experiment(scene,plan):
    check(plan)
    scene=validate(scene)
    if not 9<=scene["size"]<=369:
        raise ValueError("paired experiment supports 9–369 members")
    rows=[]
    for seed in plan["seeds"]:
        for arm in plan["arms"]:
            w=Lab(scene)
            people=list(w.base.members)
            try:
                key=w.submit(people[0],arm,contribution=2 if arm in ("project-pool","mixed","adverse-overhead") else 0)
                # Cohort selection uses the same fixed rule in all arms; no person-level inferential unit.
                for actor in people[:max(2,len(people)//3)]:
                    w.vote(key,actor,"join")
                result=w.fork(key,seed)
                rows.append({"seed":seed,"arm":arm,"status":"computed","observations":result})
            except (ValueError,RuntimeError) as exc:
                rows.append({"seed":seed,"arm":arm,"status":"failed","reason":type(exc).__name__})
    good={a:{x["seed"]:x["observations"][plan["metric"]] for x in rows if x["arm"]==a and x["status"]=="computed"} for a in plan["arms"]}
    planned=len(plan["seeds"])
    return {"classification":"RULE_SIMULATION","authority":"none","scenario_sha256":digest(scene),
            "preregistration_sha256":digest(plan),"rows":rows,"metric":plan["metric"],"planned":len(rows),
            "failures":sum(r["status"]=="failed" for r in rows),
            "paired":{arm:paired(good["no-anc"],good[arm],planned) for arm in plan["arms"][1:]}}

def benchmark(scene):
    scene=validate(scene)
    if scene["size"] not in (1000,10000):
        raise ValueError("scale fixtures support exactly 1,000 or 10,000 entities")
    cap=512
    with tempfile.TemporaryDirectory() as temp:
        start=perf_counter()
        path=Path(temp,"scale.sqlite")
        create(path,scene,cap=cap)
        mode(path,"running")
        result=step(path,0,MAX_BURST)
        elapsed=perf_counter()-start
        mode(path,"paused")
        begin=perf_counter()
        witness=inspect(path)
        replay_seconds=perf_counter()-begin
        if any(result[k]!=witness[k] for k in ("state_sha256","chain_sha256","tick")):
            raise RuntimeError("scale replay differs")
        result_size=sum(p.stat().st_size for p in Path(temp).iterdir())
    try:
        import resource
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        rss_bytes=rss*1024 if platform.system()=="Linux" else (rss if platform.system()=="Darwin" else None)
    except ImportError:
        rss_bytes=None
    return {"classification":"RULE_SIMULATION","authority":"none","size":scene["size"],"ticks":100,
            "process_peak_rss_bytes":rss_bytes,
            "admissions_per_tick":cap,"total_admissions":100*cap,"elapsed_s":elapsed,"replay_s":replay_seconds,
            "sql_file_bytes_after_close":result_size,"host":platform.system(),"python":platform.python_version(),
            "state_sha256":result["state_sha256"],"chain_replay_verified":True}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("scenario",type=Path)
    options=p.add_mutually_exclusive_group(required=True)
    options.add_argument("--plan",type=Path)
    options.add_argument("--scale",type=int,choices=(1000,10000))
    options.add_argument("--sensitivity",type=Path)
    args=p.parse_args()
    scene=load(args.scenario)
    if args.scale:
        result=benchmark({**scene,"size":args.scale})
    else:
        plan_path=args.plan or args.sensitivity
        with plan_path.open("rb") as stream:
            raw=stream.read(16385)
        if len(raw)>16384:
            p.error("protocol exceeds size cap")
        plan=json.loads(raw)
        if args.sensitivity:
            result={"classification":"RULE_SIMULATION","authority":"none","cases":[
                {"size":size,"note":"population-size sensitivity; ring generator with nine nodes",
                 "result":experiment({**scene,"size":size},plan)} for size in (9,27,108)]}
        else:
            result=experiment(scene,plan)
    print(canonical(result).decode("ascii"))

if __name__=="__main__":
    main()
