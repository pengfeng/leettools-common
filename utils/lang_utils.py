import unicodedata

from leettools.common.logging import logger


def _count_script_chars(text: str) -> dict[str, int]:
    """Count characters by Unicode script category for language detection."""
    counts: dict[str, int] = {"cjk": 0, "hangul": 0, "hiragana_katakana": 0, "latin": 0}
    for ch in text:
        cp = ord(ch)
        if 0x4E00 <= cp <= 0x9FFF or 0x3400 <= cp <= 0x4DBF:
            counts["cjk"] += 1
        elif 0xAC00 <= cp <= 0xD7AF or 0x1100 <= cp <= 0x11FF:
            counts["hangul"] += 1
        elif 0x3040 <= cp <= 0x309F or 0x30A0 <= cp <= 0x30FF:
            counts["hiragana_katakana"] += 1
        elif unicodedata.category(ch).startswith("L") and cp < 0x0250:
            counts["latin"] += 1
    return counts


def _get_language_by_unicode(text: str) -> str:
    """Fallback language detection using Unicode character ranges."""
    counts = _count_script_chars(text)
    total = sum(counts.values())
    if total == 0:
        return "en"

    # Japanese text typically has hiragana/katakana mixed with CJK (kanji)
    if (
        counts["hiragana_katakana"] > 0
        and (counts["hiragana_katakana"] + counts["cjk"]) / total > 0.3
    ):
        return "ja"

    # Korean text uses Hangul
    if counts["hangul"] / total > 0.3:
        return "ko"

    # Chinese text uses CJK without hiragana/katakana
    if counts["cjk"] / total > 0.3:
        return "zh"

    # Default to English for Latin-script text
    return "en"


LANGID_THRESHOLD = -70.0
SUPPORTED_LANGUAGES = {"en", "zh", "es", "fr", "de", "it", "ja", "ko", "ru", "ca"}


def get_language(text: str) -> str | None:
    """
    Detect the language of the given text.

    Uses langid as the primary detection method. Falls back to Unicode character
    range heuristics if langid is not available.

    Args:
    - text: The text to detect the language of.

    Returns:
    - The language code of the detected language, or "en" as default.
    """
    if not text or not text.strip():
        return "en"

    try:
        import langid

        lang, score = langid.classify(text)
        logger().debug(f"Detected language: {lang} with score: {score}")
        if score >= LANGID_THRESHOLD:
            logger().debug(
                f"Low confidence ({score}) in langid detection. Falling back to Unicode heuristic."
            )
            return _get_language_by_unicode(text)

        if lang not in SUPPORTED_LANGUAGES:
            logger().debug(f"Unsupported language detected: {lang}. Using English as default.")
            return "en"
        return lang
    except ImportError:
        logger().debug("langid not available, using Unicode heuristic for language detection.")
        return _get_language_by_unicode(text)
    except Exception as e:
        logger().warning(f"Error detecting language: {e}. Falling back to Unicode heuristic.")
        return _get_language_by_unicode(text)


def normalize_lang_name(lang: str) -> str:
    if not lang:
        logger().warning(f"Specified lang is empty or null. Return the same value [{lang}].")
        return lang

    lang = lang.lower()
    if lang == "en" or lang == "en-us" or lang == "english":
        lang = "English"
    elif lang == "zh" or lang == "zh-cn" or lang == "cn" or lang == "chinese":
        lang = "Chinese"
    elif lang == "es" or lang == "es-es" or lang == "spanish":
        lang = "Spanish"
    elif lang == "fr" or lang == "fr-fr" or lang == "french":
        lang = "French"
    elif lang == "de" or lang == "de-de" or lang == "german":
        lang = "German"
    elif lang == "it" or lang == "it-it" or lang == "italian":
        lang = "Italian"
    elif lang == "ja" or lang == "ja-jp" or lang == "japanese":
        lang = "Japanese"
    elif lang == "ko" or lang == "ko-kr" or lang == "korean":
        lang = "Korean"
    else:
        logger().debug(f"Unsupported language: {lang}. Use english as default.")
        lang = "English"
    return lang


def token_per_char_ratio(content: str) -> float:
    """
    Get the token per character ratio for the given language.

    Args:
    - lang: The language code.

    Returns:
    - The token to character ratio.
    """
    lang = get_language(content)
    lang = normalize_lang_name(lang)

    if not lang:
        logger().warning(f"Specified lang is empty or null. Return the same value [{lang}].")
        return 0.40

    # data from chatgpt
    if lang == "English":
        return 0.30
    elif lang == "Chinese":
        return 1.0
    elif lang == "Spanish":
        return 0.35
    elif lang == "French":
        return 0.35
    elif lang == "German":
        return 0.40
    elif lang == "Italian":
        return 0.35
    elif lang == "Japanese":
        return 1.2
    elif lang == "Korean":
        return 1.0
    else:
        return 0.50
