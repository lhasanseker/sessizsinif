"""Tadilat/arıza metni sınıflandırıcı (şartname bölüm 7).

Gemini anahtarı tanımlıysa google-genai ile JSON çıktı istenir; anahtar yoksa,
istek 8 saniyede bitmezse ya da çıktı geçersizse Türkçe anahtar kelimelere
dayalı kural tabanlı sınıflandırıcı devreye girer. Uygulama asla çökmez.
"""
from __future__ import annotations

import concurrent.futures
import logging
import os
import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, ValidationError

log = logging.getLogger("sessizsinif.ai")

GEMINI_TIMEOUT_S = 8.0
DEFAULT_GEMINI_MODEL = "gemini-flash-latest"


class Classification(BaseModel):
    noise_level: Literal["SILENT", "MEDIUM", "HIGH"]
    blocks_room: bool
    estimated_duration_slots: int = Field(ge=1, le=8)
    reason: str
    source: Literal["GEMINI", "RULES"] = "RULES"
    matched_keywords: list[str] = Field(default_factory=list)


class _GeminiClassification(BaseModel):
    """Gemini'den istenen yanıt şeması (source alanı bizde atanır)."""

    noise_level: Literal["SILENT", "MEDIUM", "HIGH"]
    blocks_room: bool
    estimated_duration_slots: int
    reason: str


# ---------------------------------------------------------------------------
# Gemini yardımcıları (asistan ve açıklama güzelleştirme de kullanır)
# ---------------------------------------------------------------------------
_client = None
_client_key: Optional[str] = None
_executor = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="gemini")


def gemini_model() -> str:
    return os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL


def gemini_client():
    """API anahtarı varsa önbelleğe alınmış istemciyi döner, yoksa None."""
    global _client, _client_key
    key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not key:
        return None
    if _client is not None and _client_key == key:
        return _client
    try:
        from google import genai
        from google.genai import types

        _client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=int(GEMINI_TIMEOUT_S * 1000)))
        _client_key = key
        return _client
    except Exception as exc:  # SDK yok ya da istemci kurulamadı
        log.warning("Gemini istemcisi oluşturulamadı: %s", exc)
        return None


def ai_mode() -> str:
    return "GEMINI" if gemini_client() is not None else "RULES"


def run_with_timeout(fn, timeout: float = GEMINI_TIMEOUT_S):
    """fn()'i zaman aşımıyla çalıştırır; hata veya zaman aşımında istisna fırlatır."""
    future = _executor.submit(fn)
    return future.result(timeout=timeout)


SYSTEM_INSTRUCTION = (
    "Bir üniversite tesis yönetimi uzmanısın. Tadilatın ders işlemeyi gürültü açısından ne kadar "
    "etkileyeceğini ve işin yapıldığı sınıfı kullanılamaz yapıp yapmadığını sınıflandır. "
    "Kurallar: kırma, delme, matkap, hilti, kırıcı, beton kesme, iş makinesi, asfalt → HIGH; "
    "boya, mobilya montajı, vidalama, hafif tamirat → MEDIUM; elektrik prizi, kablo, ampul, yazılım, "
    "ağ, klima filtresi → SILENT. \"Elektrik tamamen kesik\", \"su basması\", \"tavan çökmesi riski\" "
    "gibi durumlarda blocks_room=true. estimated_duration_slots 1 ile 8 arasında, 1 saatlik dilim "
    "cinsinden tahmini süredir. reason alanına Türkçe, tek cümlelik kısa bir gerekçe yaz."
)


def _classify_gemini(title: str, description: str, location: str) -> Classification:
    client = gemini_client()
    if client is None:
        raise RuntimeError("Gemini anahtarı yok")
    from google.genai import types

    prompt = f"Başlık: {title}\nAçıklama: {description}\nKonum: {location}"

    def call():
        return client.models.generate_content(
            model=gemini_model(),
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                response_mime_type="application/json",
                response_schema=_GeminiClassification,
                temperature=0.1,
            ),
        )

    resp = run_with_timeout(call)
    parsed = _GeminiClassification.model_validate_json(resp.text)
    return Classification(
        noise_level=parsed.noise_level,
        blocks_room=parsed.blocks_room,
        estimated_duration_slots=max(1, min(8, int(parsed.estimated_duration_slots))),
        reason=parsed.reason.strip() or "Gemini sınıflandırması",
        source="GEMINI",
    )


# ---------------------------------------------------------------------------
# Kural tabanlı sınıflandırıcı
# ---------------------------------------------------------------------------
_TR_MAP = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u"})


def normalize(text: str) -> str:
    """Türkçe büyük/küçük harf ve karakter normalizasyonu: 'Kırıcı İŞ' -> 'kirici is'."""
    text = text.replace("İ", "i").replace("I", "ı").lower()
    text = text.translate(_TR_MAP)
    return re.sub(r"\s+", " ", text).strip()


# (görünen anahtar kelime, normalize edilmiş metinde aranacak regex)
HIGH_PATTERNS = [
    ("kırma/kırıcı/kırılacak", r"\bkir(ma|ici|il|ar|acak|ip)"),
    ("delme/delik", r"\bdel(me|ik|in|ecek|inecek)"),
    ("matkap", r"matkap"),
    ("hilti", r"hilti"),
    ("beton", r"beton"),
    ("iş makinesi", r"\bis makine"),
    ("kepçe", r"kepce"),
    ("asfalt", r"asfalt"),
    ("kompresör", r"kompresor"),
    ("yıkım", r"\byik(im|il|ma)"),
]
# "duvar" tek başına yüksek gürültü belirtir; ama "duvar boyanacak" gibi daha
# açıklayıcı bir iş kelimesi varsa o belirleyicidir (bkz. README Tasarım Kararları).
WEAK_HIGH_PATTERNS = [("duvar", r"\bduvar")]
MEDIUM_PATTERNS = [
    ("boya", r"\bboya"),
    ("montaj", r"montaj"),
    ("mobilya", r"mobilya"),
    ("vidalama", r"vida"),
    ("zımpara", r"zimpara"),
    ("kapı değişimi", r"kapi(nin)? degis"),
    ("dolap", r"\bdolap"),
]
SILENT_PATTERNS = [
    ("priz", r"\bpriz"),
    ("elektrik arızası", r"elektrik ariza"),
    ("kablo", r"\bkablo"),
    ("ampul", r"\bampul"),
    ("aydınlatma", r"aydinlatma"),
    ("yazılım", r"yazilim"),
    ("internet", r"internet"),
    ("ağ", r"\bag\b"),
    ("wifi", r"\bwi-?fi\b"),
    ("klima filtresi", r"klima filtre"),
    ("projeksiyon ayarı", r"projeksiyon ayar"),
]
BLOCK_PATTERNS = [
    ("elektrik yok/kesik", r"elektrik\b(\s+\w+){0,2}\s+(yok|kesik|kesil)"),
    ("su basması", r"su basma"),
    ("su sızıntısı", r"su sizinti"),
    ("tavan", r"\btavan"),
    ("kullanılamaz", r"kullanilamaz"),
    ("kapalı", r"\bkapali"),
]

_DEFAULT_DURATION = {"HIGH": 3, "MEDIUM": 2, "SILENT": 1}


def _matches(text: str, patterns) -> list[str]:
    return [label for label, pat in patterns if re.search(pat, text)]


def classify_rules(title: str, description: str = "", location: str = "") -> Classification:
    text = normalize(f"{title} {description}")
    high = _matches(text, HIGH_PATTERNS)
    weak = _matches(text, WEAK_HIGH_PATTERNS)
    medium = _matches(text, MEDIUM_PATTERNS)
    silent = _matches(text, SILENT_PATTERNS)
    blocks = _matches(text, BLOCK_PATTERNS)

    if high:
        level, used = "HIGH", high + weak
    elif weak and not (medium or silent):
        level, used = "HIGH", weak
    elif medium:
        level, used = "MEDIUM", medium
    elif silent:
        level, used = "SILENT", silent
    else:
        level, used = "MEDIUM", []

    labels = {"HIGH": "yüksek gürültü", "MEDIUM": "orta gürültü", "SILENT": "sessiz iş"}
    if used:
        reason = f"Eşleşen anahtar kelimeler: {', '.join(used)} → {labels[level]}."
    else:
        reason = "Belirsiz iş, temkinli sınıflandırıldı (orta gürültü)."
    if blocks:
        reason += f" Sınıf kullanılamaz durumda ({', '.join(blocks)})."

    duration = _DEFAULT_DURATION[level]
    m = re.search(r"(\d+)\s*saat", text)
    if m:
        duration = max(1, min(8, int(m.group(1))))

    return Classification(
        noise_level=level,
        blocks_room=bool(blocks),
        estimated_duration_slots=duration,
        reason=reason,
        source="RULES",
        matched_keywords=used + blocks,
    )


def classify(title: str, description: str = "", location: str = "") -> Classification:
    """Önce Gemini (varsa), hata/zaman aşımında kural tabanlı sınıflandırma."""
    if gemini_client() is not None:
        try:
            return _classify_gemini(title, description, location)
        except (Exception, concurrent.futures.TimeoutError, ValidationError) as exc:
            log.warning("Gemini sınıflandırması başarısız, kural tabanlı moda geçildi: %s", exc)
    return classify_rules(title, description, location)


def beautify(text: str) -> tuple[str, str]:
    """Kural tabanlı açıklamayı Gemini ile daha doğal anlatır; bilgi eklemez.

    Dönüş: (metin, kaynak). Gemini yoksa metin aynen döner.
    """
    client = gemini_client()
    if client is None:
        return text, "RULES"
    try:
        from google.genai import types

        def call():
            return client.models.generate_content(
                model=gemini_model(),
                contents=text,
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "Aşağıdaki Türkçe açıklamayı öğrencilerin ve hocaların anlayacağı sıcak ve doğal bir dille "
                        "yeniden yaz. Hiçbir yeni bilgi, sayı, oda veya saat ekleme; mevcut bilgileri değiştirme. "
                        "En fazla 4 cümle."
                    ),
                    temperature=0.3,
                ),
            )

        resp = run_with_timeout(call)
        out = (resp.text or "").strip()
        return (out, "GEMINI") if out else (text, "RULES")
    except Exception as exc:
        log.warning("Gemini metin güzelleştirme başarısız: %s", exc)
        return text, "RULES"
