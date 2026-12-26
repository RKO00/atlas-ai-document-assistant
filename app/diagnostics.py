"""Non-blocking diagnostics: warnings are not a guarantee of factual correctness."""
import re
import unicodedata

# A phrase match may be ambiguous, so label this a heuristic, not a verdict.
REFUSAL_PHRASES = (
    "not enough information", "insufficient information", "not specified",
    "not mentioned", "not provided", "not available", "not found",
    "does not mention", "do not mention", "no information", "cannot determine",
    "can't determine", "no evidence", "does not provide information",
    "does not contain information", "does not contain any information",
    "does not include any information", "no excerpt provided", "no answer can be given",
    "لا توجد", "لا يوجد", "غير مذكور", "غير محدد", "غير متوفر",
    "لم يذكر", "لم تذكر", "لم يتم ذكر", "لم اجد", "لم يتم العثور",
    "لا يمكن تحديد", "لا استطيع تحديد", "لا تتوفر", "غير كاف", "لا معلومات",
)


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return text.translate(str.maketrans("أإآ", "ااا")).replace("ـ", "")


def possible_refusal(answer):
    normalized = normalize(answer)
    return any(normalize(phrase) in normalized for phrase in REFUSAL_PHRASES)


def script_language(text):
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return None
    ar = sum("\u0600" <= c <= "\u06ff" or "\u0750" <= c <= "\u077f"
             or "\u08a0" <= c <= "\u08ff" for c in letters)
    return "ar" if ar > len(letters) / 2 else "en"


def diagnostics(question, answer, sources):
    """Observe the original model response, never replace or regenerate it."""
    refs = {int(n) for n in re.findall(r"\[(\d+)\]", normalize(answer))}
    valid = {s["number"] for s in sources}
    refusal = possible_refusal(answer)
    language_match = script_language(question) == script_language(answer)
    warnings = []
    if sources and not refs and not refusal:
        warnings.append("missing_citation")
    if refs - valid:
        warnings.append("unknown_citation")
    if sources and not language_match:
        warnings.append("language_mismatch")
    return {"possible_refusal": refusal, "language_match": language_match,
            "warnings": warnings}
