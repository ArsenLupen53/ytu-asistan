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
    """multilingual-e5 modelini ONNX ile çalıştırır (PyTorch gerekmez).

    Neden ONNX + SentencePiece: ücretsiz sunucularda ~1 GB bellek var. PyTorch ile
    model ~1,1 GB'a çıkıyordu; sıkıştırılmış (int8) ONNX model ve hafif SentencePiece
    tokenizer ile ~400 MB'ta kalıyor. Arama kalitesi ölçümde aynı çıktı.

    e5 modelleri metnin başına 'query: ' / 'passage: ' eklenmesini bekler.
    """

    # Vektörleme yöntemi değişirse bu sürümü artırın; eski indeks kendiliğinden yenilenir.
    VERSION = "onnx-1"
    BATCH = 8
    MAX_TOKENS = 512

    def __init__(self, model_name: str, onnx_file: str = "onnx/model_quantized.onnx"):
        import onnxruntime as ort
        import sentencepiece as spm
        from huggingface_hub import hf_hub_download

        self.name = f"{model_name}/{onnx_file}+{self.VERSION}"
        self.prefixed = "e5" in model_name.lower()
        self.sp = spm.SentencePieceProcessor(
            model_file=hf_hub_download(model_name, "sentencepiece.bpe.model"))
        opts = ort.SessionOptions()
        opts.enable_cpu_mem_arena = False  # bellek havuzu kapalı: tepe kullanım düşük kalsın
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
        self.session = ort.InferenceSession(
            hf_hub_download(model_name, onnx_file), opts, providers=["CPUExecutionProvider"])
        self.input_names = {i.name for i in self.session.get_inputs()}

    def _token_ids(self, text: str) -> list[int]:
        # XLM-RoBERTa kuralı: <s>=0, <pad>=1, </s>=2, <unk>=3; diğer id'ler SentencePiece id + 1
        ids = [i + 1 if i != 0 else 3 for i in self.sp.encode(text)][: self.MAX_TOKENS - 2]
        return [0] + ids + [2]

    def _encode(self, texts: list[str]) -> np.ndarray:
        # Sadece arama için Türkçe küçük harfe çevriliyor (İ→i, I→ı); modele giden metin
        # orijinal kalıyor. 'DERSLERİNİN BAŞLANGICI' gibi büyük harfli satırlar böyle bulunuyor.
        out = []
        for start in range(0, len(texts), self.BATCH):
            batch = [self._token_ids(tr_lower(t)) for t in texts[start:start + self.BATCH]]
            width = max(len(b) for b in batch)
            ids = np.ones((len(batch), width), dtype=np.int64)  # 1 = <pad>
            mask = np.zeros((len(batch), width), dtype=np.int64)
            for row, b in enumerate(batch):
                ids[row, : len(b)] = b
                mask[row, : len(b)] = 1
            feed = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self.input_names:
                feed["token_type_ids"] = np.zeros_like(ids)
            hidden = self.session.run(None, feed)[0]
            # Ortalama havuzlama (mean pooling) ve birim uzunluğa normalleştirme
            vec = (hidden * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
            out.append(vec / np.linalg.norm(vec, axis=1, keepdims=True))
        return np.vstack(out).astype(np.float32) if out else np.zeros((0, 0), np.float32)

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
