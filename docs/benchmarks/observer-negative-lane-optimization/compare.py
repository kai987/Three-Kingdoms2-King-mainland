"""Require exact July semantic parity before the uninstrumented timing gate."""
import json
from collections import Counter
from pathlib import Path

RAW = Path(__file__).parent / "raw"


def load(name):
    return json.loads((RAW / (name + ".json")).read_text())


def compare():
    left, right = (load("ordered-" + arm)["samples"][0] for arm in ("A", "B"))
    assert left["save"] == right["save"]
    assert left["rng"] == right["rng"] == {"state": 344408182, "draws": 59116}
    fields = ("gen","seed","active","missing_groups","cached_offers","cached_failures",
              "all_city_offers","all_city_failures")
    counts, comparisons, missing, peak = Counter(), 0, 0, 0
    for a,b in zip(left["phases"],right["phases"],strict=True):
        assert (a["owner"],a["phase"]) == (b["owner"],b["phase"])
        counts.update(b["counts"])
        for x,y in zip(a["pages"],b["pages"],strict=True):
            for key in fields:
                assert x[key] == y[key], (a["owner"],comparisons,key)
            comparisons += 1
            missing += sum(len(xs)*len(ys) for xs,ys in x["missing_groups"])
            peak = max(peak,y.get("estimated_index_bytes",0))
    assert missing == 4621 and counts["empty_source_visits_avoided"] == 17160
    assert counts["positive_sources_replayed"] == 614 and right["retained"] == 0
    stock, candidate = (load("receipts-" + arm)["receipts"] for arm in ("A","B"))
    assert stock == candidate
    row, = stock["receipts"]["rows"]
    assert row["rng"] == left["rng"] and row["save"] == left["save"]
    assert (len(stock["pages"]), sum(p["offers"] for p in stock["pages"]), row["order_entries"]) == (70,1910,107)
    views=[]
    for a,b in zip(*(load("views-"+arm)["samples"] for arm in ("A","B")),strict=True):
        assert all(a[k]==b[k] for k in ("save","view","rng","turn","byte_count"))
        views.append(a["view"])
    assert len(views) == 3  # Public session revision advances at each restore.
    cases=load("faults-A")["cases"]
    assert cases == load("faults-B")["cases"] and len(cases)==5
    for arm in ("A","B"):
        life=load("lifecycle-"+arm)
        assert life["first"]==life["recovered"] and life["workers"]==2
        assert life["recovered"]["save"]==row["save"]
    return dict(ranked_pages=70,city_cache_pages=comparisons,logical_offers=1910,
                action_order_entries=107,missing_lanes=missing,counts=dict(counts),
                indexes_created=right["indexes_created"],retained=right["retained"],
                max_estimated_index_bytes=peak,save=row["save"],rng=row["rng"],
                hydrated_views=views,fault_cases=len(cases))


if __name__=="__main__":
    print(json.dumps(compare(),indent=2))
