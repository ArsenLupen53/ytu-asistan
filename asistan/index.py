"""Parçaları vektöre çevirir, diske kaydeder ve soruya en yakın parçaları bulur.

Vektör veritabanı yerine numpy kullanıyoruz: birkaç bin parçaya kadar
hem yeterince hızlı hem de kurulum gerektirmiyor.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from .bm25 import BM25, rrf, tr_lower
from .loader import Chunk, fingerprint, list_documents, load_chunks


class Embedder(Protocol):
    name: str

    def embed_passages(self, texts: list[str]) -> np.ndarray: ...
    def embed_query(self, text: str) -> np.ndarray: ...


class E5Embedder:
    """intfloat/multilingual-e5 ailesi için. Bu modeller metnin başına
    'query: ' / 'passage: ' eklenmesini bekler."""

    # Vektörleme yöntemi değişirse bu sürümü artırın; eski indeks kendiliğinden yenilenir.
    VERSION = "trlower-1"

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer

        self.name = f"{model_name}+{self.VERSION}"
        self.model = SentenceTransformer(model_name)
        self.prefixed = "e5" in model_name.lower()

    def _encode(self, texts: list[str]) -> np.ndarray:
        # Sadece arama için Türkçe küçük harfe çevriliyor (İ→i, I→ı); modele giden metin
        # orijinal kalıyor. 'DERSLERİNİN BAŞLANGICI' gibi büyük harfli satırlar böyle bulunuyor.
        return self.model.encode(
            [tr_lower(t) for t in texts], batch_size=32, normalize_embeddings=True,
            show_progress_bar=len(texts) > 64,
        ).astype(np.float32)

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        if self.prefixed:
            texts = [f"passage: {t}" for t in texts]
        return self._encode(texts)

    def embed_query(self, text: str) -> np.ndarray:
        return self._encode([f"query: {text}" if self.prefixed else text])[0]


@dataclass
class Hit:
    chunk: Chunk
    score: float


class Index:
    def __init__(self, chunks: list[Chunk], vectors: np.ndarray, meta: dict):
        self.chunks = chunks
        self.vectors = vectors
        self.meta = meta
        self._bm25: BM25 | None = None

    @property
    def bm25(self) -> BM25:
        # Diske kaydetmeye gerek yok: birkaç bin parça için saniyenin altında kuruluyor.
        if self._bm25 is None:
            self._bm25 = BM25([c.text for c in self.chunks])
        return self._bm25

    def __len__(self) -> int:
        return len(self.chunks)

    def search(self, query_vec: np.ndarray, k: int) -> list[Hit]:
        if not self.chunks:
            return []
        scores = self.vectors @ query_vec
        top = np.argsort(-scores)[:k]
        return [Hit(self.chunks[i], float(scores[i])) for i in top]

    def hybrid_search(self, query: str, query_vec: np.ndarray, k: int, pool: int = 50) -> list[Hit]:
        """Vektör arama + BM25, RRF ile birleştirilmiş. Skor RRF puanıdır."""
        if not self.chunks:
            return []
        vec_rank = list(np.argsort(-(self.vectors @ query_vec))[:pool])
        kw_scores = self.bm25.scores(query)
        kw_rank = [i for i in sorted(range(len(kw_scores)), key=lambda i: -kw_scores[i])[:pool]
                   if kw_scores[i] > 0]
        return [Hit(self.chunks[i], s) for i, s in rrf([vec_rank, kw_rank])[:k]]

    # --- kaydet / yükle ---

    def save(self, index_dir: Path) -> None:
        index_dir.mkdir(parents=True, exist_ok=True)
        np.save(index_dir / "vectors.npy", self.vectors)
        (index_dir / "chunks.json").write_text(
            json.dumps([c.to_dict() for c in self.chunks], ensure_ascii=False), encoding="utf-8"
        )
        (index_dir / "meta.json").write_text(json.dumps(self.meta, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, index_dir: Path) -> "Index | None":
        try:
            meta = json.loads((index_dir / "meta.json").read_text(encoding="utf-8"))
            raw = json.loads((index_dir / "chunks.json").read_text(encoding="utf-8"))
            vectors = np.load(index_dir / "vectors.npy")
        except (FileNotFoundError, json.JSONDecodeError, ValueError):
            return None
        return cls([Chunk(**c) for c in raw], vectors, meta)


def build_index(docs_dir: Path, embedder: Embedder, size: int, overlap: int) -> Index:
    docs = list_documents(docs_dir)
    chunks = load_chunks(docs_dir, size, overlap)
    if chunks:
        vectors = embedder.embed_passages([c.text for c in chunks])
    else:
        vectors = np.zeros((0, 0), dtype=np.float32)
    meta = {
        "embed_model": embedder.name,
        "fingerprint": fingerprint(docs),
        "chunk_size": size,
        "chunk_overlap": overlap,
        "documents": [str(p.relative_to(docs_dir)) for p in docs],
    }
    return Index(chunks, vectors, meta)


def load_or_build(
    docs_dir: Path, index_dir: Path, embedder: Embedder, size: int, overlap: int, force: bool = False
) -> tuple[Index, bool]:
    """Kayıtlı indeks güncelse onu kullanır, değilse yeniden oluşturur.
    (indeks, yeniden_olusturuldu_mu) döndürür."""
    if not force:
        existing = Index.load(index_dir)
        if existing is not None and existing.meta == {
            **existing.meta,
            "embed_model": embedder.name,
            "fingerprint": fingerprint(list_documents(docs_dir)),
            "chunk_size": size,
            "chunk_overlap": overlap,
        }:
            return existing, False
    index = build_index(docs_dir, embedder, size, overlap)
    index.save(index_dir)
    return index, True
