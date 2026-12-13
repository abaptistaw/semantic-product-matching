import argparse
import csv
import json
import sys
from pathlib import Path
from time import perf_counter
from .dataset import write_data,load_catalog,load_requests,SEED
from .embeddings import OllamaEmbeddings,EmbeddingError,DEFAULT_MODEL
from .matcher import Matcher,METHODS
from .evaluation import evaluate
from .query import canonical_query
from . import __version__

def main(argv=None):
    parser=argparse.ArgumentParser(description="Reproducible synthetic product matching laboratory")
    sub=parser.add_subparsers(dest="command",required=True)
    gen=sub.add_parser("generate")
    gen.add_argument("--data",default="datasets")
    bench=sub.add_parser("benchmark")
    bench.add_argument("--data",default="datasets")
    bench.add_argument("--output",default="benchmarks/local-v03-cli")
    bench.add_argument("--model",default=DEFAULT_MODEL)
    bench.add_argument("--cache",default=".cache")
    bench.add_argument("--semantic",action="store_true",help="Use actual local Ollama; fail if unavailable")
    bench.add_argument("--split",choices=["all","test","calibration","challenge"],default="test")
    bench.add_argument("--limit",type=int,default=None)
    search=sub.add_parser("search")
    search.add_argument("text")
    search.add_argument("--data",default="datasets")
    search.add_argument("--method",choices=METHODS,default="lexical_rules")
    search.add_argument("--model",default=DEFAULT_MODEL)
    search.add_argument("--cache",default=".cache")
    args=parser.parse_args(argv)
    if args.command=="generate":
        a,b=write_data(args.data)
        print(f"Generated {len(a)} products and {len(b)} requests (seed {SEED}).")
        return 0
    try:
        data=Path(args.data)
        catalog=load_catalog(data/"catalog.csv")
        use_semantic=args.semantic if args.command=="benchmark" else args.method in ("semantic","hybrid")
        vectors=embedder=None
        extra={"embedding_inference":"not run","seed":SEED,"lab_version":__version__}
        if use_semantic:
            embedder=OllamaEmbeddings(args.model)
            digest=embedder.digest()
            print(f"Building/reusing real local index for {args.model} ({digest[:16]}...)")
            start=perf_counter()
            vectors,cached=embedder.cached_index([p.description for p in catalog],args.cache,lambda a,b:print(f"Catalog {a}/{b}",flush=True) if a==b or a%256==0 else None)
            extra.update(embedding_inference="real local Ollama", model=args.model,model_digest=digest,vector_dimensions=vectors.shape[1],catalog_cache_hit=cached,catalog_index_seconds=perf_counter()-start)
        matcher=Matcher(catalog,embedder,vectors)
        if args.command=="search":
            r=matcher.match(args.text,args.method)
            print(f"{r.status}: {r.selected_sku or '-'} | {r.explanation}")
            for note in r.notes:
                print(f"NOTE: {note}")
            for c in r.candidates:
                print(f"{c.score:.4f} {c.product.sku}: {c.product.description} | {'; '.join(c.reasons) or 'no extracted conflict'}")
            return 0
        requests=[r for r in load_requests(data/("challenge.csv" if args.split=="challenge" else "requests.csv")) if args.split=="all" or r.split==args.split]
        if args.limit is not None:
            if args.limit<1: raise ValueError("--limit must be positive")
            requests=requests[:args.limit]
        if not requests: raise ValueError("Empty evaluation split")
        query_vectors=canonical_vectors=None
        if use_semantic:
            start=perf_counter()
            query_vectors=embedder.embed([r.text for r in requests],lambda a,b:print(f"Queries {a}/{b}",flush=True) if a==b or a%256==0 else None)
            extra["query_embedding_seconds"]=perf_counter()-start
            start=perf_counter()
            canonical_vectors=embedder.embed([canonical_query(r.text,matcher.brands) for r in requests],lambda a,b:print(f"Canonical queries {a}/{b}",flush=True) if a==b or a%256==0 else None)
            extra["canonical_embedding_seconds"]=perf_counter()-start
            extra["hybrid_rank"]="0.55 semantic (raw + canonical average) + 0.45 lexical (raw + canonical average)"
        methods=["exact","lexical","lexical_rules"]+(["semantic","hybrid"] if use_semantic else [])
        report,records=evaluate(matcher,requests,methods,query_vectors,progress=lambda m,a,b:print(f"{m}: {a}/{b}",flush=True),canonical_vectors=canonical_vectors)
        report.update(extra,split=args.split,synthetic_data=True,latency_note="Decision latency excludes query embeddings; embedding/index durations reported separately.")
        output=Path(args.output)
        output.parent.mkdir(parents=True,exist_ok=True)
        output.with_suffix(".json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        with output.with_suffix(".csv").open("w",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(records[0]))
            w.writeheader()
            w.writerows(records)
        print(json.dumps(report,indent=2))
        print(f"Saved {output.with_suffix('.json')} and {output.with_suffix('.csv')}")
        return 0
    except (EmbeddingError,ValueError,OSError) as e:
        print(f"ERROR: {e}",file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
