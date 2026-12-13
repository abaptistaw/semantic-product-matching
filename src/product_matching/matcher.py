"""Exact, weighted lexical, semantic and constraint-aware retrieval."""
import math
from collections import Counter, defaultdict
import numpy as np

from .constraints import extract, tokens, validate, normalize
from .schema import Candidate, MatchResult
from .dataset import SPECS
from .query import canonical_query

METHODS = ("exact","lexical","semantic","lexical_rules","hybrid")

class Matcher:
    def __init__(self,catalog,embedder=None,vectors=None):
        self.catalog = tuple(catalog)
        self.by_sku = {p.sku:i for i,p in enumerate(catalog)}
        if not catalog or len(self.by_sku)!=len(catalog):
            raise ValueError("Catalog must be nonempty with unique SKUs")
        self.brands = {p.brand for p in catalog}
        self.by_cat = defaultdict(list)
        self.by_brand = defaultdict(list)
        self.postings = defaultdict(list)
        self.doc_tokens = []
        for i,p in enumerate(catalog):
            self.by_cat[p.category].append(i)
            self.by_brand[normalize(p.brand)].append(i)
            terms=set(tokens(p.description+" "+p.sku))
            self.doc_tokens.append(terms)
            for term in terms:
                self.postings[term].append(i)
        self.idf={t:1+math.log((len(catalog)+1)/(len(ix)+1)) for t,ix in self.postings.items()}
        self.doc_norm = np.asarray([sum(self.idf[t] for t in terms) for terms in self.doc_tokens],dtype=np.float32)
        self.embedder=embedder
        self.vectors=None if vectors is None else np.asarray(vectors,dtype=np.float32)
        if self.vectors is not None and (self.vectors.ndim!=2 or self.vectors.shape[0]!=len(catalog)):
            raise ValueError("Invalid catalog embeddings")

    def lexical_scores(self,text):
        terms=set(tokens(text))
        overlap=np.zeros(len(self.catalog),dtype=np.float32)
        for t in sorted(terms):
            if t in self.postings:
                overlap[self.postings[t]]+=self.idf[t]
        total=sum(self.idf.get(t,1.0) for t in terms)
        union=self.doc_norm+total-overlap
        return np.divide(overlap,union,out=np.zeros_like(overlap),where=union>0)

    def semantic_scores(self,text,query_vector=None):
        if self.vectors is None or (query_vector is None and self.embedder is None):
            raise ValueError("Semantic search requires a real Ollama index")
        q=self.embedder.embed([text])[0] if query_vector is None else np.asarray(query_vector,dtype=np.float32)
        if q.ndim!=1 or q.shape[0]!=self.vectors.shape[1] or not np.isfinite(q).all():
            raise ValueError("Query and catalog vector dimensions differ or vector is invalid")
        return np.clip(self.vectors @ q,-1,1)

    def match(self,text,method="hybrid",limit=8,query_vector=None,canonical_vector=None):
        if method not in METHODS or not 1<=limit<=100:
            raise ValueError("Unknown method or invalid limit")
        if not text.strip():
            return MatchResult(method,"review",None,(),"Empty request")
        c=extract(text,self.brands)
        if method=="exact":
            if c.sku in self.by_sku and not c.problems:
                p=self.catalog[self.by_sku[c.sku]]
                reasons=validate(c,p)
                return MatchResult(method,"match" if not reasons else "review",p.sku if not reasons else None,(Candidate(p,1.0,not reasons,reasons),),"Exact SKU" if not reasons else "SKU contradicts constraints",c.notes)
            return MatchResult(method,"no_match" if c.sku and not c.problems else "review",None,(),"No unambiguous known SKU",c.notes)
        lexical=self.lexical_scores(text)
        if method=="hybrid":
            expanded=canonical_query(text,self.brands)
            if query_vector is None and canonical_vector is None:
                if self.embedder is None:
                    raise ValueError("Hybrid search requires a real Ollama index")
                if expanded == text:
                    query_vector=self.embedder.embed([text])[0]
                    canonical_vector=query_vector
                else:
                    query_vector,canonical_vector=self.embedder.embed([text,expanded])
            # Existing callers supplying a raw vector alone remain supported;
            # the complete benchmark and UI always provide both views.
            raw=self.semantic_scores(text,query_vector)
            canonical=self.semantic_scores(expanded,canonical_vector) if canonical_vector is not None else raw
            semantic=0.5*raw+0.5*canonical
            lexical=0.5*lexical+0.5*self.lexical_scores(expanded)
            rank=0.55*np.maximum(semantic,0)+0.45*lexical
        elif method=="semantic":
            rank=self.semantic_scores(text,query_vector)
        else:
            rank=lexical
        def sorted_ids(ids):
            return sorted(ids,key=lambda i:(-float(rank[i]),self.catalog[i].sku))
        def candidate(i):
            p=self.catalog[i]
            reasons=validate(c,p)+c.problems
            return Candidate(p,float(rank[i]),not reasons,reasons)
        if method in ("lexical","semantic"):
            ids=sorted_ids(range(len(self.catalog)))[:limit]
            candidates=tuple(candidate(i) for i in ids)
            if not candidates or (method=="lexical" and candidates[0].score<=0):
                return MatchResult(method,"no_match",None,candidates,"No lexical overlap",c.notes)
            # Deliberately naive baseline: rank only, no constraint-based decision.
            return MatchResult(method,"match",candidates[0].product.sku,candidates,"Rank-only baseline; may be incompatible",c.notes)
        # Full structured filter before deciding. Do not truncate to a semantic top-K
        # before this step: a correct item might rank below conflicting ones.
        if c.sku:
            pool=[self.by_sku[c.sku]] if c.sku in self.by_sku else []
        elif c.category:
            pool=self.by_cat.get(c.category,[])
        else:
            pool=[]
        if c.brand:
            brand_ids=set(self.by_brand.get(c.brand,[]))
            pool=[i for i in pool if i in brand_ids]
        valid=[i for i in pool if not validate(c,self.catalog[i])]
        # Keep both accepted candidates and rejected, high-scoring examples visible.
        accepted=sorted_ids(valid)
        accepted_set=set(accepted[:limit])
        excluded=[i for i in sorted_ids(range(len(self.catalog))) if i not in accepted_set][:limit]
        shown_ids=accepted[:limit]+excluded[:max(0,limit-len(accepted[:limit]))]
        candidates=tuple(candidate(i) for i in shown_ids)
        if c.problems or (not c.category and not c.sku):
            return MatchResult(method,"review",None,candidates,"; ".join(c.problems) or "Unknown product family",c.notes)
        if c.sku and not valid and c.sku in self.by_sku:
            return MatchResult(method,"review",None,candidates,"Known SKU contradicts request",c.notes)
        if not valid:
            return MatchResult(method,"no_match",None,candidates,"No catalog product satisfies extracted constraints",c.notes)
        # If no exact SKU, require all family attributes and the brand, as well as a unique record.
        required=set(SPECS.get(c.category,{}).get("attrs",{}))
        if not c.sku and (not c.brand or not required or not required.issubset(c.attrs)):
            missing=(["brand"] if not c.brand else [])+sorted(required-set(c.attrs))
            return MatchResult(method,"review",None,candidates,"Missing mandatory attributes or brand: "+", ".join(missing),c.notes)
        if len(valid)!=1:
            return MatchResult(method,"review",None,candidates,f"{len(valid)} compatible candidates; manual selection required",c.notes)
        product=self.catalog[valid[0]]
        return MatchResult(method,"match",product.sku,candidates,"Unique candidate satisfying extracted constraints; human verification recommended",c.notes)
