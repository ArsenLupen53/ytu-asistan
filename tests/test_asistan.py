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
