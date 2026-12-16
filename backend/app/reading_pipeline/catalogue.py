"""The sign catalogue: the classifier's classes plus every Unicode Linear A sign, and the one key
per sign however it is written (AB01, ab001 and AB1 are one sign)."""

import re

from backend.app import tablet_demo
from backend.app.model.correction import CatalogueSign
from backend.app.reading_pipeline.glyphs import _index, _key, glyph


def sign_key(sign: str) -> str:
    """One key per sign however it is written: AB01, ab001 and AB1 are all AB1."""
    sign = re.sub(
        r"^(ab|a)(?=\d)", lambda prefix: prefix.group().upper(), sign.strip(), flags=re.IGNORECASE
    )
    return _key(sign) or sign


def _sigla(key: str) -> str:
    """The dataset's spelling of a sign key: AB signs have two digits (AB1 -> AB01), A signs as they are."""
    return re.sub(r"^AB(\d)(?!\d)", r"AB0\1", key)


def _natural(sign: CatalogueSign) -> list:
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", sign.sign)]


def _preview(sign: str) -> str:
    # Every catalogue sign has a drawing in the corpus or a Unicode character, or both;
    # the endpoint answers 404 for the few with neither and the picker then shows none.
    return f"/glyphs/{sign}/preview.png"


def catalogue() -> list[CatalogueSign]:
    """Signs a correction may propose: the classifier's classes, plus every Unicode Linear A sign."""
    classifier = tablet_demo.active_classifier()
    named = tablet_demo.sign_catalogue(classifier) if classifier else {}
    signs = {
        sign_key(sign): CatalogueSign(
            sign=sign,
            name=entry.get("name") or sign,
            glyph=glyph(sign),
            reading=entry.get("reading") or None,
            preview_url=_preview(sign),
        )
        for sign, entry in named.items()
        if sign != "unidentified"
    }
    for key, character in _index().items():
        signs.setdefault(
            key,
            CatalogueSign(
                sign=_sigla(key),
                name=_sigla(key),
                glyph=character,
                preview_url=_preview(_sigla(key)),
            ),
        )
    return sorted(signs.values(), key=_natural)


def catalogue_spelling(sign: str) -> str:
    """The dataset's spelling of any way of writing a sign (ab1, AB001 -> AB01), without
    checking that the sign exists."""
    return _sigla(sign_key(sign))


def catalogue_sign(proposed: str) -> str | None:
    """The catalogue's own spelling of `proposed` (AB01, ab001 and AB1 are one sign), or None."""
    key = sign_key(proposed)
    return next((sign.sign for sign in catalogue() if sign_key(sign.sign) == key), None)
