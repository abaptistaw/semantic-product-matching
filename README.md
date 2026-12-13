# Semantic Product Matching

**Local AI + information retrieval + deterministic validation**

A reproducible Python laboratory for matching informal Spanish product requests to catalog references. It compares conventional retrieval with local embeddings, then separates finding relevant candidates from confirming a unique specification-compatible match.

[Español](README.es.md) · [Benchmark evidence](benchmarks/RESULTS.md) · [Methodology](docs/REALISTIC.md) · [Run locally](#quick-start)

![Comparison of five ranking methods at Hit@1, Hit@5 and Hit@10 on the frozen synthetic challenge](docs/assets/retrieval-benchmark.png)

## Results at a glance

Real inference with **Qwen3 Embedding 0.6B through Ollama** on a Windows 10 workstation (Intel Core i7-4790, GTX 1080 8 GB VRAM, 32 GB RAM). No paid inference APIs.

| Ranked retrieval method | Hit@1 | Hit@5 | Hit@10 | MRR@10 |
|---|---:|---:|---:|---:|
| Word overlap | 50.00% | 66.25% | 71.25% | 0.5607 |
| Character trigrams | 73.75% | 87.50% | 95.00% | 0.8074 |
| Text fusion | 71.25% | 87.50% | 93.75% | 0.7841 |
| Semantic (Qwen) | 72.50% | 93.75% | 96.25% | 0.8013 |
| **Text + AI fusion** | **82.50%** | **97.50%** | **98.75%** | **0.8905** |

**79/80** answerable queries retrieved at least one relevant product in the top 10, compared with 76/80 for the strongest individual non-AI baseline at that cutoff. The fusion recovered all 60 uniquely labelled requests within the top 10. Adding semantic ranking to the same textual fusion improved Hit@5 by 10 percentage points.

These are results on a **frozen synthetic dataset**, not customer traffic or production performance. Hit@K measures candidate retrieval, not automatic identification. The unchanged decision engine correctly resolved 42/100 statuses on this realistic challenge, including only 6/60 unique matches, with zero incorrect proposals in this sample.

[Actual JSON report](benchmarks/v03-real-realistic.json) · [Per-query CSV](benchmarks/v03-real-realistic.csv) · [Offline baseline](benchmarks/offline-v03-realistic.json)

## Why this matters

A product request such as:

> una compu Nexora de 8 gigas de RAM, disco de 1 tera y monitor de 14 pulgadas

may use vocabulary and units that differ from a catalog's wording. On this fictional benchmark case, character trigrams missed the intended SKU in the top 10. The fused method ranked it first. This illustrates why multiple retrieval signals matter, while accurate technical confirmation remains a separate problem.

## System design

```mermaid
flowchart TD
    A[Spanish customer query] --> B[Word overlap]
    A --> C[Character trigrams]
    A --> D[Local Ollama embeddings]
    B --> E[Reciprocal rank fusion]
    C --> E
    D --> E
    E --> F[Ranked shortlist]
    A --> G[Attribute extraction and strict rules]
    G --> H[Proposal / review / no match]
    F --> I[Retrieval metrics]
    H --> J[Decision metrics]
```

The v0.3 retrieval fusion is deliberately evaluated independently of the v0.2 guarded decision. It does **not** automatically turn the top-ranked product into a proposal. Ranking weights and rules were fixed before evaluating the new challenge.

### Engineering highlights

- Python 3.12/3.13 and NumPy; bilingual Streamlit UI.
- Semantic search using a local in-process client for Ollama's HTTP API, cosine similarity and normalized 1,024-dimensional embeddings for the tested model.
- IDF-weighted token overlap, character trigrams, and reciprocal rank fusion (RRF).
- Deterministic unit/attribute extraction, conflict checks, explicit abstention.
- Persistent catalog vector cache keyed by model digest and catalog contents.
- Offline test mode without Ollama; no artificial embedding fallback.
- Labelled datasets, JSON aggregates and per-case CSV evidence; automated tests and a Windows/Linux CI workflow.

## Quick start

Prerequisites: Python 3.12 or 3.13; optionally [Ollama](https://ollama.com/) and the embedding model. Installing dependencies and model weights may require internet access; inference then runs locally.

### Windows (PowerShell)

From the project directory, first review the scripts, then run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\INSTALL.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\RUN.ps1
```

The installer uses Python 3.13 and a project-local `.venv`. The demo runs on loopback (normally http://127.0.0.1:8501); stop it with Ctrl+C. Browse the recorded **Realistic challenge** results without running inference.

### macOS / Linux / other Python environments

```bash
python -m venv .venv
# Activate the virtual environment for your shell:
# POSIX: source .venv/bin/activate
# PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -e ".[demo]"
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

### Run a real local AI benchmark

Start Ollama, then check the downloaded model:

```bash
ollama list
ollama pull qwen3-embedding:0.6b  # only needed if missing
```

```bash
python -m product_matching.realistic --semantic
```

Or on Windows:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\BENCHMARK.ps1 -Semantic -Split realistic
```

A first run builds and caches the catalog embeddings; subsequent runs reuse a matching index. New `benchmarks/local-v03-realistic.json` and `.csv` files are ignored by Git, preserving committed reference reports. Omit `--semantic` (or `-Semantic`) to run only the offline methods. If the model/server is unavailable, the semantic command fails rather than inventing results.

## Data and evaluation

| Dataset | Size | Purpose |
|---|---:|---|
| Synthetic catalog | 5,000 | Five product families; fictional labels |
| Generated requests | 1,000 | 200 calibration, 800 test |
| Earlier authored challenge | 45 | v0.2 regression and ambiguity |
| Frozen realistic challenge | 100 | 60 unique, 20 ambiguous, 20 absent |

The realistic challenge measures Hit@K, set recall@K and MRR@10 on 80 answerable cases, and exact decision correctness on all 100. All test descriptions are invented; no customer data is included. See [methodology](docs/METHODOLOGY.md) and [realistic challenge design](docs/REALISTIC.md).

## Project layout

```text
src/product_matching/  Retrieval, attributes, validation, benchmark CLI
datasets/              Frozen catalog, queries and label builder
benchmarks/            Historical, offline and real local evidence
docs/                  Methodology, chart and limitations
scripts/               Optional chart generator
tests/                 Automated engine and evidence tests
app.py                 Bilingual Streamlit demonstration
.github/workflows/      Offline Windows/Linux CI configuration
```

## Limitations and license

This is a portfolio demonstration, not an ERP, industrial equivalence tool or quotation engine. It cannot guarantee product compatibility or safely authorize purchases. The synthetic catalog does not represent real commercial specifications. Real datasets, human verification and external evaluation are required before production use.

MIT source and synthetic data license; see [LICENSE](LICENSE) and [third-party notes](docs/THIRD_PARTY.md). Model weights are not distributed. Dependencies use bounded ranges, not a fully audited lockfile. CI is configured but its execution status must be verified on GitHub. Model inference was exercised on the project owner's PC; the packaging environment did not run Ollama or the Streamlit UI.

**Version 0.3.0 — portfolio release.** Algorithms are unchanged from the measured v0.3.0 benchmark; the release adds the real evidence and public documentation.
