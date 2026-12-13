"""docs/ klasöründeki belgelerden arama indeksini oluşturur ve bir soruyla dener.

Kullanım:
    python build_index.py                       # indeksi oluştur
    python build_index.py --ara "staj kaç gün"  # Gemini'ye sormadan, bulunan parçaları göster
"""

import argparse

from asistan import config
from asistan.index import E5Embedder, load_or_build
from asistan.loader import list_unsupported


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ara", help="Bu soruya en yakın parçaları göster")
    parser.add_argument("--yeniden", action="store_true", help="Değişiklik olmasa da baştan oluştur")
    args = parser.parse_args()

    embedder = E5Embedder(config.EMBED_MODEL)
    index, rebuilt = load_or_build(
        config.DOCS_DIR, config.INDEX_DIR, embedder, config.CHUNK_SIZE, config.CHUNK_OVERLAP,
        force=args.yeniden,
    )
    docs = index.meta["documents"]
    print(f"{'Oluşturuldu' if rebuilt else 'Zaten güncel'}: {len(docs)} belge, {len(index)} parça")
    for d in docs:
        n = sum(1 for c in index.chunks if c.source == d)
        print(f"  - {d}: {n} parça" + ("  ⚠️ metin çıkmadı (taranmış PDF olabilir)" if n == 0 else ""))
    for p in list_unsupported(config.DOCS_DIR):
        print(f"  ⚠️ okunamadı, atlandı: {p.relative_to(config.DOCS_DIR)}"
              + ("  (eski Word: Word'de açıp .docx olarak kaydedin)" if p.suffix.lower() == ".doc" else ""))

    if args.ara:
        print(f"\n'{args.ara}' için en yakın parçalar:")
        for hit in index.hybrid_search(args.ara, embedder.embed_query(args.ara), config.TOP_K):
            preview = " ".join(hit.chunk.text.split())[:160]
            print(f"\n  [{hit.score:.4f}] {hit.chunk.label()}\n  {preview}…")


if __name__ == "__main__":
    main()
