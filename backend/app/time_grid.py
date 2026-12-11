"""Gün/saat yardımcıları ve Türkçe ek (hâl eki) yardımcıları.

Zaman modeli: Pazartesi–Cuma (0–4), 09:00–17:00 arası 8 adet 1 saatlik dilim.
"""
from __future__ import annotations

import re

DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma"]
DAYS_SHORT = ["Pzt", "Sal", "Çar", "Per", "Cum"]
NUM_DAYS = 5
NUM_SLOTS = 8
FIRST_HOUR = 9
LATE_START_SLOT = 6  # 15:00 ve sonrası başlayan oturumlar "geç saat" sayılır


def slot_start(slot: int) -> str:
    return f"{FIRST_HOUR + slot:02d}:00"


def slot_end(slot: int) -> str:
    """Dilimin bitiş saati (slot 0 -> 10:00)."""
    return f"{FIRST_HOUR + slot + 1:02d}:00"


def time_range(start_slot: int, duration: int) -> str:
    return f"{slot_start(start_slot)}–{FIRST_HOUR + start_slot + duration:02d}:00"


def day_name(day: int) -> str:
    return DAYS[day] if 0 <= day < NUM_DAYS else f"Gün {day}"


def when(day: int, start_slot: int, duration: int) -> str:
    """Ör. 'Salı 10:00–13:00'."""
    return f"{day_name(day)} {time_range(start_slot, duration)}"


def covered_slots(start_slot: int, duration: int) -> range:
    return range(start_slot, start_slot + duration)


def fits_in_day(start_slot: int, duration: int) -> bool:
    return 0 <= start_slot and start_slot + duration <= NUM_SLOTS


# ---------------------------------------------------------------------------
# Türkçe ekler: "B206'ya", "B202'de", "10:00'da" gibi doğal metinler için.
# Sayının okunuşundaki son kelimeye göre ünlü uyumu ve sertleşme uygulanır.
# ---------------------------------------------------------------------------
_ONES = {0: "sıfır", 1: "bir", 2: "iki", 3: "üç", 4: "dört", 5: "beş", 6: "altı", 7: "yedi", 8: "sekiz", 9: "dokuz"}
_TENS = {1: "on", 2: "yirmi", 3: "otuz", 4: "kırk", 5: "elli", 6: "altmış", 7: "yetmiş", 8: "seksen", 9: "doksan"}
_BACK = set("aıou")
_FRONT = set("eiöü")
_HARD = set("çfhkpsşt")


def _last_word_of_number(n: int) -> str:
    if n == 0:
        return "sıfır"
    if n % 10:
        return _ONES[n % 10]
    if n % 100:
        return _TENS[(n % 100) // 10]
    if n % 1000:
        return "yüz"
    return "bin"


def _spoken_tail(text: str) -> str:
    """Bir kodun okunuşunun son kelimesi (ör. 'B206' -> 'altı', '10:00' -> 'on')."""
    m = re.match(r"^(\d{1,2}):00$", text)
    if m:
        return _last_word_of_number(int(m.group(1)))
    m = re.search(r"(\d+)$", text)
    if m:
        return _last_word_of_number(int(m.group(1)))
    return text.lower()


def _last_vowel(word: str) -> str:
    for ch in reversed(word):
        if ch in _BACK or ch in _FRONT:
            return ch
    return "e"


def dative(text: str) -> str:
    """Yönelme hâli: B206'ya, B202'ye, B003'e."""
    w = _spoken_tail(text)
    back = _last_vowel(w) in _BACK
    v = "a" if back else "e"
    buffer = "y" if w[-1] in _BACK | _FRONT else ""
    return f"{text}'{buffer}{v}"


def locative(text: str) -> str:
    """Bulunma hâli: B202'de, B004'te, 10:00'da."""
    w = _spoken_tail(text)
    v = "a" if _last_vowel(w) in _BACK else "e"
    c = "t" if w[-1] in _HARD else "d"
    return f"{text}'{c}{v}"


def ablative(text: str) -> str:
    """Ayrılma hâli: B202'den, B004'ten."""
    return locative(text) + "n"


def genitive(text: str) -> str:
    """Tamlayan hâli: B202'nin, B206'nın."""
    w = _spoken_tail(text)
    lv = _last_vowel(w)
    v = {"a": "ı", "ı": "ı", "o": "u", "u": "u", "e": "i", "i": "i", "ö": "ü", "ü": "ü"}[lv]
    buffer = "n" if w[-1] in _BACK | _FRONT else ""
    return f"{text}'{buffer}{v}n"
