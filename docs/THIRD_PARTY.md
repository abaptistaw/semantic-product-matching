# Third-party dependencies

The demonstration source is MIT. No model weights or third-party packages
are distributed in this archive. The direct runtime dependencies are:

| Component | License stated by upstream | Purpose |
|---|---|---|
| NumPy | BSD-3-Clause | Vector and lexical calculations |
| Streamlit (optional UI) | Apache-2.0 | Local demonstration |
| Ollama | MIT (application source) | External locally installed inference runtime |
| Qwen3-Embedding-0.6B | Apache-2.0 (original weights) | Optional local embedding inference |

Sources for verification:
- https://numpy.org/doc/stable/license.html
- https://github.com/streamlit/streamlit/blob/develop/LICENSE
- https://docs.streamlit.io/get-started/installation/command-line
- https://github.com/ollama/ollama
- https://docs.ollama.com/api/embed
- https://huggingface.co/Qwen/Qwen3-Embedding-0.6B
- https://ollama.com/library/qwen3-embedding:0.6b

No paid APIs are required. Local computation uses hardware/electricity.
The project uses version ranges supporting Python 3.13, not an externally
verified production lockfile. The Windows installer records concrete versions.
Transitive dependencies and the exact Ollama model artifact/license must be
reviewed before commercial distribution. No full dependency security audit
or production compliance claim is made.
