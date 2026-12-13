"""Ayarlar. Hepsi ortam değişkeniyle (environment variable) değiştirilebilir."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env_file(path: Path) -> None:
    """Proje klasöründeki .env dosyasını okur (ANAHTAR=değer satırları).
    Gerçek ortam değişkenleri varsa onlar geçerli kalır. .env git'e gönderilmez."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().removeprefix("export ").strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


load_env_file(ROOT / ".env")

# Belgelerin durduğu klasör (PDF, TXT, MD)
DOCS_DIR = Path(os.getenv("DOCS_DIR", ROOT / "docs"))

# Hazırlanan arama indeksinin kaydedildiği klasör
INDEX_DIR = Path(os.getenv("INDEX_DIR", ROOT / "index"))

# Embedding modeli: intfloat/multilingual-e5-small'ın ONNX sürümü. Bilgisayarda çalışır,
# ücretsizdir, API kotası harcamaz, Türkçe dahil 100'den fazla dili destekler.
# Daha iyi arama için "Xenova/multilingual-e5-base" (daha yavaş, daha çok bellek).
EMBED_MODEL = os.getenv("EMBED_MODEL", "Xenova/multilingual-e5-small")

# Cevabı yazan Gemini modelleri, virgülle ayrılmış öncelik sırası. İlki kaldırılmışsa
# (404) ya da kotası dolmuşsa (429) sıradakine geçilir. Lite modelin kotası ayrı olduğu
# için ücretsiz katmanda yedek olarak işe yarar. Güncel liste: ai.google.dev/gemini-api/docs/models
GEMINI_MODELS = [
    m.strip()
    for m in os.getenv("GEMINI_MODEL", "gemini-3.5-flash,gemini-3.5-flash-lite").split(",")
    if m.strip()
]

# Parçalama ayarları (karakter cinsinden)
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "200"))

# Her soruda modele gönderilecek en alakalı parça sayısı
TOP_K = int(os.getenv("TOP_K", "6"))

# Yemekhane menüsü: kaç günlük menü gösterilsin, siteden kaç dakikada bir yenilensin.
# MENU_AKTIF=0 yaparsanız menü hiç çekilmez.
MENU_AKTIF = os.getenv("MENU_AKTIF", "1") != "0"
MENU_GUN = int(os.getenv("MENU_GUN", "7"))
MENU_YENILEME_DK = float(os.getenv("MENU_YENILEME_DK", "180"))

# Sohbet geçmişinden modele gönderilecek en fazla mesaj sayısı
HISTORY_TURNS = int(os.getenv("HISTORY_TURNS", "6"))


def gemini_api_key() -> str | None:
    return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
