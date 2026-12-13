"""Belgeleri okur ve aramaya uygun küçük parçalara böler."""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path

from pypdf import PdfReader

SUPPORTED = {".pdf", ".docx", ".xlsx", ".txt", ".md"}


@dataclass
class Chunk:
    text: str
    source: str  # dosya adı
    page: int | None  # PDF sayfa numarası (1'den başlar), metin dosyalarında None

    def label(self) -> str:
        return f"{self.source}, s. {self.page}" if self.page else self.source

    def to_dict(self) -> dict:
        return asdict(self)


def _visible_files(docs_dir: Path) -> list[Path]:
    if not docs_dir.exists():
        return []
    return sorted(
        p for p in docs_dir.rglob("*")
        if p.is_file() and not p.name.startswith((".", "~$"))  # gizli ve Office kilit dosyaları
    )


def list_documents(docs_dir: Path) -> list[Path]:
    return [p for p in _visible_files(docs_dir) if p.suffix.lower() in SUPPORTED]


def list_unsupported(docs_dir: Path) -> list[Path]:
    """Okunamayan dosyalar (ör. eski .doc), kullanıcıyı uyarmak için."""
    return [p for p in _visible_files(docs_dir) if p.suffix.lower() not in SUPPORTED]


def fingerprint(paths: list[Path]) -> str:
    """Belgeler değişti mi anlamak için içeriklerin özetini çıkarır."""
    h = hashlib.sha256()
    for p in paths:
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def clean(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"-\n(?=\w)", "", text)  # satır sonunda bölünmüş kelimeleri birleştir
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%d.%m.%Y") if (value.hour, value.minute) == (0, 0) else value.strftime("%d.%m.%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d.%m.%Y")
    text = " ".join(str(value).split())
    if text in EXCEL_ERRORS:
        return ""
    return text


EXCEL_ERRORS = {"#REF!", "#N/A", "#VALUE!", "#DIV/0!", "#NAME?", "#NUM!", "#NULL!"}


def _row(cells) -> str:
    """Tablo satırını 'a | b | c' biçimine çevirir; boş ve tekrar eden (birleştirilmiş) hücreleri atar."""
    out: list[str] = []
    for c in cells:
        c = _cell(c)
        if c and (not out or out[-1] != c):
            out.append(c)
    return " | ".join(out)


def read_docx(path: Path) -> str:
    from docx import Document
    from docx.table import Table

    lines: list[str] = []
    for block in Document(path).iter_inner_content():  # paragraflar ve tablolar, belgedeki sırasıyla
        if isinstance(block, Table):
            lines.append("")
            for row in block.rows:
                line = _row(cell.text for cell in row.cells)
                if line:
                    lines.append(line)
            lines.append("")
        else:
            lines.append(block.text)
    return "\n".join(lines)


def read_xlsx(path: Path) -> list[str]:
    """Her çalışma sayfası için bir metin; sayfa adı başlık olarak eklenir."""
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True, data_only=True)
    sheets = []
    for ws in wb.worksheets:
        if ws.sheet_state != "visible":  # gizli sayfalar genelde eski yıllar veya yardımcı hesaplar
            continue
        rows = [line for line in (_row(r) for r in ws.iter_rows(values_only=True)) if line]
        if rows:
            # Satırları paragraf gibi ayır ki parçalama satır ortasından bölmesin
            sheets.append(f"Sayfa: {ws.title}\n\n" + "\n\n".join(rows))
    wb.close()
    return sheets


def read_pages(path: Path) -> list[tuple[int | None, str]]:
    """(sayfa_no, metin) listesi döndürür. Sayfa no sadece PDF'te var."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(path)
        return [(i + 1, clean(page.extract_text() or "")) for i, page in enumerate(reader.pages)]
    if suffix == ".docx":
        return [(None, clean(read_docx(path)))]
    if suffix == ".xlsx":
        return [(None, clean(s)) for s in read_xlsx(path)]
    return [(None, clean(path.read_text(encoding="utf-8", errors="replace")))]


def split_text(text: str, size: int, overlap: int) -> list[str]:
    """Metni paragraf ve cümle sınırlarına dikkat ederek ~size karakterlik parçalara böler."""
    if len(text) <= size:
        return [text] if text else []

    # Önce paragraflara, çok uzun paragrafları da cümlelere ayır.
    # (metin, yeni_paragraf_mı) çiftleri: paragraflar alt satırla, cümleler boşlukla birleşir.
    pieces: list[tuple[str, bool]] = []
    for para in text.split("\n\n"):
        para = para.strip()
        if not para:
            continue
        if len(para) <= size:
            pieces.append((para, True))
            continue
        # Cümle sonunda böl, ama "3. madde", "2. sınıf" gibi sıra sayılarında bölme
        first = True
        for sent in re.split(r"(?<=[.!?;:])(?<!\d\.)\s+", para):
            # Tek cümle bile çok uzunsa zorla kes
            while len(sent) > size:
                pieces.append((sent[:size], first))
                first = False
                sent = sent[size - overlap:]
            if sent:
                pieces.append((sent, first))
                first = False

    chunks: list[str] = []
    current = ""
    for piece, new_para in pieces:
        if current and len(current) + len(piece) + 1 > size:
            chunks.append(current)
            # Bağlam kopmasın diye önceki parçanın sonunu yeni parçaya taşı (sığıyorsa)
            tail = current[-overlap:] if overlap else ""
            if " " in tail:
                tail = tail[tail.index(" ") + 1:]
            fits = tail and len(tail) + 1 + len(piece) <= size
            current = f"{tail}\n{piece}" if fits else piece
        else:
            sep = "\n" if new_para else " "
            current = f"{current}{sep}{piece}" if current else piece
    if current:
        chunks.append(current)
    return chunks


def load_chunks(docs_dir: Path, size: int, overlap: int) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in list_documents(docs_dir):
        rel = str(path.relative_to(docs_dir))
        for page_no, text in read_pages(path):
            for part in split_text(text, size, overlap):
                if len(part.strip()) >= 20:  # boş sayfa, sayfa numarası vb. atla
                    chunks.append(Chunk(text=part, source=rel, page=page_no))
    return chunks
