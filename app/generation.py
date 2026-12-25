"""Generate menu questions locally. Only eligible names can enter the decoder grammar."""
import hashlib
import logging
import os
from pathlib import Path
import re
from threading import Lock
from urllib.request import urlopen

from . import semantic

MODEL = "flan-t5-small"
BASE = "https://huggingface.co/Xenova/flan-t5-small/resolve/311454e83bc784267fd7eef5940ee854144abbec/"
CACHE = Path(__file__).resolve().parents[1] / ".local" / "flan"
FILES = {
    "tokenizer.json": "d7af4599a1914d04aaf44839418757f40ccca4c78033edeba369484978378335",
    "onnx/encoder_model_quantized.onnx": "968ce399b8dcdfd4c36833db51e9f78f327f7272ee9e2777fc2b3c8693208e90",
    "onnx/decoder_model_quantized.onnx": "7f090cbd1281a9c896a070b424ceb18df45da6e78d16895a14c72387708db216",
}
generator = None
busy = Lock()


def weights(source):
    CACHE.mkdir(parents=True, exist_ok=True)
    target = CACHE / Path(source).name
    digest = FILES[source]
    if target.exists():
        with target.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() == digest:
                return target
    temp = target.with_suffix(f".{os.getpid()}.part")
    try:
        with urlopen(BASE + source, timeout=60) as response, temp.open("wb") as output:
            while chunk := response.read(262144):
                if output.tell() + len(chunk) > 61000000:
                    raise ValueError("Oversized model")
                output.write(chunk)
        with temp.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != digest:
                raise ValueError("Model checksum mismatch")
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
    return target


class Generator:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        self.tokenizer = Tokenizer.from_file(str(weights("tokenizer.json")))
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = opts.inter_op_num_threads = 1
        opts.enable_cpu_mem_arena = False
        opts.enable_mem_pattern = False
        opts.add_session_config_entry("session.disable_prepacking", "1")
        self.encoder, self.decoder = [
            ort.InferenceSession(str(weights(path)), opts, providers=["CPUExecutionProvider"])
            for path in FILES if path.endswith(".onnx")
        ]

    def generate(self, request, names, slot):
        """Greedy constrained decoding. Skip forward passes for forced tokens."""
        import numpy as np
        prompt = (f"Ask which food the customer prefers for {slot}. Choose two options from "
                  f"{', '.join(names)}. Customer: {request[:140]} Question:")
        ids = self.tokenizer.encode(prompt).ids[:192]
        mask = np.ones((1, len(ids)), dtype=np.int64)
        hidden = self.encoder.run(None, {"input_ids": np.array([ids], dtype=np.int64),
                                         "attention_mask": mask})[0]
        candidates = {}
        for left in names:
            for right in names:
                if left == right:
                    continue
                for start in ("Would you prefer", "Would you like", "How about", "Do you want"):
                    question = f"{start} {left} or {right}?"
                    candidates[tuple(self.tokenizer.encode(question).ids)] = (question, left, right)
        prefix = ()
        passes = 0
        while len(candidates) > 1:
            allowed = {seq[len(prefix)] for seq in candidates}
            if len(allowed) > 1:
                scores = self.decoder.run(["logits"], {
                    "input_ids": np.array([[0, *prefix]], dtype=np.int64),
                    "encoder_hidden_states": hidden, "encoder_attention_mask": mask,
                })[0][0, -1]
                token = max(sorted(allowed), key=lambda t: scores[t])
                passes += 1
            else:
                token = next(iter(allowed))
            prefix += (token,)
            candidates = {seq: value for seq, value in candidates.items() if seq[:len(prefix)] == prefix}
        seq, (text, first, second) = next(iter(candidates.items()))
        return dict(text=text, options=[first, second], model=MODEL, input_tokens=len(ids),
                    output_tokens=len(seq), decoder_steps=passes)


def unique_names(dishes):
    choices = {}
    for name in dishes:
        if not re.fullmatch(r"[A-Za-z][A-Za-z '&()-]{1,49}", name):
            continue
        key = name.partition(" (")[0].casefold()
        choices.setdefault(key, name)
        if len(choices) == 64:
            break
    return list(choices.values())


def suggest(message, names, slot, previous=()):
    choices = unique_names(names)
    # Skip both prior dish families when there are at least two other choices.
    seen = {name.partition(" (")[0].casefold() for name in previous}
    fresh = [name for name in choices if name.partition(" (")[0].casefold() not in seen]
    if len(fresh) >= 2 and not re.search(r"\b(?:same|again|repeat|make it)\b", message, re.I):
        choices = fresh
    if generator is None or len(choices) < 2 or not busy.acquire(blocking=False):
        return None
    try:
        ranked = 0
        if semantic.ranker is not None and len(choices) > 5:
            ranked = len(choices)
            choices = semantic.ranker.shortlist(message, choices)
        result = generator.generate(message, choices[:8], slot)
        result["shortlist_candidates"] = ranked
        return result
    except Exception:
        logging.exception("Menu question generation failed")
        return None
    finally:
        busy.release()


def initialize():
    global generator
    if os.getenv("LOCAL_GENERATION", "1" if os.getenv("RENDER_EXTERNAL_URL") else "0") == "1":
        try:
            generator = Generator()
        except Exception:
            logging.exception("Generator unavailable. Using menu rules.")


if __name__ == "__main__":
    print(Generator().generate("a warm drink", ["Masala Dosa", "Tea", "Coffee", "Paneer Tikka"], "breakfast"))
