"""Ayarlar. Hepsi ortam değişkeniyle (environment variable) değiştirilebilir."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Belgelerin durduğu klasör (PDF, TXT, MD)
DOCS_DIR = Path(os.getenv("DOCS_DIR", ROOT / "docs"))

# Hazırlanan arama indeksinin kaydedildiği klasör
INDEX_DIR = Path(os.getenv("INDEX_DIR", ROOT / "index"))

# Embedding modeli: yerelde çalışır, ücretsizdir, API kotası harcamaz.
# Türkçe dahil 100'den fazla dili destekler.
EMBED_MODEL = os.getenv("EMBED_MODEL", "intfloat/multilingual-e5-small")

# Cevabı yazan Gemini modeli. "gemini-flash-latest" her zaman en güncel
# Flash modelini gösteren bir takma addır; ücretsiz katmanda kullanılabilir.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest")

# Parçalama ayarları (karakter cinsinden)
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "200"))

# Her soruda modele gönderilecek en alakalı parça sayısı
TOP_K = int(os.getenv("TOP_K", "6"))

# Sohbet geçmişinden modele gönderilecek en fazla mesaj sayısı
HISTORY_TURNS = int(os.getenv("HISTORY_TURNS", "6"))


def gemini_api_key() -> str | None:
    return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
