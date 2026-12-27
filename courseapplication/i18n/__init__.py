"""Lightweight, zero-dependency bilingual (Persian/English) i18n engine."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from flask import Flask, current_app, has_request_context, request, session

SUPPORTED_LANGUAGES: tuple[str, ...] = ("fa", "en")
I18N_DIR = Path(__file__).resolve().parent

_CATALOGS: dict[str, dict[str, Any]] = {}
_CATALOG_MTIMES: dict[str, float] = {}


def _load_catalogs() -> dict[str, dict[str, Any]]:
    """Load JSON translation catalogs and hot-reload automatically if edited on disk."""
    for lang in SUPPORTED_LANGUAGES:
        path = I18N_DIR / f"{lang}.json"
        mtime = path.stat().st_mtime
        if lang not in _CATALOGS or _CATALOG_MTIMES.get(lang) != mtime:
            with path.open("r", encoding="utf-8") as fh:
                _CATALOGS[lang] = json.load(fh)
            _CATALOG_MTIMES[lang] = mtime
    return _CATALOGS


def get_catalog(lang: str) -> dict[str, Any]:
    """Return raw translation dictionary for a supported language."""
    catalogs = _load_catalogs()
    return catalogs.get(lang, catalogs["en"])


def flatten_keys(data: dict[str, Any], prefix: str = "") -> set[str]:
    """Return dotted key paths for parity validation in automated tests."""
    keys: set[str] = set()
    for key, value in data.items():
        full_key = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            keys.update(flatten_keys(value, full_key))
        else:
            keys.add(full_key)
    return keys


def get_locale() -> str:
    """Resolve active locale from query param, session, or app default."""
    default_lang = "fa"
    if current_app:
        default_lang = current_app.config.get("DEFAULT_LANG", "fa")

    if has_request_context():
        query_lang = request.args.get("lang")
        if query_lang in SUPPORTED_LANGUAGES:
            return query_lang
        sess_lang = session.get("lang")
        if sess_lang in SUPPORTED_LANGUAGES:
            return sess_lang

    return default_lang if default_lang in SUPPORTED_LANGUAGES else "fa"


def set_locale(lang: str) -> str:
    """Persist selected language in user session if supported."""
    chosen = lang if lang in SUPPORTED_LANGUAGES else "fa"
    session["lang"] = chosen
    return chosen


def is_rtl(lang: str | None = None) -> bool:
    """Return True when the active or provided language uses right-to-left layout."""
    active = lang or get_locale()
    return active == "fa"


def _lookup(catalog: dict[str, Any], key: str) -> str | None:
    """Traverse a dotted key path inside a nested dictionary."""
    node: Any = catalog
    for part in key.split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return None
    return node if isinstance(node, str) else None


def t(key: str, lang: str | None = None, **kwargs: Any) -> str:
    """Translate a dotted key using the active locale with fallback to English."""
    active = lang or get_locale()
    catalogs = _load_catalogs()
    value = _lookup(catalogs.get(active, {}), key)
    if value is None:
        value = _lookup(catalogs.get("en", {}), key)
    if value is None:
        return key
    if kwargs:
        try:
            return value.format(**kwargs)
        except (KeyError, ValueError):
            return value
    return value


def format_day(day_key: str, lang: str | None = None) -> str:
    """Return localized weekday name."""
    return t(f"days.{day_key.lower()}", lang=lang)


def format_role(role_key: str, lang: str | None = None) -> str:
    """Return localized role label."""
    return t(f"roles.{role_key.lower()}", lang=lang)


def format_status(status_key: str, lang: str | None = None) -> str:
    """Return localized enrollment status label."""
    return t(f"status.{status_key.lower()}", lang=lang)


def format_content_type(content_type: str, lang: str | None = None) -> str:
    """Return localized course content type label."""
    return t(f"content_types.{content_type.lower()}", lang=lang)


def init_i18n(app: Flask) -> None:
    """Register Jinja context processors and template globals for i18n."""
    _load_catalogs()

    @app.context_processor
    def inject_i18n() -> dict[str, Any]:
        lang = get_locale()
        return {
            "t": t,
            "current_lang": lang,
            "is_rtl": is_rtl(lang),
            "format_day": format_day,
            "format_role": format_role,
            "format_status": format_status,
            "format_content_type": format_content_type,
        }
