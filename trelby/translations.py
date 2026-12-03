"""Translation related functions"""

import gettext
import os
import re

import trelby

_current_language = "es"


def get_current_language():
    return _current_language


def read_saved_language(conf_filename):
    if not conf_filename or not os.path.isfile(conf_filename):
        return None
    try:
        with open(conf_filename, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                if line.startswith("Language:"):
                    val = line.split(":", 1)[1].strip()
                    if val:
                        return val
    except OSError:
        return None
    return None


def trelby_translations_load(language=None):
    """load translations"""
    global _current_language

    localedir = os.path.join(os.path.dirname(trelby.__file__), "locales")
    available = {
        entry
        for entry in os.listdir(localedir)
        if os.path.isdir(os.path.join(localedir, entry))
    }

    raw_lang = (
        language
        or os.environ.get("TRELBY_LANG")
        or os.environ.get("LC_ALL")
        or os.environ.get("LC_MESSAGES")
        or os.environ.get("LANG")
        or "es"
    )

    candidate = raw_lang.split(".")[0].split("@")[0]
    base_language = re.split(r"[^a-zA-Z]", candidate)[0]

    if candidate in available:
        resolved = candidate
    elif base_language in available:
        resolved = base_language
    elif "es" in available:
        resolved = "es"
    else:
        resolved = "en"

    trans = gettext.translation("trelby", localedir=localedir, languages=[resolved])
    trans.install()
    _current_language = resolved

    return trans.gettext
