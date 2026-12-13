# Realistic challenge (v0.3.0)

## Why a new evaluation?

In v0.2.0 both decision methods got 800/800 expected statuses and 45/45
challenge cases on the developer-authored synthetic data. The hybrid decision
did not outperform rules alone. A broader input set and a strong non-AI
baseline are needed to test retrieval without conflating it with validation.

## Data and labels

100 manually authored fictional queries, five families, 20 cases per family:
12 unique intended matches (three abbreviation, three informal, three typo,
three reordered), four incomplete/ambiguous, four absent. Queries are invented
messages, not collected from customers in Bolivia or any other real source.
No external test or statistical claim is made. The author used the existing
synthetic catalog and had knowledge of the previous development.
The query strings and explicit expected brand/attributes were authored first.
The relevant SKU set was obtained by exact matching those explicit labels
against the catalog using build_realistic.py, not via the evaluated extractor.
The complete CSV was generated and frozen before evaluation, and its SHA-256 is
included in each report and checked in the test suite. The model and ranking
methods receive solely query text, not the gold labels, category, or attributes.
The deliberate typo examples encode intended fictional brand spellings. They
are retrieval targets, not authority to accept a corrected brand automatically.

## Retrieval experiment (all 5,000 references)

1. Word: existing IDF-weighted token Jaccard.
2. Char3: TF-IDF character trigram cosine, lowercased/accent-normalized text.
3. Text fusion: equal-weight reciprocal rank fusion of Word and Char3.
4. Semantic: raw description embeddings, local Qwen, cosine.
5. Retrieval hybrid: equal-weight reciprocal rank fusion of Word, Char3,
   and Semantic. RRF offset 60, fixed before measuring; no parameter tuning.
   Tied scores receive equal competition ranks; zero lexical overlap contributes
   zero reciprocal-rank score. Deterministic SKU tie break.

All rankers return a shortlist, not a purchasing decision. The raw and
canonical model embeddings are calculated separately; canonical embeddings
are used only by the unchanged v0.2.0 guarded hybrid decision.

## Metrics

Retrieval denominator: 80 cases with at least one relevant SKU.
- Hit@1/5/10: fraction of cases with at least one relevant SKU in top K.
- Set recall@K: average fraction of each case's full relevant SKU set retrieved.
- MRR@10: average reciprocal position of the first relevant SKU (zero if absent).
- Report unique/ambiguous and style/category breakdowns separately.
- Absent cases have no positive gold references; retrieval metrics are undefined
  (blank in CSV), not counted as misses or correct rejections.

Decision denominator: all 100 cases. Count exact status and expected unique SKU,
correct/incorrect proposals, correct reviews/absences, detected conflict accepts.
An incorrect proposal includes proposals for an ambiguous or absent query.
The decision methods and extraction grammar were intentionally not changed.
No new automatic selection logic is driven by the retrieval ranking.

Both JSON and CSV preserve individual results, gold and predicted SKUs; CSV has
one row per query and evaluated retrieval or decision method. The metrics do not
prove product suitability. Only synthetic test data; professional confirmation
is essential for any real technical component. For a commercial system, evaluate
independently labelled authorized customer descriptions and inventory records.

## Reproduce

Use BENCHMARK.ps1 -Semantic -Split realistic or
python -m product_matching.realistic --semantic from the project directory.
Omit --semantic for the offline baseline. The offline report excludes semantic
and retrieval_hybrid rather than simulating their results. Model digest, index
reuse, query embedding durations, ranking and decision wall durations, and data
hashes are recorded. No paid APIs or extra Python dependencies are needed.
