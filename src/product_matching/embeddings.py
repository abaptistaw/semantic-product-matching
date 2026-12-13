"""Local Ollama embedding adapter with validated, content-addressed cache."""
import hashlib
import json
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

DEFAULT_MODEL = "qwen3-embedding:0.6b"
BASE_URL = "http://127.0.0.1:11434"

class EmbeddingError(RuntimeError):
    pass

class OllamaEmbeddings:
    def __init__(self, model=DEFAULT_MODEL, batch_size=32, timeout=180):
        if not 1 <= batch_size <= 128:
            raise ValueError("batch_size must be between 1 and 128")
        if "cloud" in model.lower() or "://" in model:
            raise ValueError("Cloud models are not permitted in this local laboratory")
        self.model, self.batch_size, self.timeout = model, batch_size, timeout

    def _request(self, endpoint, payload=None):
        # Disable proxy discovery; no remote endpoint or cloud fallback.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req = urllib.request.Request(BASE_URL+endpoint,
            data=None if payload is None else json.dumps(payload).encode("utf-8"),
            headers={"Content-Type":"application/json"})
        try:
            with opener.open(req,timeout=self.timeout) as response:
                return json.load(response)
        except (OSError, ValueError, urllib.error.URLError) as e:
            raise EmbeddingError(f"Ollama local API unavailable or invalid: {e}. Start Ollama and verify 'ollama list'.") from e

    def digest(self):
        models = self._request("/api/tags").get("models",[])
        for m in models:
            if self.model in (m.get("name"),m.get("model")) and m.get("digest"):
                return m["digest"]
        raise EmbeddingError(f"Model not installed locally: {self.model}. Use ollama pull {self.model}.")

    def embed(self, texts, progress=None):
        if not texts:
            raise ValueError("No text to embed")
        batches = []
        dim = None
        for offset in range(0,len(texts),self.batch_size):
            part = list(texts[offset:offset+self.batch_size])
            response = self._request("/api/embed", {"model":self.model,"input":part,"truncate":False,"keep_alive":"10m"})
            try:
                arr = np.asarray(response["embeddings"], dtype=np.float32)
                if arr.ndim!=2 or arr.shape[0]!=len(part) or arr.shape[1]<1 or not np.isfinite(arr).all():
                    raise ValueError("unexpected shape or nonfinite values")
                if dim is not None and arr.shape[1]!=dim:
                    raise ValueError("inconsistent vector dimensions")
                dim = arr.shape[1]
                norms = np.linalg.norm(arr,axis=1,keepdims=True)
                if np.any(norms<=0):
                    raise ValueError("zero embedding vector")
                batches.append(arr/norms)
            except (KeyError, TypeError, ValueError) as e:
                raise EmbeddingError(f"Invalid embedding response: {e}") from e
            if progress:
                progress(min(offset+len(part), len(texts)),len(texts))
        return np.concatenate(batches,axis=0)

    def cached_index(self, texts, cache_dir, progress=None):
        digest = self.digest()
        cache_dir = Path(cache_dir)
        cache_dir.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha256(json.dumps([self.model,digest,list(texts)],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
        path = cache_dir/f"{key}.npy"
        if path.exists():
            try:
                arr=np.load(path,allow_pickle=False)
                if arr.ndim==2 and arr.shape[0]==len(texts) and arr.shape[1]>0 and np.isfinite(arr).all() and np.allclose(np.linalg.norm(arr,axis=1),1,atol=1e-3):
                    return arr.astype(np.float32,copy=False),True
            except (ValueError,OSError):
                pass
        arr=self.embed(texts,progress=progress)
        # Atomic replace, so interrupted downloads never create a partial index.
        import tempfile
        import os
        fd,tmp=tempfile.mkstemp(dir=cache_dir,suffix=".npy")
        os.close(fd)
        try:
            np.save(tmp,arr,allow_pickle=False)
            os.replace(tmp,path)
        finally:
            Path(tmp).unlink(missing_ok=True)
        return arr,False
