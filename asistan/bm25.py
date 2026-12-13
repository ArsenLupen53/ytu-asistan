"""Anahtar kelime araması (BM25) ve vektör aramayla birleştirme.

Vektör arama anlamı yakalar ("staj kaç gün" ~ "staj süresi"), ama "MADDE 30",
"BLM1011", "F0" gibi tam eşleşmelerde zayıftır. BM25 tam tersi. İkisini
Reciprocal Rank Fusion (RRF) ile birleştiriyoruz: her yöntemde üst sıralarda
olan parça öne çıkar, puan ölçeklerinin farklı olması sorun olmaz.
"""

from __future__ import annotations

import math
import re
from collections import Counter

# Türkçe soru ve bağlaç kelimeleri: aramaya bir şey katmaz, gürültü yapar.
STOPWORDS = {
    "acaba", "ama", "ancak", "bana", "bazı", "ben", "bir", "biz", "bu", "çok", "da", "de",
    "daha", "diye", "en", "gibi", "hangi", "hem", "için", "ile", "ise", "kaç", "kadar",
    "ki", "mı", "mi", "mu", "mü", "nasıl", "ne", "neden", "nedir", "o", "olan", "olarak",
    "olur", "şu", "ve", "veya", "ya", "yani",
}

# Sayı, harf+rakam kodu (BLM1011, F0, 4.00) ya da kelime
TOKEN_RE = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+\d+[^\W_]*|[^\W\d_]+")

# Türkçe eklemeli bir dil: "stajın", "stajda", "stajlar" aynı kökten. Kelimenin ilk
# 5 harfini almak, Türkçe bilgi erişiminde bilinen basit ve etkili bir köklemedir.
STEM_LEN = 5


def tr_lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


# "MADDE 30", "madde 30'a göre", "30. madde", "30. maddesi" -> hepsi "madde#30"
MADDE_RE = re.compile(r"\bmadde(?:si|nin|ye|de)?\s*[-–:]?\s*(\d+)\b|\b(\d+)\s*\.?\s*madde")


def tokenize(text: str) -> list[str]:
    text = tr_lower(text)
    tokens = [f"madde#{a or b}" for a, b in MADDE_RE.findall(text)]
    for tok in TOKEN_RE.findall(text):
        if tok in STOPWORDS:
            continue
        if tok.isalpha():
            tok = tok[:STEM_LEN]
        else:
            tok = tok.replace(",", ".")  # 2,00 ile 2.00 aynı olsun
        tokens.append(tok)
    return tokens


class BM25:
    def __init__(self, documents: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = [Counter(tokenize(d)) for d in documents]
        self.lengths = [sum(c.values()) for c in self.docs]
        self.avg_len = (sum(self.lengths) / len(self.lengths)) if self.docs else 0.0
        df: Counter = Counter()
        for c in self.docs:
            df.update(c.keys())
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: str) -> list[float]:
        terms = set(tokenize(query))
        out = []
        for counts, length in zip(self.docs, self.lengths):
            s = 0.0
            for t in terms:
                tf = counts.get(t)
                if tf:
                    norm = tf + self.k1 * (1 - self.b + self.b * length / (self.avg_len or 1))
                    s += self.idf[t] * tf * (self.k1 + 1) / norm
            out.append(s)
        return out


def rrf(rankings: list[list[int]], k: int = 60) -> list[tuple[int, float]]:
    """Birden fazla sıralamayı birleştirir. Her listede i. sıradaki öğe 1/(k+i) puan alır."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, idx in enumerate(ranking, 1):
            scores[idx] = scores.get(idx, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda x: -x[1])
