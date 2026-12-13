"""Sık değişen bilgileri (şimdilik yemekhane menüsü) siteden canlı çeker.

Bunlar indekse girmez: her soruda gerekiyorsa güncel hali modele verilir.
Siteye yük bindirmemek için sonuçlar bir süre (varsayılan 3 saat) önbellekte tutulur.
"""

from __future__ import annotations

import html
import json
import re
import threading
import time
import urllib.request
from datetime import date, datetime, timedelta
from typing import Callable, Protocol
from zoneinfo import ZoneInfo

from .bm25 import tr_lower
from .loader import Chunk

TZ = ZoneInfo("Europe/Istanbul")
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
         "Eylül", "Ekim", "Kasım", "Aralık"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
USER_AGENT = "YTU-Asistani/1.0 (ogrenci kulubu projesi)"


def now() -> datetime:
    return datetime.now(TZ)


def tarih_yazi(d: date) -> str:
    return f"{d.day} {AYLAR[d.month - 1]} {d.year} {GUNLER[d.weekday()]}"


class LiveSource(Protocol):
    def matches(self, question: str) -> bool: ...
    def chunk(self, today: date) -> Chunk: ...


def http_get_json(url: str, timeout: float = 15) -> object:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def html_items(fragment: str | None) -> list[str]:
    """'<p>SEBZE ÇORBA(100kcal)</p><p>...</p>' -> ['SEBZE ÇORBA (100 kcal)', ...]"""
    if not fragment:
        return []
    parts = re.split(r"</p>|<br\s*/?>", fragment, flags=re.I)
    items = []
    for p in parts:
        text = html.unescape(re.sub(r"<[^>]+>", " ", p))
        text = re.sub(r"\(\s*(\d+)\s*kcal\s*\)", r" (\1 kcal)", text, flags=re.I)
        text = " ".join(text.split())
        if text and text.upper() not in {"ÖĞLE", "AKŞAM"}:  # bazı günlerde başlık satırı var
            items.append(text)
    return items


class FoodMenu:
    """YTÜ SKS öğrenci yemek menüsü: sks.yildiz.edu.tr ana sayfasındaki menünün veri kaynağı."""

    BASE_URL = "https://sks.yildiz.edu.tr/api/food-menu?type=student_food_menu&list_date={ym}&sort_by=date_asc"
    PAGE_URL = "https://sks.yildiz.edu.tr"
    MEALS = [
        ("lunch_menu", "Öğle yemeği"),
        ("lunch2_menu", "Öğle yemeği, alternatif menü"),
        ("dinner_menu", "Akşam yemeği"),
        ("dinner2_menu", "Akşam yemeği, alternatif menü"),
    ]
    KEYWORDS = ("yemek", "menü", "menu", "öğle", "akşam", "kahvalt", "çorba", "kalori", "kcal",
                "vejetaryen", "vegan", "tatlı", "pilav", "aç kaldım", "ne yesem", "sks")

    def __init__(self, days: int = 7, ttl_minutes: float = 180,
                 fetch: Callable[[str], object] = http_get_json):
        self.days = days
        self.ttl = ttl_minutes * 60
        self.fetch = fetch
        self._cache: dict[str, tuple[float, dict[date, dict]]] = {}
        self._lock = threading.Lock()

    def matches(self, question: str) -> bool:
        q = tr_lower(question)
        return any(k in q for k in self.KEYWORDS)

    def _month(self, ym: str) -> dict[date, dict]:
        """Bir ayın menüsü {tarih: kayıt}. Önbellek tazeyse siteye gitmez; site
        cevap vermezse eldeki eski veriyi kullanır."""
        with self._lock:
            cached = self._cache.get(ym)
            if cached and time.time() - cached[0] < self.ttl:
                return cached[1]
            try:
                raw = self.fetch(self.BASE_URL.format(ym=ym))
                days = {}
                for item in raw if isinstance(raw, list) else []:
                    try:
                        d = datetime.strptime(item.get("date", ""), "%d-%m-%Y").date()
                    except ValueError:
                        continue
                    days[d] = item
                self._cache[ym] = (time.time(), days)
                return days
            except Exception as e:
                print(f"Yemek menüsü çekilemedi ({ym}): {type(e).__name__}: {e}")
                if cached:
                    return cached[1]
                raise

    def upcoming(self, today: date) -> list[tuple[date, dict | None]]:
        wanted = [today + timedelta(days=i) for i in range(self.days)]
        months = sorted({d.strftime("%Y%m") for d in wanted})
        menu: dict[date, dict] = {}
        for ym in months:
            menu.update(self._month(ym))
        return [(d, menu.get(d)) for d in wanted]

    def chunk(self, today: date) -> Chunk:
        source = "YTÜ SKS yemek menüsü (sks.yildiz.edu.tr, güncel)"
        try:
            days = self.upcoming(today)
        except Exception:
            return Chunk(text=f"Yemek menüsüne şu an ulaşılamadı. Güncel menü: {self.PAGE_URL}",
                         source=source, page=None)

        lines = [f"Öğrenci yemekhanesi menüsü, {tarih_yazi(today)} itibarıyla önümüzdeki {self.days} gün:"]
        for d, item in days:
            lines.append(f"\n{tarih_yazi(d)}{' (bugün)' if d == today else ''}:")
            meals = [(label, html_items(item.get(key))) for key, label in self.MEALS] if item else []
            meals = [(label, foods) for label, foods in meals if foods]
            if not meals:
                lines.append("- Bu gün için menü yayınlanmamış (hafta sonu, tatil ya da henüz girilmemiş olabilir).")
            for label, foods in meals:
                lines.append(f"- {label}: {', '.join(foods)}")
        return Chunk(text="\n".join(lines), source=source, page=None)
