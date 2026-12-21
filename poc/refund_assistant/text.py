"""Small text helpers shared by ingestion, retrieval and the offline model (Arabic + English)."""
import re

_AR_DIACRITICS = re.compile(r"[\u064B-\u0652\u0640]")
_WORD = re.compile(r"[A-Za-z\u0621-\u064A\u0660-\u06690-9]+")
STOP = set("""a an the of to in on for and or is are be can i my me you your we our it its this that with
from at by as do does how what when where which who will would should could if not no yes there have has
was were am please about any after before than then them they he she so out up get only also more most
في من على إلى الى عن مع هل ما ماذا كم كيف أن ان او أو لا هذا هذه ذلك التي الذي عند عندي كان يمكن يمكنك""".split())


def normalize(s: str) -> str:
    s = _AR_DIACRITICS.sub("", s.lower())
    s = re.sub("[إأآ]", "ا", s).replace("ة", "ه").replace("ى", "ي")
    return s


_PLACEHOLDER = re.compile(r"\[[A-Z_]+\]")
_AR_PREFIX = ("وال", "بال", "كال", "فال", "لل", "ال")
_AR_SUFFIX = ("ات", "ون", "ين", "ها", "ة", "ه", "ي", "ا")


def _ar_stem(w: str) -> str:
    for p in _AR_PREFIX:
        if w.startswith(p) and len(w) - len(p) >= 3:
            w = w[len(p):]
            break
    else:
        if w[0] in "ولبف" and len(w) > 4:
            w = w[1:]
    for suf in _AR_SUFFIX:
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[: -len(suf)]
    return w


def tokens(s: str) -> list[str]:
    out = []
    for w in _WORD.findall(normalize(_PLACEHOLDER.sub(" ", s))):   # masked PII never becomes a search term
        if w in STOP:
            continue
        if re.match(r"[\u0600-\u06FF]", w):
            w = _ar_stem(w)
            if w in STOP:
                continue
        elif w.endswith("s") and len(w) > 3 and not w.endswith("ss"):
            w = w[:-1]                              # crude English plural
        out.append(w)
    return out


def detect_lang(s: str) -> str:
    ar = len(re.findall(r"[\u0600-\u06FF]", s))
    return "ar" if ar > len(s) * 0.2 else "en"


def count_tokens(s: str) -> int:
    """Rough token count (≈ 1.3 tokens per word) used for budgets and cost when no API usage is returned."""
    return int(len(s.split()) * 1.3) + 1


def sentences(s: str) -> list[str]:
    return [p.strip() for p in re.split(r"(?<=[.!?؟])\s+", s) if p.strip()]


NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
