# Reproducible benchmark results · portfolio release 0.3.0

All catalog data and request labels are synthetic. No production accuracy or
real electrical/technical compatibility is implied.

## Measured v0.2.0 offline benchmark

Python 3.13.5 on Linux; 5,000 references; original 800-request test split.
The prior test data was kept byte-for-byte, and fixes were developed after
inspecting the original test errors (so it is no longer an untouched holdout).
No Ollama inference was run in this build environment.

| Method | Correct decisions | Correct matches / 560 | Accepted precision | Candidate recall@8 | Detected conflicts accepted |
|---|---:|---:|---:|---:|---:|
| exact | 260/800 | 140 | 100.00% | 25.00% | 0 |
| lexical | 309/800 | 309 | 38.63% | 73.04% | 371 |
| lexical_rules | 800/800 | 560 | 100.00% | 100.00% | 0 |

The 29 former false rejections (17 laptops, 12 cables) involved decimal comma
corruption in synthetic noisy descriptions. A narrowly scoped repair now
records its assumption. Lexical + rules correctly proposed all 560 expected
matches, and retained 120 reviews and 120 no-matches.

## New manually written challenge cases (offline)

| Method | Correct decisions | Correct matches / 20 | Detected conflicts accepted |
|---|---:|---:|---:|
| exact | 18/45 | 0 | 0 |
| lexical | 8/45 | 8 | 33 |
| lexical_rules | 45/45 | 20 | 0 |

The 45-case challenge also checks 17 reviews and 8 no-matches. It is separate
from the generated requests but was authored during this development cycle,
not obtained from an external source.

## Historical real v0.1.0 benchmark (project owner's PC)

Windows 10, Python 3.13.17, model qwen3-embedding:0.6b, cached catalog index.
Original JSON and CSV are preserved unchanged as v01-real-test.*.

| Method | Correct decisions / 800 | Correct matches / 560 | Candidate recall@8 | Conflicts accepted |
|---|---:|---:|---:|---:|
| exact | 260 | 140 | 25.00% | 0 |
| lexical | 309 | 309 | 73.04% | 371 |
| semantic | 198 | 198 | 57.86% | 489 |
| lexical_rules | 771 | 531 | 96.61% | 0 |
| hybrid | 771 | 531 | 98.39% | 0 |

Original hybrid retrieved 10 additional expected candidates versus lexical
+ rules, but did not increase correct automatic proposals. Raw query vector
generation took 13.11 s for 800 queries (excluding cached catalog indexing and
decision evaluation). Original v0.1.0 offline reports are also included. The initial informal observation is not part of this public snapshot.

## Verification at v0.2.0 (historical)

36 unit tests passed on Linux using Python 3.12 and 3.13. Tests include mock
vectors and do not measure model quality. Both v0.2.0 offline reports are
included. Streamlit source compiled but Windows/Streamlit runtime and Ollama
v0.2.0 inference have not been executed in this build environment. The revised
hybrid method has no verified improvement over v0.1.0 yet. Since the rules
already get all synthetic positive candidates, external manually labelled inputs
and a real catalog are necessary to establish incremental AI value.

## Historical v0.2.0 real results (project owner's PC, confirmed)

The supplied v02-real-test.* and v02-real-challenge.* are preserved byte for
byte. Both lexical_rules and hybrid decisions were 800/800 on the original
test set and 45/45 on the previous challenge, with zero incorrect acceptances.
The methods made identical decisions. On the 800 cases, hybrid raw+canonical
embedding generation took 28.80 seconds and decision evaluation 7.71 seconds.
The model was qwen3-embedding:0.6b, 1024 dimensions; the catalog was cached.

## v0.3.0 realistic challenge — measured offline

100 frozen synthetic requests. 80 answerable (60 unique + 20 ambiguous);
20 absent. Ranking metrics exclude absent requests.

| Ranking (no AI) | Hit@1 | Hit@5 | Hit@10 | MRR@10 | Set recall@10 |
|---|---:|---:|---:|---:|---:|
| Word | 50.00% | 66.25% | 71.25% | 0.5607 | 69.125% |
| Char3 | 73.75% | 87.50% | 95.00% | 0.8074 | 92.625% |
| Text fusion | 71.25% | 87.50% | 93.75% | 0.7841 | 91.00% |

The unchanged lexical_rules decision correctly handled 42/100:
6 correct unique proposals of 60, 20 correct reviews of 20, 16 correct
absences of 20. It made zero incorrect proposals. The other 58 decisions
differed from the expected labels, all abstentions (review). The important
difference between shortlist retrieval and confirmation is now measurable.
Character trigrams are a strong baseline, not an AI method.
No tuning was performed after evaluating the frozen set. The original 44 automated engine tests passed on Linux Python 3.12 and 3.13. Real results are below.

## v0.3.0 realistic challenge — real Qwen inference

The owner provided the original [JSON](v03-real-realistic.json) and
[CSV](v03-real-realistic.csv) reports, unchanged in this release.
Dataset and catalog hashes match those in the offline report; all 400
offline case/method records agree in decisions and rankings with the
corresponding real-run records.

| Method | Hit@1 | Hit@5 | Hit@10 | MRR@10 | Set recall@10 |
|---|---:|---:|---:|---:|---:|
| Word | 50.00% | 66.25% | 71.25% | 0.5607 | 69.125% |
| Char3 | 73.75% | 87.50% | 95.00% | 0.8074 | 92.625% |
| Text fusion | 71.25% | 87.50% | 93.75% | 0.7841 | 91.00% |
| Semantic | 72.50% | 93.75% | 96.25% | 0.8013 | 89.00% |
| Retrieval hybrid | **82.50%** | **97.50%** | **98.75%** | **0.8905** | **96.25%** |

80 answerable synthetic queries; 20 absent requests are excluded from ranked
retrieval. The hybrid's top-10 result is 79/80 vs 76/80 for Char3 and 75/80
for text fusion alone. The hybrid recovered 60/60 unique intended SKUs and
19/20 ambiguous requests in its top-10 results. In one ambiguous case
(REAL-013), no relevant SKU appeared in the hybrid top 10. The higher
retrieval recall is not evidence of confirmed technical compatibility.

Relative to the text-only fusion, adding semantic reciprocal-rank contributions
increased Hit@1 by 11.25 percentage points, Hit@5 by 10 points, and Hit@10
by 5 points. Better overall retrieval does not prove every query improved.

Guarded decisions remained identical (42/100 correct for both rule-only
and hybrid decision). Both proposed 6 correct unique matches (6/60 expected),
abstained correctly on 20 ambiguous requests and correctly rejected 16/20
absent requests. The remaining 58 were reviews rather than incorrect
proposals. No incorrect proposal was found in this sample.

Measured hardware/environment: Windows 10, Python 3.13.17, Core i7-4790,
GTX 1080 8 GB, 32 GB RAM (hardware reported by owner). Qwen3-Embedding:0.6b,
1024 dimensions, cached catalog. Raw query embedding 3.928 s, canonical
query embedding 1.454 s, cached catalog loading 0.053 s, all five ranking
methods 0.414 s, both decision methods 1.221 s. These are separate measured
phases of the batch; they are not per-request end-to-end latency or cold start.

The portfolio release preserves the measured engine version and original
reports. It exposes the bundled real report in Streamlit and adds evidence
consistency tests. No new inference was run in the packaging environment.
The updated UI is source-compiled but not runtime-tested here; the GitHub
workflow is configured, not yet executed. Results are not external validation.

Portfolio snapshot: 47 automated tests passed on Linux Python 3.12 and 3.13
(44 engine tests and 3 committed-evidence consistency tests).
