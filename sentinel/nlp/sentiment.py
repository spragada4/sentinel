"""FinBERT sentiment: score in [-1, 1] = P(positive) - P(negative).
First run downloads ~440MB."""
import re
from functools import lru_cache


@lru_cache(maxsize=1)
def _pipe():
    from transformers import pipeline
    return pipeline("text-classification", model="ProsusAI/finbert", top_k=None)


def score_texts(texts: list[str]) -> list[float]:
    if not texts:
        return []
    out = _pipe()(texts, batch_size=16, truncation=True, max_length=512)
    res = []
    for o in out:
        d = {x["label"].lower(): x["score"] for x in o}
        res.append(d.get("positive", 0) - d.get("negative", 0))
    return res


def chunks(text: str, words: int = 200) -> list[str]:
    toks = re.split(r"\s+", text.strip())
    return [" ".join(toks[i:i + words]) for i in range(0, len(toks), words)]


def score_long(text: str) -> float:
    s = score_texts(chunks(text))
    return sum(s) / len(s) if s else 0.0