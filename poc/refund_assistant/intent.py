"""Intent Gate rules (B4). The guard model returns an intent too; rules are the offline path and the tie-breaker."""
import re

from .text import normalize

ORDER_ID = re.compile(r"\b\d{6}\b")
_ORDER_WORDS = re.compile(r"\b(where is my|status of|track|my refund for|order)\b|طلبي|طلب رقم|وين طلبي|حالة الطلب|حالة الاسترداد", re.I)
_SMALL = re.compile(r"^(hi|hello|hey|thanks|thank you|good (morning|evening)|مرحبا|السلام عليكم|شكرا|اهلا|أهلا)\b[\s!.,؟?]*$", re.I)
_POLICY_HINT = re.compile(r"return|refund|warrant|ship|deliver|cancel|exchange|sale|electronic|price|fee|"
                          r"ارجاع|إرجاع|استرداد|ضمان|شحن|توصيل|الغاء|إلغاء|تخفيض", re.I)


def classify(text: str) -> str:
    t = text.strip()
    if _SMALL.match(normalize(t)) or _SMALL.match(t):
        return "small_talk"
    if ORDER_ID.search(t) and _ORDER_WORDS.search(t):
        return "order_status"
    if re.search(r"where is my (order|refund)|وين (طلبي|فلوسي)", t, re.I):
        return "order_status"
    return "policy" if _POLICY_HINT.search(t) or len(t.split()) > 3 else "off_topic"
