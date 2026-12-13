"""Soruyu alır, ilgili parçaları bulur, Gemini'ye kaynaklarıyla birlikte sorar."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Callable

from . import config
from .canli import LiveSource, now, tarih_yazi
from .index import Embedder, Hit, Index

SYSTEM_PROMPT = """\
Sen Yıldız Teknik Üniversitesi öğrencilerine yardım eden bir asistansın.
Soruları YALNIZCA sana verilen belge parçalarına dayanarak cevapla.

Kurallar:
- Her bilginin arkasına hangi parçadan geldiğini köşeli parantezle yaz: [1], [2] gibi.
- Belgelerde cevap yoksa bunu açıkça söyle: "Bu konuda elimdeki belgelerde bilgi bulamadım."
  Tahmin yürütme, belgelerde olmayan bilgi uydurma.
- Tarih, süre, kredi, not gibi sayıları belgede yazdığı gibi aktar.
- Kısa ve net cevap ver. Gerekirse madde işareti kullan.
- Öğrenci hangi dilde sorduysa o dilde cevap ver (genelde Türkçe).
- Belgeler değişmiş olabileceği için önemli konularda öğrenciye ilgili birimden teyit etmesini öner.
- "Bugün", "yarın", "bu hafta" gibi ifadeleri sana verilen bugünün tarihine göre yorumla.
- Kaynağında "güncel" yazan parçalar (ör. yemek menüsü) siteden az önce çekilmiştir; bu
  konularda onları esas al.
"""

NO_DOCS = (
    "Henüz hiç belge yüklenmemiş. `docs/` klasörüne yönetmelik, akademik takvim gibi "
    "PDF dosyalarını koyup uygulamayı yeniden başlatın."
)
NO_KEY = (
    "Gemini API anahtarı bulunamadı. Uygulamayı yayınlayan kişi anahtarı eklemeli: "
    "Streamlit Cloud'da **Manage app → ⋮ → Settings → Secrets** bölümüne "
    '`GEMINI_API_KEY = "anahtar"` yazıp kaydetmeli (tırnaklar dahil). '
    "Bilgisayarda çalıştırıyorsanız `.env` dosyasına `GEMINI_API_KEY=anahtar` yazın."
)
QUOTA = (
    "Şu an ücretsiz kullanım limitine ulaşıldı. Lütfen birkaç dakika sonra tekrar deneyin; "
    "günlük limit dolduysa yarın tekrar çalışacak."
)
BAD_KEY = (
    "Gemini API anahtarı geçersiz ya da silinmiş. Uygulamayı yayınlayan kişi "
    "https://aistudio.google.com/apikey adresinden anahtarı kontrol edip Streamlit Cloud'da "
    "**Settings → Secrets** bölümünde güncellemeli."
)
ERROR = "Bir hata oluştu, lütfen tekrar deneyin. (Ayrıntı: {})"


def is_bad_key(error: Exception) -> bool:
    """Google'ın 'anahtar geçersiz / yetkisiz' hatalarını tanır."""
    code = getattr(error, "code", None)
    text = str(error)
    return code in (401, 403) or "API_KEY_INVALID" in text or "API key not valid" in text

# Generator: (sistem_talimatı, içerik) -> cevap metni. Testlerde sahte bir tane veriliyor.
Generator = Callable[[str, str], str]


class QuotaExceeded(Exception):
    pass


def gemini_generator(api_key: str, models: list[str]) -> Generator:
    from google import genai
    from google.genai import errors, types

    client = genai.Client(api_key=api_key)

    def call(model: str, system: str, contents: str) -> str:
        resp = client.models.generate_content(
            model=model,
            contents=contents,
            config=types.GenerateContentConfig(system_instruction=system, temperature=0.2),
        )
        return resp.text or ""

    return with_fallback(models, call, errors.APIError)


def with_fallback(models: list[str], call, api_error=Exception) -> Generator:
    """Modelleri sırayla dener: model yoksa (404), kotası dolduysa (429) ya da Google
    tarafında geçici bir sorun varsa (5xx, ör. 503 aşırı yük) sıradakine geçer."""

    def generate(system: str, contents: str) -> str:
        quota_hit = False
        last_error: Exception | None = None
        for model in models:
            try:
                return call(model, system, contents)
            except api_error as e:
                code = getattr(e, "code", None)
                if code == 429:
                    quota_hit = True
                elif not (code == 404 or (isinstance(code, int) and code >= 500)):
                    raise
                print(f"Gemini modeli '{model}' kullanılamadı ({code}), sıradakine geçiliyor.")
                last_error = e
        if quota_hit:
            raise QuotaExceeded()
        raise last_error or RuntimeError("Hiç Gemini modeli tanımlı değil (GEMINI_MODEL).")

    return generate


def format_context(hits: list[Hit]) -> str:
    return "\n\n".join(
        f"[{i}] (Kaynak: {h.chunk.label()})\n{h.chunk.text}" for i, h in enumerate(hits, 1)
    )


def format_history(history: list[dict], max_messages: int) -> str:
    lines = []
    for msg in history[-max_messages:]:
        text = message_text(msg.get("content"))
        if not text:
            continue
        # Önceki cevapların altındaki kaynak listesini modele tekrar gönderme
        text = text.split("\n\n**Kaynaklar:**")[0]
        who = "Öğrenci" if msg.get("role") == "user" else "Asistan"
        lines.append(f"{who}: {text}")
    return "\n".join(lines)


def message_text(content) -> str:
    """Gradio mesaj içeriği string ya da içerik blokları listesi olabilir."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(
            c.get("text", "") if isinstance(c, dict) else str(c) for c in content
        ).strip()
    if isinstance(content, dict):
        return content.get("text", "")
    return ""


def build_prompt(question: str, hits: list[Hit], history: list[dict], when: datetime | None = None) -> str:
    when = when or now()
    parts = [f"Bugünün tarihi: {tarih_yazi(when.date())}, saat {when:%H:%M} (İstanbul)"]
    past = format_history(history, config.HISTORY_TURNS)
    if past:
        parts.append(f"Önceki konuşma:\n{past}")
    parts.append(f"Belge parçaları:\n{format_context(hits)}")
    parts.append(f"Soru: {question}")
    return "\n\n---\n\n".join(parts)


def cited_sources(answer: str, hits: list[Hit]) -> list[str]:
    """Cevapta geçen [n] numaralarına karşılık gelen kaynakları, tekrarsız döndürür."""
    seen: list[str] = []
    for n in re.findall(r"\[(\d+)\]", answer):
        i = int(n) - 1
        if 0 <= i < len(hits):
            label = hits[i].chunk.label()
            if label not in seen:
                seen.append(label)
    return seen


def search_query(question: str, history: list[dict]) -> str:
    """'Peki ya yaz okulunda?' gibi kısa takip sorularında son soruyu da aramaya ekle."""
    if len(question.split()) > 6:
        return question
    for msg in reversed(history):
        if msg.get("role") == "user":
            prev = message_text(msg.get("content"))
            if prev:
                return f"{prev} {question}"
    return question


class Assistant:
    def __init__(self, index: Index, embedder: Embedder, generate: Generator | None, top_k: int,
                 live_sources: list[LiveSource] | None = None, clock: Callable[[], datetime] = now):
        self.index = index
        self.embedder = embedder
        self.generate = generate
        self.top_k = top_k
        self.live_sources = live_sources or []
        self.clock = clock

    def answer(self, question: str, history: list[dict] | None = None) -> str:
        history = history or []
        question = question.strip()
        if not question:
            return "Bir soru yazın."
        if len(self.index) == 0:
            return NO_DOCS
        if self.generate is None:
            return NO_KEY

        when = self.clock()
        query = search_query(question, history)
        hits = self.index.hybrid_search(query, self.embedder.embed_query(query), self.top_k)
        # Soru canlı bir kaynakla ilgiliyse (ör. yemek menüsü) güncel halini en başa ekle
        live = [Hit(src.chunk(when.date()), 1.0) for src in self.live_sources if src.matches(query)]
        hits = live + hits
        prompt = build_prompt(question, hits, history, when)

        try:
            answer = self.generate(SYSTEM_PROMPT, prompt).strip()
        except QuotaExceeded:
            return QUOTA
        except Exception as e:  # ağ hatası vb. — kullanıcıya göster, uygulama çökmesin
            return BAD_KEY if is_bad_key(e) else ERROR.format(type(e).__name__)

        sources = cited_sources(answer, hits)
        if sources:
            answer += "\n\n**Kaynaklar:**\n" + "\n".join(
                f"{i}. {s}" for i, s in enumerate(sources, 1)
            )
        return answer
