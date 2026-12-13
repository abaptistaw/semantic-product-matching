# Methodology and scope

## Synthetic data

Each of five Cartesian product families generates 1,000 distinct SKUs from
fictional brands and simplified attributes. The combinations may not be
commercially plausible. Fixed seed 20261213; 200 distinct catalog products
sampled per family, then a request is generated. The synthetic labels are
derived from a known source SKU, not human-labelled purchasing decisions.

For each family: 35 SKU requests, 55 paraphrases, 30 noisy descriptions,
20 typographical variants, 30 incomplete/ambiguous and 30 explicitly
unavailable-brand requests. Every fifth case within each scenario is assigned
to calibration (200 total); the other 800 form the test split. These sets have
separate sampled SKU sources, but share templates and the catalog. This is not
a statistically independent external test. Some noisy decimal inputs are
damaged by punctuation transformations; the intended original SKU is retained
as ground truth. Version 0.2.0 repairs a single split numeric dimension before
mm² or inches, with an explicit note requiring confirmation. Repeated separators
or detected contradictions trigger review. This narrow assumption was made after
inspecting errors in the original test set. A separate 45-case manually authored
challenge covers 20 matches, 17 reviews, and 8 absent items; it was written during
this revision and is not an independent external blind test.

## Algorithms

- Exact: match a known SKU, abstain on detected conflicts.
- Lexical: IDF-weighted token Jaccard score using an inverted index.
- Semantic: normalized local embeddings, cosine via matrix dot product.
  Uses plain descriptions for both query and corpus, intentionally as a
  simple baseline rather than model-specific prompt optimization.
- Lexical + rules: extract category, brand, SKU and supported mandatory fields;
  compare each extracted attribute with the catalog. Require a unique compatible
  product and complete fields when SKU is missing.
- Hybrid v0.2: averages raw and canonical-query cosine scores and averages raw
  and canonical-query lexical scores; uses 0.55 × max(0, average cosine) +
  0.45 × average lexical score to rank candidates,
  with the same decision constraints. These initial weights are not calibrated
  and scores have no probabilistic meaning. The canonical query contains only
  recognized attributes; the original description is retained as a second view.
  The plain semantic baseline and catalog embeddings are unchanged.

Rules filter the entire category/brand pool rather than cutting off at semantic
top-K. This reduces the chance that a candidate is omitted solely because it
has a lower embedding score. A strict unique-match decision means embeddings
may change candidate ranking but do not necessarily improve accepted matches
on this artificial catalog. The lab **does not claim a gain from AI itself**;
the actual experiment will measure whether semantic retrieval improves candidate
recall and whether adding more varied data exposes gaps in rules. As v0.2.0
lexical + rules has perfect candidate recall on the edited synthetic benchmark,
there is no remaining measurable headroom for hybrid recall on that split;
realistic independent inputs are necessary to establish any incremental gain.

## Metrics

- All-case accuracy: exact expected SKU and expected status on all requests.
- Coverage: fraction with proposed SKU (status match), even for baselines.
- Accepted precision: correctly identified positive cases / all accepted cases.
- Positive recall: correctly identified positives / expected positive cases.
- Candidate recall@8: expected SKU present in displayed candidates / positives.
- Conflicting accepts: proposed products with detected rule conflicts; not a
  universal safety metric (the grammar cannot detect every conflict).
- Review and no-match counts and per-scenario accuracy.
- Decision median/p95 and wall time, not including model generation for the
  semantic benchmark. Index creation/cache and query embedding time are recorded
  separately. Compare only identical splits and batch configurations.

## Limitations and future evaluation

No external evaluation, no calibrated confidence threshold, no arbitrary PDF
or WhatsApp parsing, no image OCR, no ERP/CRM, no pricing or stock verification,
no synonym-learning, no real technical product equivalence. Units are simplified
(decimal TB conversion), supported attributes are explicit; unknown category,
ambiguity and unsupported variants can require manual review. A complete
attribute match is not proof of real commercial or engineering suitability.

Test with authorized real catalogs and independent human labels before drawing
commercial conclusions. Compare model variants, category-level errors, ranked
recall, latency, and end-to-end manual correction time. Never use this prototype
to select safety-critical electrical parts or other components without
professional verification.
