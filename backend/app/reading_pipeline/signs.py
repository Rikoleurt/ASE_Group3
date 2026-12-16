"""From detected signs to a reading: each sign's role and description, the lines in reading
order, the transliteration and the fraction formulas. Used for uploads, corpus tablets and
corrected copies alike."""

from collections import Counter

from backend.app.model.analysis import Box, DetectedSign, FractionTerm, Line
from backend.app.model.analysis import Formula as FormulaModel
from backend.app.reading_pipeline.formula import Formula, Term, find_formulas, fmt
from backend.app.reading_pipeline.glyphs import glyph
from backend.app.reading_pipeline.lines import group_lines
from backend.app.reading_pipeline.transliterate import line_text, meaning

from la import values


def read_signs(
    signs: list[DetectedSign],
    trained: bool = True,
    grouped: list[list[DetectedSign]] | None = None,
    marks: dict[int, dict] | None = None,
) -> dict:
    """Reading order, lines, transliteration and fraction formulas for a tablet's signs.

    Used for the model's signs and for corrected boxes (#83). Fills in each sign's line,
    order and meaning, and returns the AnalysisResult fields that depend on the signs.
    `grouped` gives the lines in reading order when a scholar set it by hand; `marks` (sign id ->
    epigraphic marks) decorate the transliteration (workbench, story F)."""
    # Reading order, transliteration and fractions only mean something for Linear A signs.
    if grouped is None:
        grouped = group_lines(signs) if trained else [signs] if signs else []
    for number, line in enumerate(grouped):
        for position, sign in enumerate(line):
            sign.line, sign.order = number, position
    lines = [_line(number, line, marks) for number, line in enumerate(grouped)] if trained else []
    formulas = find_formulas(grouped) if trained else []
    by_id = {sign.id: sign for sign in signs}
    if trained:
        for sign in signs:
            sign.meaning = meaning(sign)
        for formula in formulas:
            word = "grand total (PO-TO-KU-RO)" if formula.kind == "grand_total" else "total (KU-RO)"
            for sign_id in formula.marker_ids:
                by_id[sign_id].meaning = word
    return dict(
        symbol_interpretation=" / ".join(line.text for line in lines) or _fallback(signs),
        summary=_summary(signs, trained, formulas),
        signs=[sign for line in grouped for sign in line],
        lines=lines,
        formulas=[_formula(formula, by_id) for formula in formulas],
    )


def describe_sign(sign: str | None, catalogue: dict) -> dict:
    """Label, reading, role and glyph of a sign ID, as the reader names it; for corrected boxes."""
    if sign is None:
        return dict(sign=None, label="Unnamed sign", reading=None, role="unknown", glyph=None)
    entry = catalogue.get(sign, {})
    return dict(
        sign=sign,
        label=entry.get("name") or sign,
        reading=entry.get("reading"),
        role=role_of(sign, entry.get("reading"), entry.get("roles") or []),
        glyph=glyph(sign),
    )


def _fallback(signs: list[DetectedSign]) -> str:
    return ", ".join(sign.label for sign in signs) or "No signs found"


def _line(number: int, line: list[DetectedSign], marks: dict[int, dict] | None = None) -> Line:
    text, gloss = line_text(line, marks)
    return Line(index=number, sign_ids=[sign.id for sign in line], text=text, gloss=gloss)


def _formula(formula: Formula, by_id: dict[int, DetectedSign]) -> FormulaModel:
    boxes = [by_id[sign_id].box for sign_id in formula.sign_ids]
    left, top = min(b.x for b in boxes), min(b.y for b in boxes)
    right, bottom = max(b.x + b.w for b in boxes), max(b.y + b.h for b in boxes)
    total = formula.total_value
    return FormulaModel(
        kind=formula.kind,
        lines=formula.lines,
        sign_ids=formula.sign_ids,
        marker_ids=formula.marker_ids,
        box=Box(x=left, y=top, w=right - left, h=bottom - top),
        entries=[_term(term) for term in formula.entries],
        total=[_term(term) for term in formula.total],
        entries_sum=fmt(formula.entries_sum),
        total_value=fmt(total) if formula.kind != "group" else None,
        verdict=formula.verdict,
        difference=fmt(formula.difference) if formula.difference is not None else None,
        carried=formula.carried,
        tentative=formula.tentative,
        steps=formula.steps(),
        note=formula.note(),
    )


def _term(term: Term) -> FractionTerm:
    return FractionTerm(
        id=term.id,
        sign=term.sign,
        label=term.label,
        glyph=glyph(term.sign),
        value=fmt(term.value),
        tentative=term.tentative,
        line=term.line,
    )


def _summary(signs: list[DetectedSign], trained: bool, formulas: list[Formula]) -> str:
    if not trained:
        return (
            f"{len(signs)} objects found by a generic model: "
            "the Linear A sign reader is not installed (python scripts/fetch_models.py)."
        )
    if not signs:
        return "No signs found on this image."
    roles = Counter(sign.role or "unknown" for sign in signs)
    parts = ", ".join(
        f"{count} {role}{'s' if count > 1 else ''}" for role, count in roles.most_common()
    )
    found = f"{len(signs)} sign{'s' if len(signs) > 1 else ''} found: {parts}."
    checks = {
        "balances": "the fractions balance",
        "mismatch": "the fractions are off by {difference}",
        "incomplete": "a fraction sign has no agreed value, so it cannot be checked",
        "no_fractions": "it has no fractions to check",
    }
    for formula in formulas:
        if formula.kind != "group":
            check = checks[formula.verdict].format(difference=fmt(formula.difference))
            found += f" KU-RO total found: {check}."
    return found


def sign_from_prediction(prediction: dict, catalogue: dict) -> DetectedSign:
    """A sign the reader detected, named by its best candidate."""
    candidates = prediction.get("candidates") or []
    top = candidates[0] if candidates else None
    entry = catalogue.get(top["sign"], {}) if top else {}
    return DetectedSign(
        id=prediction["id"],
        sign=top["sign"] if top else None,
        label=prediction["label"],
        reading=entry.get("reading"),
        role=role_of(top["sign"], entry.get("reading"), top["roles"]) if top else None,
        confidence=prediction["confidence"],
        detection_confidence=prediction.get("detectionConfidence", prediction["confidence"]),
        box=prediction["box"],
        candidates=candidates,
        crop=prediction["imageUrl"],
        shape_guesses=prediction.get("shapeGuesses"),
        glyph=glyph(top["sign"]) if top else None,
    )


def role_of(sign: str | None, reading: str | None, roles: list[str]) -> str:
    """One role per sign. The catalogue lists every role a sign has had in the corpus
    (most syllabograms are also listed as logograms), so the sign itself decides."""
    if sign in values.KNOWN_VALUES or sign in values.OPEN_SIGNS:
        return "fraction"  # including combinations such as A717 (DD), catalogued as a syllabogram
    if reading:
        # ku, pa3 / VIN; a mixed reading (ni FIC) is a syllable where the catalogue allows it.
        syllable = any(word.islower() for word in reading.split())
        logogram = any(not word.islower() for word in reading.split())
        return (
            "syllabogram" if syllable and (not logogram or "syllabogram" in roles) else "logogram"
        )
    for role in ("fraction", "transaction", "logogram", "syllabogram"):
        if role in roles:
            return role
    return "unknown"
