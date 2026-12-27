"""Bilingual i18n parity and RTL/LTR toggle tests."""

from __future__ import annotations

from courseapplication.i18n import flatten_keys, get_catalog


def test_en_and_fa_catalogs_have_exact_key_parity():
    """Every translation key must exist in both English and Persian catalogs."""
    en_keys = flatten_keys(get_catalog("en"))
    fa_keys = flatten_keys(get_catalog("fa"))

    missing_in_fa = en_keys - fa_keys
    missing_in_en = fa_keys - en_keys
    assert not missing_in_fa, f"Missing in fa.json: {sorted(missing_in_fa)}"
    assert not missing_in_en, f"Missing in en.json: {sorted(missing_in_en)}"


def test_language_toggle_switches_html_dir_and_lang(client):
    # Default is Persian RTL
    resp_fa = client.get("/")
    assert resp_fa.status_code == 200
    assert b'lang="fa" dir="rtl"' in resp_fa.data

    # Switch to English LTR
    toggle = client.get("/set-lang/en?next=/", follow_redirects=True)
    assert toggle.status_code == 200
    assert b'lang="en" dir="ltr"' in toggle.data

    # Switch back to Persian RTL
    toggle_back = client.get("/set-lang/fa?next=/about", follow_redirects=True)
    assert toggle_back.status_code == 200
    assert b'lang="fa" dir="rtl"' in toggle_back.data
