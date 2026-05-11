import gettext
import os
import threading
from collections.abc import Callable
from pathlib import Path

from leettools.common.logging import logger
from leettools.common.singleton_meta import SingletonMeta

_script_dir = Path(__file__).resolve().parent
_repo_locales_dir = _script_dir.parents[1] / "i18n" / "locales"
_bundled_locales_dir = _script_dir / "locales"


def resolve_locales_dir() -> Path:
    """Resolve the locale catalog directory.

    Resolution order:
    1. `LEETTOOLS_I18N_LOCALES_DIR` when explicitly configured.
    2. Repo-local catalogs under `src/leettools/i18n/locales`.
    3. Bundled fallback under `leettools.common.i18n.locales`.
    """
    configured_dir = os.environ.get("LEETTOOLS_I18N_LOCALES_DIR")
    if configured_dir:
        return Path(configured_dir).expanduser().resolve()
    if _repo_locales_dir.exists():
        return _repo_locales_dir
    return _bundled_locales_dir


class SingletonMetaTranslation(SingletonMeta):
    _lock: threading.Lock = threading.Lock()


class Translator(metaclass=SingletonMetaTranslation):
    def __init__(self):
        if not hasattr(self, "initialized"):  # This ensures __init__ is only called once
            self.initialized = True
            self.locales_dir = str(resolve_locales_dir())
            self.default_language = "en"
            self.translation_cache: dict[str, Callable[[str], str]] = {}

    def get_translator(self, lang: str | None = None) -> Callable[[str], str]:
        if lang is None:
            lang = self.default_language

        # Normalize locale code (e.g., en-US -> en, zh-CN -> zh)
        lang = lang.split("-")[0]

        if lang in self.translation_cache:
            logger().noop(f"Translator cache hit for language: {lang}", noop_lvl=4)
            return self.translation_cache[lang]

        locale_path = os.path.join(self.locales_dir, lang, "LC_MESSAGES", "messages.mo")
        if not os.path.exists(locale_path):
            logger().warning(
                f"Translation file not found for language: {lang}. "
                f"Using default language: {self.default_language}."
            )
            lang = self.default_language

        if lang not in self.translation_cache:
            logger().noop(f"Translator cache miss for language: {lang}", noop_lvl=2)
            translator: gettext.NullTranslations = gettext.translation(
                "messages",
                localedir=str(self.locales_dir),
                languages=[lang],
                fallback=True,
            )
            self.translation_cache[lang] = translator.gettext
            logger().noop(f"Translator cache set for language: {lang}", noop_lvl=2)
        else:
            logger().noop(f"Translator cache hit for language: {lang}", noop_lvl=3)

        return self.translation_cache[lang]


# Create a global _ function as a marker for the translator targets
def _(*args, **kwargs):
    # Get the default translator for intitial values
    translate = Translator().get_translator()
    return translate(*args, **kwargs)
