"""Frozen synthetic challenge: rank retrieval separately from guarded decisions."""
import argparse
import csv
import hashlib
import json
import math
import platform
from datetime import datetime, timezone
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import numpy as np

from . import __version__
from .constraints import normalize
from .dataset import load_catalog
from .embeddings import OllamaEmbeddings, EmbeddingError, DEFAULT_MODEL
from .matcher import Matcher
from .query import canonical_query

K = (1, 5, 10)
RRF_K = 60

@dataclass(frozen=True)
class Case:
    id: str
    text: str
    category: str
    style: str
    status: str
    relevant: tuple[str, ...]

def load_cases(path, catalog):
    """Check frozen gold against catalog; retrieval receives only query text."""
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    cases = []
    for r in rows:
        attrs = json.loads(r["expected_attrs"])
        expected = set(json.loads(r["relevant_skus"]))
        oracle = {p.sku for p in catalog if p.category == r["category"]
                  and p.brand == r["expected_brand"]
                  and all(p.attrs.get(k) == v for k, v in attrs.items())}
        status = "match" if len(expected) == 1 else "review" if expected else "no_match"
        if expected != oracle or status != r["expected_status"] or not r["text"].strip():
            raise ValueError(f"Invalid gold label: {r['id']}")
        cases.append(Case(r["id"], r["text"], r["category"], r["style"], status, tuple(sorted(expected))))
    if not cases or len({c.id for c in cases}) != len(cases):
        raise ValueError("Missing or duplicate challenge cases")
    return cases

def trigrams(text):
    """Character-level lexical baseline, no synonyms or attribute grammar."""
    t = " ".join(normalize(text).split())
    t = " " + t + " "
    return Counter(t[i:i+3] for i in range(max(0, len(t)-2)))

class CharIndex:
    def __init__(self, docs):
        self.n = len(docs)
        freq = defaultdict(list)
        for i, doc in enumerate(docs):
            for token, count in trigrams(doc).items():
                freq[token].append((i, count))
        self.idf = {t: 1.0 + math.log((self.n+1)/(len(a)+1)) for t,a in freq.items()}
        norm = np.zeros(self.n, dtype=np.float64)
        self.postings = {}
        for t, vals in freq.items():
            ids = np.asarray([i for i,_ in vals], dtype=np.int64)
            w = np.asarray([(1+math.log(c))*self.idf[t] for _,c in vals])
            self.postings[t] = (ids, w)
            norm[ids] += w*w
        self.norm = np.sqrt(norm)

    def scores(self, query):
        qnorm = 0.0
        dot = np.zeros(self.n, dtype=np.float64)
        for t, c in trigrams(query).items():
            w = (1+math.log(c))*self.idf.get(t,1.0)
            qnorm += w*w
            if t in self.postings:
                ids, weights = self.postings[t]
                dot[ids] += w*weights
        denom = self.norm * math.sqrt(qnorm)
        return np.divide(dot, denom, out=np.zeros_like(dot), where=denom>0)

def reciprocal_component(scores, lexical=False):
    """Competition ranks for ties, with no lexical contribution for no overlap."""
    scores = np.asarray(scores, dtype=np.float64)
    ordered = np.sort(-scores)
    rank = 1 + np.searchsorted(ordered, -scores, side="left")
    out = 1.0/(RRF_K + rank)
    return np.where(scores>0, out, 0.0) if lexical else out

class Ranker:
    """All 5,000 catalog entries eligible; no gold attributes or category filter."""
    def __init__(self, matcher):
        self.matcher = matcher
        self.keys = np.array([p.sku for p in matcher.catalog])
        self.char = CharIndex([p.description+" "+p.sku for p in matcher.catalog])

    def scores(self, text, raw_vector=None):
        word = self.matcher.lexical_scores(text)
        char = self.char.scores(text)
        word_rank = reciprocal_component(word, True)
        char_rank = reciprocal_component(char, True)
        result = {"word":word, "char3":char, "text_fusion":word_rank+char_rank}
        if raw_vector is not None:
            sem = self.matcher.semantic_scores(text, raw_vector)
            result.update(semantic=sem, retrieval_hybrid=word_rank+char_rank+reciprocal_component(sem))
        return result

    def ranked(self, scores, limit=10):
        # Equal-score ordering is deterministic; finite list cannot promise suitability.
        order = np.lexsort((self.keys,-np.asarray(scores)))[:limit]
        return tuple(self.keys[order].tolist())

def retrieval_metrics(top, relevant):
    gold = set(relevant)
    if not gold:
        return None
    rr = next((1/i for i,s in enumerate(top,1) if s in gold),0.0)
    values = {"mrr_at_10":rr}
    for k in K:
        count = len(gold.intersection(top[:k]))
        values[f"hit_at_{k}"] = float(count>0)
        values[f"set_recall_at_{k}"] = count/len(gold)
    return values

def summarize_ranking(records):
    valid=[r for r in records if r["metrics"] is not None]
    def aggregate(group):
        if not group:
            return {"answerable":0}
        return {"answerable":len(group), **{k:sum(r["metrics"][k] for r in group)/len(group) for k in group[0]["metrics"]}}
    return {**aggregate(valid),
            "unique":aggregate([r for r in valid if r["expected_status"]=="match"]),
            "ambiguous":aggregate([r for r in valid if r["expected_status"]=="review"]),
            "by_style":{s:aggregate([r for r in valid if r["style"]==s]) for s in sorted({r["style"] for r in valid})},
            "by_category":{c:aggregate([r for r in valid if r["category"]==c]) for c in sorted({r["category"] for r in valid})}}

def summarize_decisions(records):
    n=len(records)
    accepted=sum(r["status"]=="match" for r in records)
    good=sum(r["correct"] and r["status"]=="match" for r in records)
    return {"count":n, "correct":sum(r["correct"] for r in records),
            "accuracy":sum(r["correct"] for r in records)/n,
            "accepted":accepted, "correct_accepts":good, "incorrect_accepts":accepted-good,
            "accepted_precision":good/accepted if accepted else None,
            "expected_matches":sum(r["expected_status"]=="match" for r in records),
            "correct_reviews":sum(r["correct"] and r["status"]=="review" for r in records),
            "correct_no_matches":sum(r["correct"] and r["status"]=="no_match" for r in records),
            "status_counts":dict(Counter(r["status"] for r in records)),
            "detected_conflict_accepts":sum(r["detected_conflict"] for r in records),
            "by_style":{s:{"count":sum(r["style"]==s for r in records),
                           "correct":sum(r["style"]==s and r["correct"] for r in records)}
                         for s in sorted({r["style"] for r in records})}}

def run_cases(matcher, cases, raw=None, canonical=None):
    ranker=Ranker(matcher)
    ranking=defaultdict(list)
    decisions=defaultdict(list)
    details=[]
    ranking_seconds=0.0
    decision_seconds=0.0
    for i,c in enumerate(cases):
        base={"id":c.id,"text":c.text,"category":c.category,"style":c.style,
              "expected_status":c.status,"gold_count":len(c.relevant),"gold_skus":json.dumps(c.relevant)}
        start=perf_counter()
        scores=ranker.scores(c.text,None if raw is None else raw[i])
        for method, score in scores.items():
            top=ranker.ranked(score)
            metrics=retrieval_metrics(top,c.relevant)
            rec={**base,"kind":"ranking","method":method,"top10":json.dumps(top),"metrics":metrics}
            ranking[method].append(rec)
            details.append(rec)
        ranking_seconds+=perf_counter()-start
        start=perf_counter()
        for method in (["lexical_rules","hybrid"] if raw is not None else ["lexical_rules"]):
            result=matcher.match(c.text,method,limit=10,query_vector=None if raw is None else raw[i],
                                 canonical_vector=None if canonical is None else canonical[i])
            expected_sku=c.relevant[0] if c.status=="match" else None
            correct=result.status==c.status and result.selected_sku==expected_sku
            conflict=any(not x.compatible for x in result.candidates if x.product.sku==result.selected_sku)
            rec={**base,"kind":"decision","method":method,
                 "top10":json.dumps([x.product.sku for x in result.candidates]),
                 "status":result.status,"selected_sku":result.selected_sku or "",
                 "correct":correct,"detected_conflict":conflict,
                 "explanation":result.explanation,"notes":"; ".join(result.notes)}
            decisions[method].append(rec)
            details.append(rec)
        decision_seconds+=perf_counter()-start
    report={"ranking":{m:summarize_ranking(rows) for m,rows in ranking.items()},
            "decisions":{m:summarize_decisions(rows) for m,rows in decisions.items()},
            "ranking_wall_seconds":ranking_seconds,"decision_wall_seconds":decision_seconds}
    return report,details

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",default="datasets")
    parser.add_argument("--output",default="benchmarks/local-v03-realistic")
    parser.add_argument("--semantic",action="store_true")
    parser.add_argument("--cache",default=".cache")
    parser.add_argument("--model",default=DEFAULT_MODEL)
    args=parser.parse_args(argv)
    try:
        data=Path(args.data)
        catalog=load_catalog(data/"catalog.csv")
        cases=load_cases(data/"realistic.csv",catalog)
        meta={"lab_version":__version__,"python":platform.python_version(),"created_utc":datetime.now(timezone.utc).isoformat(),"catalog_size":len(catalog),"request_count":len(cases),
              "expected_status_counts":dict(Counter(c.status for c in cases)),
              "synthetic_data":True,"gold_sha256":hashlib.sha256((data/"realistic.csv").read_bytes()).hexdigest(),
              "catalog_sha256":hashlib.sha256((data/"catalog.csv").read_bytes()).hexdigest(),
              "embedding_inference":"not run","rrf_k":RRF_K,"ranking_cutoffs":list(K)}
        raw=canonical=vectors=adapter=None
        if args.semantic:
            adapter=OllamaEmbeddings(args.model)
            digest=adapter.digest()
            print(f"Local model: {args.model} ({digest[:16]}...)")
            start=perf_counter()
            vectors,hit=adapter.cached_index([p.description for p in catalog],args.cache)
            meta.update(embedding_inference="real local Ollama",model=args.model,model_digest=digest,
                        vector_dimensions=vectors.shape[1],catalog_cache_hit=hit,catalog_index_seconds=perf_counter()-start)
            start=perf_counter()
            raw=adapter.embed([c.text for c in cases])
            meta["raw_embedding_seconds"]=perf_counter()-start
            start=perf_counter()
            brands={p.brand for p in catalog}
            canonical=adapter.embed([canonical_query(c.text,brands) for c in cases])
            meta["canonical_embedding_seconds"]=perf_counter()-start
        report,details=run_cases(Matcher(catalog,adapter,vectors),cases,raw,canonical)
        report.update(meta)
        prefix=Path(args.output)
        prefix.parent.mkdir(parents=True,exist_ok=True)
        prefix.with_suffix(".json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        fields=list(dict.fromkeys(k for row in details for k in row))
        # Flatten metrics to CSV columns for easier sorting; absent rows have blanks.
        fields=[f for f in fields if f!="metrics"]+[f for f in ("mrr_at_10",*(f"{t}_at_{k}" for k in K for t in ("hit","set_recall")))]
        with prefix.with_suffix(".csv").open("w",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=fields)
            w.writeheader()
            for row in details:
                values=dict(row); metrics=values.pop("metrics",None)
                if metrics: values.update(metrics)
                w.writerow(values)
        print(json.dumps(report,indent=2))
        print(f"Saved {prefix.with_suffix('.json')} and {prefix.with_suffix('.csv')}")
        return 0
    except (EmbeddingError,ValueError,OSError) as e:
        print(f"ERROR: {e}",file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
