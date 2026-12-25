"""Local sentence embeddings for menu ranking. No chat text leaves this server."""
import hashlib
from functools import lru_cache
import logging
import re
import os
from pathlib import Path
from urllib.request import urlopen

MODEL = "all-MiniLM-L6-v2"
BASE = ("https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/"
        "1110a243fdf4706b3f48f1d95db1a4f5529b4d41/")
FILES = {
    "tokenizer.json": ("tokenizer.json", "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"),
    "model.onnx": ("onnx/model_quint8_avx2.onnx", "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21"),
}
CACHE = Path(__file__).resolve().parents[1] / ".local" / "minilm"
ranker = None


def download():
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, (source, digest) in FILES.items():
        target = CACHE / name
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == digest:
            continue
        with urlopen(BASE + source, timeout=25) as response:
            data = response.read(25_000_000)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Unexpected model file")
        temp = target.with_suffix(f".{os.getpid()}.tmp")
        temp.write_bytes(data)
        temp.replace(target)


def matches_preferences(message, name):
    """Filter explicit flavors and portion sizes even if neural ranking is offline."""
    terms = re.findall(r"\b(?:large|regular|special|combo)\b", message)
    if re.search(r"\bdesserts?\b", message):
        terms += re.findall(r"\b(?:mango|chocolate|vanilla|strawberry|pistachio|coconut|coffee|banana|rose|almond|caramel|lemon)\b", message)
    for term in terms:
        excluded = re.search(r"\b(?:without|no|avoid|not)\s+" + term + r"\b", message)
        if (term in name.casefold()) == bool(excluded):
            return False
    return True


class Ranker:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        download()
        self.tokenizer = Tokenizer.from_file(str(CACHE / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=64)
        self.tokenizer.enable_padding()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        opts.inter_op_num_threads = 1
        opts.enable_cpu_mem_arena = False
        self.session = ort.InferenceSession(str(CACHE / "model.onnx"), opts, providers=["CPUExecutionProvider"])

    def encode(self, texts):
        import numpy as np
        rows = self.tokenizer.encode_batch(texts)
        inputs = {key: np.asarray([getattr(row, attr) for row in rows], dtype=np.int64)
                  for key, attr in (("input_ids", "ids"), ("attention_mask", "attention_mask"),
                                    ("token_type_ids", "type_ids"))}
        hidden = self.session.run(None, inputs)[0]
        summed = (hidden * inputs["attention_mask"][:, :, None]).sum(axis=1)
        return summed / np.maximum(np.linalg.norm(summed, axis=1, keepdims=True), 1e-9)

    @lru_cache(maxsize=96)
    def menu_vectors(self, names):
        # Cache catalog embeddings only. Never cache a customer's request.
        return self.encode(list(names))

    def similarities(self, message, names):
        query = self.encode([message])[0]
        scores = []
        for start in range(0, len(names), 8):
            scores.extend(self.menu_vectors(tuple(names[start:start + 8])) @ query)
        return scores

    def shortlist(self, message, names):
        bases = [n.partition(" (")[0] for n in names]
        scores = self.similarities(message, bases)
        return [names[i] for i in sorted(range(len(names)), key=scores.__getitem__, reverse=True)[:5]]

    def choose(self, message, venues):
        # Deduplicate equivalent options, retaining the first (fastest) offer.
        choices = {}
        for venue in venues:
            for dish in venue["matching_dishes"]:
                choices.setdefault(dish["name"], dish)
        names = [n for n in choices if matches_preferences(message, n)][:64]
        if not names:
            return None, 0
        scores = self.similarities(message, names)
        best = max(range(len(scores)), key=scores.__getitem__)
        return choices[names[best]], len(names)


def initialize():
    global ranker
    enabled = os.getenv("SEMANTIC_SEARCH", "1" if os.getenv("RENDER_EXTERNAL_URL") else "0")
    if enabled == "1":
        try:
            ranker = Ranker()
        except Exception:
            logging.exception("MiniLM unavailable. Keeping rule-based menu search.")


if __name__ == "__main__":
    Ranker()
    print("Verified", MODEL)
