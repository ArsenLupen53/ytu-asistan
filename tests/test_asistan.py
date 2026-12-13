"""Hızlı testler: gerçek model indirmez, Gemini'ye istek atmaz.

Çalıştırmak için:  python -m pytest
"""

import hashlib
import re

import numpy as np
import pytest

from asistan import rag
from asistan.index import Index, build_index, load_or_build
from asistan.loader import Chunk, load_chunks, split_text


class FakeEmbedder:
    """Kelime torbası: aynı kelimeleri içeren metinler birbirine yakın çıkar."""

    name = "fake"
    dim = 256

    def _vec(self, text: str) -> np.ndarray:
        v = np.zeros(self.dim, dtype=np.float32)
        for w in re.findall(r"\w+", text.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % self.dim] += 1
        n = np.linalg.norm(v)
        return v / n if n else v

    def embed_passages(self, texts):
        return np.stack([self._vec(t) for t in texts])

    def embed_query(self, text):
        return self._vec(text)


def make_pdf(pages: list[str]) -> bytes:
    """Metin içeren en basit PDF'i elle üretir (ASCII metin)."""
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for text in pages:
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
        objs.append(f"<< /Length {len(stream)} >>\nstream\n{stream.decode()}\nendstream")
        content_id = len(objs)
        objs.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>"
        )
        kids.append(f"{len(objs)} 0 R")
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"

    out = b"%PDF-1.4\n"
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{body}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


@pytest.fixture
def docs(tmp_path):
    d = tmp_path / "docs"
    d.mkdir()
    (d / "staj.md").write_text(
        "# Staj\n\nZorunlu staj süresi toplam 40 iş günüdür ve iki ayrı dönemde yapılabilir.",
        encoding="utf-8",
    )
    (d / "takvim.pdf").write_bytes(
        make_pdf([
            "Akademik takvim kapak sayfasi ve genel aciklamalar burada yer alir.",
            "Ders birakma icin son gun 14 Kasim tarihidir, sonrasinda ders birakilamaz.",
        ])
    )
    (d / "not.txt").write_text("Mezuniyet için genel not ortalaması en az 2.00 olmalıdır.", encoding="utf-8")
    (d / "resim.png").write_bytes(b"\x89PNG")  # desteklenmeyen dosya, atlanmalı
    return d


# --- parçalama ---

def test_split_short_text_is_single_chunk():
    assert split_text("kısa metin", 100, 20) == ["kısa metin"]
    assert split_text("", 100, 20) == []


def test_split_long_text_respects_size_and_keeps_all_words():
    sentences = [f"Bu {i}. cümledir ve biraz uzunca bir açıklama içerir." for i in range(60)]
    text = " ".join(sentences[:30]) + "\n\n" + " ".join(sentences[30:])
    chunks = split_text(text, 300, 60)
    assert len(chunks) > 3
    assert all(len(c) <= 300 for c in chunks)
    # Örtüşme: bir parçanın sonu bir sonrakinin başında tekrar etmeli
    assert any(chunks[i][-30:] in chunks[i + 1] for i in range(len(chunks) - 1))
    joined = " ".join(chunks)
    for i in range(60):
        assert f"{i}. cümledir" in joined


def test_split_breaks_very_long_sentence():
    chunks = split_text("a" * 2500, 1000, 200)
    assert all(len(c) <= 1000 for c in chunks)
    assert len(chunks) >= 3


def test_load_chunks_reads_all_types_with_pages(docs):
    chunks = load_chunks(docs, 1000, 200)
    by_source = {}
    for c in chunks:
        by_source.setdefault(c.source, []).append(c)
    assert set(by_source) == {"staj.md", "takvim.pdf", "not.txt"}
    assert [c.page for c in by_source["takvim.pdf"]] == [1, 2]
    assert "14 Kasim" in by_source["takvim.pdf"][1].text
    assert by_source["staj.md"][0].page is None
    assert by_source["takvim.pdf"][1].label() == "takvim.pdf, s. 2"


def test_reads_docx_with_tables_and_xlsx_with_dates(tmp_path):
    from datetime import datetime

    from docx import Document
    from openpyxl import Workbook

    d = tmp_path / "docs"
    d.mkdir()

    doc = Document()
    doc.add_paragraph("MADDE 7 – Bütünleme sınavı yarıyıl sonunda yapılır.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Harf notu", "Katsayı"
    table.cell(1, 0).text, table.cell(1, 1).text = "AA", "4,00"
    doc.add_paragraph("MADDE 8 – Tablodan sonraki paragraf.")
    doc.save(d / "yonerge.docx")

    wb = Workbook()
    ws = wb.active
    ws.title = "Lisans"
    ws.append(["Güz yarıyılı derslerin başlaması", datetime(2026, 9, 21), "#REF!"])
    ws.append([None, None, None])
    ws.append(["Güz yarıyılı final sınavları", "04-15 Ocak 2027"])
    wb.create_sheet("Boş")
    eski = wb.create_sheet("2021 eski")
    eski.append(["Güz yarıyılı derslerin başlaması", datetime(2021, 10, 4)])
    eski.sheet_state = "hidden"
    wb.save(d / "takvim.xlsx")

    (d / "eski.doc").write_bytes(b"\xd0\xcf\x11\xe0")
    (d / "~$yonerge.docx").write_bytes(b"kilit")  # Word'ün geçici kilit dosyası

    from asistan.loader import list_unsupported

    chunks = {c.source: c for c in load_chunks(d, 1000, 200)}
    assert set(chunks) == {"yonerge.docx", "takvim.xlsx"}
    text = chunks["yonerge.docx"].text
    assert "Harf notu | Katsayı" in text and "AA | 4,00" in text
    assert text.index("MADDE 7") < text.index("AA | 4,00") < text.index("MADDE 8")
    assert "Sayfa: Lisans" in chunks["takvim.xlsx"].text
    takvim = chunks["takvim.xlsx"].text
    # Satırlar ayrı satırlarda kalmalı, hata hücresi ve gizli sayfa atlanmalı
    assert re.search(r"başlaması \| 21\.09\.2026\n+Güz yarıyılı final sınavları \| 04-15 Ocak 2027", takvim)
    assert "#REF!" not in takvim and "2021" not in takvim
    assert [p.name for p in list_unsupported(d)] == ["eski.doc"]


def test_turkish_lowercase():
    from asistan.index import tr_lower

    assert tr_lower("GÜZ YARIYILI DERSLERİNİN BAŞLANGICI") == "güz yarıyılı derslerinin başlangıcı"


def test_env_file(tmp_path, monkeypatch):
    from asistan.config import load_env_file

    monkeypatch.delenv("DENEME_A", raising=False)
    monkeypatch.delenv("DENEME_B", raising=False)
    monkeypatch.setenv("DENEME_C", "gercek")
    (tmp_path / ".env").write_text(
        '# yorum\nDENEME_A=bir=iki\nexport DENEME_B="tırnaklı"\nDENEME_C=dosyadan\n\nbozuk satır\n',
        encoding="utf-8",
    )
    load_env_file(tmp_path / ".env")
    import os

    assert os.environ["DENEME_A"] == "bir=iki"
    assert os.environ["DENEME_B"] == "tırnaklı"
    assert os.environ["DENEME_C"] == "gercek"  # gerçek ortam değişkeni ezilmez
    load_env_file(tmp_path / "yok.env")  # dosya yoksa hata vermez


# --- indeks ---

def test_search_finds_relevant_chunk(docs):
    emb = FakeEmbedder()
    index = build_index(docs, emb, 1000, 200)
    hits = index.search(emb.embed_query("staj süresi kaç iş günü"), 1)
    assert hits[0].chunk.source == "staj.md"


def test_index_saves_and_reuses_until_docs_change(docs, tmp_path):
    emb = FakeEmbedder()
    idx_dir = tmp_path / "index"

    first, rebuilt = load_or_build(docs, idx_dir, emb, 1000, 200)
    assert rebuilt and len(first) == 4

    again, rebuilt = load_or_build(docs, idx_dir, emb, 1000, 200)
    assert not rebuilt
    assert [c.text for c in again.chunks] == [c.text for c in first.chunks]
    assert np.allclose(again.vectors, first.vectors)

    (docs / "yeni.txt").write_text("Yaz okulunda en fazla üç ders alınabilir.", encoding="utf-8")
    updated, rebuilt = load_or_build(docs, idx_dir, emb, 1000, 200)
    assert rebuilt and "yeni.txt" in updated.meta["documents"]

    # Ayar değişince de yeniden oluşturmalı
    _, rebuilt = load_or_build(docs, idx_dir, emb, 500, 100)
    assert rebuilt


def test_empty_docs_dir(tmp_path):
    index = build_index(tmp_path / "yok", FakeEmbedder(), 1000, 200)
    assert len(index) == 0
    assert index.search(np.zeros(3), 5) == []


# --- asistan ---

def make_assistant(docs, generate):
    emb = FakeEmbedder()
    return rag.Assistant(build_index(docs, emb, 1000, 200), emb, generate, top_k=3)


def test_answer_appends_cited_sources(docs):
    seen = {}

    def gen(system, prompt):
        seen["system"], seen["prompt"] = system, prompt
        return "Zorunlu staj 40 iş günüdür [1]. Ayrıca bkz. [1] ve [9]."

    out = make_assistant(docs, gen).answer("Zorunlu staj kaç iş günü?")
    assert "YALNIZCA" in seen["system"]
    assert "[1] (Kaynak: staj.md)" in seen["prompt"]
    assert "Soru: Zorunlu staj kaç iş günü?" in seen["prompt"]
    assert out.endswith("**Kaynaklar:**\n1. staj.md")  # tekrarsız, geçersiz [9] yok sayılır


def test_answer_without_citation_has_no_source_list(docs):
    out = make_assistant(docs, lambda s, p: "Bu konuda elimdeki belgelerde bilgi bulamadım.").answer("Yemekte ne var?")
    assert "Kaynaklar" not in out


def test_quota_and_errors_are_friendly(docs):
    def quota(s, p):
        raise rag.QuotaExceeded()

    def boom(s, p):
        raise ConnectionError("ağ yok")

    assert make_assistant(docs, quota).answer("staj?") == rag.QUOTA
    assert "ConnectionError" in make_assistant(docs, boom).answer("staj?")


class FakeAPIError(Exception):
    def __init__(self, code):
        self.code = code


def test_model_fallback():
    calls = []

    def call_with(outcomes):
        def call(model, system, contents):
            calls.append(model)
            result = outcomes[model]
            if isinstance(result, int):
                raise FakeAPIError(result)
            return result
        return call

    # İlk model kaldırılmış (404) -> ikinciye geç
    gen = rag.with_fallback(["a", "b"], call_with({"a": 404, "b": "cevap"}), FakeAPIError)
    assert gen("s", "c") == "cevap" and calls == ["a", "b"]

    # Sunucu geçici olarak meşgul (503) -> ikinciye geç
    gen = rag.with_fallback(["a", "b"], call_with({"a": 503, "b": "cevap"}), FakeAPIError)
    assert gen("s", "c") == "cevap"

    # İkisinin de kotası dolu -> kullanıcıya kota mesajı
    gen = rag.with_fallback(["a", "b"], call_with({"a": 429, "b": 429}), FakeAPIError)
    with pytest.raises(rag.QuotaExceeded):
        gen("s", "c")

    # Başka bir hata (ör. geçersiz anahtar 400) -> diğer modeli boşuna deneme
    calls.clear()
    gen = rag.with_fallback(["a", "b"], call_with({"a": 400, "b": "cevap"}), FakeAPIError)
    with pytest.raises(FakeAPIError):
        gen("s", "c")
    assert calls == ["a"]


def test_missing_key_docs_and_empty_question(docs, tmp_path):
    assert make_assistant(docs, None).answer("staj?") == rag.NO_KEY
    assert make_assistant(tmp_path / "bos", lambda s, p: "x").answer("staj?") == rag.NO_DOCS
    assert make_assistant(docs, lambda s, p: "x").answer("   ") == "Bir soru yazın."


def test_history_is_sent_and_followup_search_uses_previous_question(docs):
    seen = {}

    def gen(system, prompt):
        seen["prompt"] = prompt
        return "Cevap [1]"

    history = [
        {"role": "user", "content": [{"type": "text", "text": "Zorunlu staj süresi nedir?"}]},
        {"role": "assistant", "content": "40 iş günü [1].\n\n**Kaynaklar:**\n1. staj.md"},
    ]
    a = make_assistant(docs, gen)
    a.answer("Kaç dönemde?", history)
    assert "Öğrenci: Zorunlu staj süresi nedir?" in seen["prompt"]
    assert "Asistan: 40 iş günü [1]." in seen["prompt"]
    assert "**Kaynaklar:**" not in seen["prompt"].split("Belge parçaları")[0]
    # Kısa takip sorusu önceki soruyla birlikte arandığı için staj belgesi bulunmalı
    assert "[1] (Kaynak: staj.md)" in seen["prompt"]


# --- hibrit arama (BM25) ---

def test_tokenize_turkish_stems_codes_and_articles():
    from asistan.bm25 import tokenize

    assert tokenize("Stajın ve stajlarda") == ["stajı", "stajl"]  # 5 harf kök, "ve" atıldı
    assert tokenize("BLM1011 dersinden F0 aldım, ortalama 2,00") == [
        "blm1011", "dersi", "f0", "aldım", "ortal", "2.00"]
    # "MADDE 30" ile "30. maddesi" aynı özel kelimeye dönüşür
    assert "madde#30" in tokenize("MADDE 30 – (1) Mazeret sınavı")
    assert "madde#30" in tokenize("Yönetmeliğin 30. maddesi ne diyor?")


def test_rrf_rewards_items_ranked_high_in_both_lists():
    from asistan.bm25 import rrf

    merged = [i for i, _ in rrf([[1, 2, 3], [3, 1, 4]])]
    assert merged[0] == 1 and merged[1] == 3 and set(merged) == {1, 2, 3, 4}


def test_hybrid_search_finds_exact_course_code(tmp_path):
    d = tmp_path / "docs"
    d.mkdir()
    for i in range(8):
        (d / f"ders{i}.md").write_text(f"Ders tanımı {i}: haftalık ders saati ve kredi bilgisi.", encoding="utf-8")
    (d / "kod.md").write_text("BLM1011 kodlu Bilgisayar Bilimlerine Giriş dersi.", encoding="utf-8")

    emb = FakeEmbedder()
    index = build_index(d, emb, 1000, 200)
    q = "BLM1011 kaç kredi?"
    hits = index.hybrid_search(q, emb.embed_query(q), 3)
    assert hits[0].chunk.source == "kod.md"


# --- yemek menüsü ---

def menu_item(d, lunch="<p>SEBZE ÇORBA(100kcal)</p><p>PİLAV(350kcal)</p>"):
    return {"date": d.strftime("%d-%m-%Y"), "lunch_menu": lunch, "lunch2_menu": "",
            "dinner_menu": "<p>AKŞAM</p><p>KÖY ÇORBA(115kcal)</p>", "dinner2_menu": None}


def test_html_items_cleans_menu_text():
    from asistan.canli import html_items

    assert html_items("<p>EZOGELİN ÇORBA(195kcal)</p><p>TAVUK &amp; PİLAV</p><p></p>") == [
        "EZOGELİN ÇORBA (195 kcal)", "TAVUK & PİLAV"]
    assert html_items(None) == []


def test_food_menu_formats_days_caches_and_crosses_months():
    from datetime import date

    from asistan.canli import FoodMenu

    calls = []
    data = {
        "202612": [menu_item(date(2026, 12, 30)), {"date": "bozuk"}],
        "202701": [menu_item(date(2027, 1, 1), "<p>MANTI(400kcal)</p>")],
    }

    def fetch(url):
        calls.append(url)
        return data[url.split("list_date=")[1][:6]]

    menu = FoodMenu(days=4, ttl_minutes=60, fetch=fetch)
    text = menu.chunk(date(2026, 12, 30)).text
    assert "30 Aralık 2026 Çarşamba (bugün):" in text
    assert "- Öğle yemeği: SEBZE ÇORBA (100 kcal), PİLAV (350 kcal)" in text
    assert "- Akşam yemeği: KÖY ÇORBA (115 kcal)" in text  # "AKŞAM" başlık satırı atıldı
    assert "alternatif" not in text  # boş alternatif menüler yazılmaz
    assert "1 Ocak 2027 Cuma:\n- Öğle yemeği: MANTI (400 kcal)" in text  # ay geçişi
    assert "31 Aralık 2026 Perşembe:\n- Bu gün için menü yayınlanmamış" in text
    assert len(calls) == 2

    menu.chunk(date(2026, 12, 30))
    assert len(calls) == 2  # önbellekten geldi, siteye tekrar gidilmedi


def test_food_menu_uses_stale_cache_or_reports_outage():
    from datetime import date

    from asistan.canli import FoodMenu

    state = {"ok": True}

    def fetch(url):
        if not state["ok"]:
            raise TimeoutError("site yanıt vermedi")
        return [menu_item(date(2026, 12, 1))]

    menu = FoodMenu(days=1, ttl_minutes=0, fetch=fetch)  # ttl 0: her seferinde yenilemeye çalış
    assert "SEBZE ÇORBA" in menu.chunk(date(2026, 12, 1)).text
    state["ok"] = False
    assert "SEBZE ÇORBA" in menu.chunk(date(2026, 12, 1)).text  # eski veri kullanıldı

    broken = FoodMenu(days=1, fetch=fetch)
    assert "ulaşılamadı" in broken.chunk(date(2026, 12, 1)).text


def test_food_menu_matches_food_questions_only():
    from asistan.canli import FoodMenu

    m = FoodMenu(fetch=lambda u: [])
    assert m.matches("Yarın YEMEKHANEDE ne var?")
    assert m.matches("Bugün öğlen çorba ne?")
    assert not m.matches("Zorunlu staj kaç iş günü?")


def test_assistant_adds_live_menu_and_today(docs):
    from datetime import date, datetime

    from asistan.canli import TZ, FoodMenu

    seen = {}

    def gen(system, prompt):
        seen["prompt"] = prompt
        return "Bugün mercimek çorbası var [1]."

    menu = FoodMenu(days=2, fetch=lambda u: [menu_item(date(2026, 12, 14), "<p>MERCİMEK ÇORBA</p>")])
    emb = FakeEmbedder()
    a = rag.Assistant(build_index(docs, emb, 1000, 200), emb, gen, top_k=3, live_sources=[menu],
                      clock=lambda: datetime(2026, 12, 14, 12, 5, tzinfo=TZ))

    out = a.answer("Bugün yemekhanede ne var?")
    assert seen["prompt"].startswith("Bugünün tarihi: 14 Aralık 2026 Pazartesi, saat 12:05 (İstanbul)")
    assert "[1] (Kaynak: YTÜ SKS yemek menüsü (sks.yildiz.edu.tr, güncel))" in seen["prompt"]
    assert "MERCİMEK ÇORBA" in seen["prompt"]
    assert out.endswith("1. YTÜ SKS yemek menüsü (sks.yildiz.edu.tr, güncel)")

    a.answer("Zorunlu staj kaç iş günü?")
    assert "yemek menüsü" not in seen["prompt"]  # ilgisiz soruda menü eklenmez
    assert "Bugünün tarihi" in seen["prompt"]  # tarih her zaman var


def test_bad_api_key_message(docs):
    class FakeClientError(Exception):
        code = 400

    def bad_key(system, prompt):
        raise FakeClientError("400 INVALID_ARGUMENT. API key not valid. reason: API_KEY_INVALID")

    def forbidden(system, prompt):
        err = Exception("permission denied"); err.code = 403; raise err

    assert make_assistant(docs, bad_key).answer("staj?") == rag.BAD_KEY
    assert make_assistant(docs, forbidden).answer("staj?") == rag.BAD_KEY
