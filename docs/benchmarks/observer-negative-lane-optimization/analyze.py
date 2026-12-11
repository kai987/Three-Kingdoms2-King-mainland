"""Recompute descriptive costs. Keep signed differences and separate gate populations."""
from collections import Counter
import json
from pathlib import Path
from statistics import median

from compare import compare, load

HERE=Path(__file__).parent


def page_cost(sample):
    phases=sample["phases"]
    pages=[p for phase in phases for p in phase["pages"]]
    work=Counter()
    for p in pages:
        stages=p["stages_ms"]
        for label,earlier in (("tuple","walk"),("lookup","tuple"),("demand","presence"),
                             ("gates","demand"),("missing_groups","gates")):
            work[label]+=stages[label]-stages[earlier]
        for kind,t in p["hits_ms"].items():
            work[kind]+=t["with_reasons"]
            work[kind+"_counter"]+=t["with_reasons"]-t["without_reasons"]
        for k in ("actual_scan_ms","actual_insert_ms","sparse_read_ms","negative_only_ms","index_store_ms"):
            work[k]+=p.get(k,0)
    for phase in phases:
        for k in ("index_setup_ms","index_invalidation_ms","teardown_ms","refresh_ms"):
            work[k]+=phase[k]
    work["charged_replacement_ms"]=sum(work[k] for k in ("sparse_read_ms","index_setup_ms","index_invalidation_ms","teardown_ms","index_store_ms"))
    work["feasible_net_ms"]=work["actual_scan_ms"]-work["charged_replacement_ms"]
    return work


def summarize():
    table={}
    for turn in (1,181,721,736):
        base=load(f"baseline-{turn}")
        phases=load(f"count-{turn}")["samples"][0]["phases"]
        counts=Counter()
        for phase in phases:
            for p in phase["pages"]:
                counts.update(p["counts"])
        samples=[page_cost(s) for s in load(f"cost-{turn}")["samples"]]
        table[turn]=dict(public_median=median(x["ms"] for x in base["samples"]),input=base["input"],
                         phases=len(phases),pages=sum(len(f["pages"]) for f in phases),
                         generations_with_pages=sum(len(set(p["generation"] for p in f["pages"])) for f in phases),
                         counts=counts,cost_samples=samples,median_ms={
                             key:median(s[key] for s in samples) for key in samples[0]})
    integrated={}
    for label in ("A","B"):
        runs=[]
        for sample in load("integrated-"+label)["samples"]:
            phases=sample["phases"]
            pages=[p for f in phases for p in f["pages"]]
            runs.append(dict(
                scan=sum(p["scan"] for p in pages),fresh_insertion=sum(p["insert"] for p in pages),
                index_setup_and_discard=sum(f["init_invalidate"] for f in phases),
                other_refresh=sum(f["refresh"] for f in phases),inclusive_phase=sum(f["inclusive_ms"] for f in phases)))
        integrated[label]=dict(samples=runs,medians={k:median(x[k] for x in runs) for k in runs[0]})
    parity=compare()
    trace=load("mutations-B")["samples"][0]
    assert trace["save"] == parity["save"] and trace["rng"] == parity["rng"]
    mutations=Counter(event["operation"] for phase in trace["phases"] for event in phase.get("mutations",[]))
    cost=sum(page.get("grouped_ordered_rejection_ms",0) for phase in trace["phases"] for page in phase["pages"])
    return dict(checkpoints=table,integrated=integrated,parity=parity,
                grouped_candidate_rejection_ms=cost,mutation_calls=mutations)


if __name__=="__main__":
    print(json.dumps(summarize(),indent=2))
