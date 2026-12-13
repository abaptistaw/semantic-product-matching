"""Metrics distinguish coverage, precision, abstention, and unavailable cases."""
from collections import Counter
from time import perf_counter
from datetime import datetime, timezone
import platform
import statistics

def evaluate(matcher, requests, methods, query_vectors=None, progress=None, canonical_vectors=None):
    report={"created_utc":datetime.now(timezone.utc).isoformat(),"python":platform.python_version(),
        "catalog_size":len(matcher.catalog),"request_count":len(requests),"methods":{}}
    records=[]
    for method in methods:
        counts=Counter()
        times=[]
        scenarios={}
        start=perf_counter()
        for i,r in enumerate(requests):
            now=perf_counter()
            vec=query_vectors[i] if query_vectors is not None and method in ("semantic","hybrid") else None
            canonical=canonical_vectors[i] if canonical_vectors is not None and method=="hybrid" else None
            result=matcher.match(r.text,method,query_vector=vec,canonical_vector=canonical)
            elapsed=(perf_counter()-now)*1000
            times.append(elapsed)
            correct=(result.status==r.expected_status and result.selected_sku==r.expected_sku)
            accepted=result.status=="match"
            correct_match=accepted and r.expected_status=="match" and result.selected_sku==r.expected_sku
            counts["correct"]+=int(correct)
            counts["accepted"]+=int(accepted)
            counts["correct_match"]+=int(correct_match)
            counts["expected_match"]+=int(r.expected_status=="match")
            counts["unsafe_accepts"]+=int(accepted and any(not x.compatible for x in result.candidates if x.product.sku==result.selected_sku))
            counts["true_review"]+=int(result.status=="review" and r.expected_status=="review")
            counts["true_no_match"]+=int(result.status=="no_match" and r.expected_status=="no_match")
            counts["review"]+=int(result.status=="review")
            counts["no_match"]+=int(result.status=="no_match")
            if r.expected_sku and any(c.product.sku==r.expected_sku for c in result.candidates):
                counts["recall_at_8_count"]+=1
            sc=scenarios.setdefault(r.scenario,Counter())
            sc["count"]+=1
            sc["correct"]+=int(correct)
            records.append({"method":method,"id":r.id,"scenario":r.scenario,"category":r.category,"expected_status":r.expected_status,"expected_sku":r.expected_sku or "",
                "status":result.status,"selected_sku":result.selected_sku or "","correct":correct,"latency_ms":round(elapsed,4),"notes":"; ".join(result.notes)})
            if progress and (i+1)%100==0:
                progress(method,i+1,len(requests))
        n=len(requests)
        div=lambda a,b: a/b if b else None
        report["methods"][method]={**dict(counts),
             "accuracy_all":div(counts["correct"],n),
             "coverage":div(counts["accepted"],n),
             "precision_accepted":div(counts["correct_match"],counts["accepted"]),
             "positive_recall":div(counts["correct_match"],counts["expected_match"]),
             "candidate_recall_at_8":div(counts["recall_at_8_count"],counts["expected_match"]),
             "median_decision_ms":statistics.median(times) if times else None,
             "p95_decision_ms":sorted(times)[max(0,math_ceil(.95*len(times))-1)] if times else None,
             "wall_seconds":perf_counter()-start,
             "scenarios":{k:dict(v) for k,v in scenarios.items()}}
    return report,records

def math_ceil(x):
    import math
    return math.ceil(x)
