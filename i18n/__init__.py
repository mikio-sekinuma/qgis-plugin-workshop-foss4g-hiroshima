"""Tiny translation helper.

Looks up an English string in a JSON dictionary (one file per language).
No QGIS dependency, so it is easy to test. The caller picks the language.
"""

import json
import os

# Loaded translations (English -> translated text). Empty means "use English".
_translations: dict[str, str] = {}


def load(locale: str) -> None:
    """Load `<locale>.json` from this folder.

    A QGIS locale can be "ja" or "ja_JP", so try the full name first, then the
    language only ("ja"). If no file matches, translations stay empty.
    """
    global _translations
    here = os.path.dirname(__file__)
    candidates = [locale]
    lang = locale.split("_")[0]
    if lang != locale:
        candidates.append(lang)
    for name in candidates:
        path = os.path.join(here, f"{name}.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                _translations = json.load(f)
            return
    _translations = {}


def tr(message: str) -> str:
    """Return the translation of `message`, or `message` itself if there is none.

    Missing keys are stored as "", so an empty value also falls back to English.
    Put placeholders in the text and format at the call site,
    e.g. tr("count: {}").format(n).
    """
    return _translations.get(message) or message
