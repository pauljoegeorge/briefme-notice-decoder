from collections.abc import Iterator
from re import Match, Pattern

from app.ocr.merge import normalized
from app.ocr.schemas import OcrLine

from ..constants import (
    FIELD_PATTERNS,
    MIN_PHONE_DIGITS,
    PHONE_LABEL,
    PHONE_LIST_SEPARATOR,
    TRACKING_LABEL,
)
from ..schemas import ExtractedField, FieldLabel
from .layout import adjacent_label


def _matches(
    lines: list[OcrLine], index: int, label: FieldLabel, pattern: Pattern[str]
) -> Iterator[tuple[Match[str], int | None]]:
    text = lines[index].text
    previous_end: int | None = None
    context: int | None = None
    for match in pattern.finditer(text):
        if label not in ("Phone", "Tracking number"):
            yield match, None
            continue
        phone = label == "Phone"
        if phone and sum(c.isdecimal() for c in match.group()) < MIN_PHONE_DIGITS:
            continue
        prefix = text[: match.start()]
        label_pattern = PHONE_LABEL if phone else TRACKING_LABEL
        if label_pattern.search(prefix):
            context = None
        elif (
            phone
            and previous_end is not None
            and PHONE_LIST_SEPARATOR.fullmatch(prefix[previous_end:])
        ):
            yield match, context
            previous_end = match.end()
            continue
        else:
            suffix = text[match.end() :].strip()
            if prefix.strip() or (suffix and not (phone and PHONE_LIST_SEPARATOR.match(suffix))):
                continue
            context = adjacent_label(lines, index, label_pattern)
            if context is None:
                continue
        previous_end = match.end()
        yield match, context


def extract_fields(lines: list[OcrLine]) -> list[ExtractedField]:
    fields: list[ExtractedField] = []
    for index, line in enumerate(lines):
        for label, pattern in FIELD_PATTERNS.items():
            for match, context in _matches(lines, index, label, pattern):
                value = match.group()
                uncertain = any(
                    normalized(value) not in {normalized(m.group()) for m in pattern.finditer(alt)}
                    for alt in line.alternatives
                )
                confidence = line.confidence
                if context is not None:
                    confidence = min(confidence, lines[context].confidence)
                    uncertain |= bool(lines[context].alternatives)
                fields.append(
                    ExtractedField(
                        label=label,
                        value=value,
                        source_line=index,
                        source_quote=line.text,
                        label_line=context,
                        confidence=round(confidence, 2),
                        needs_verification=uncertain or confidence < 0.65,
                    )
                )
                if len(fields) == 24:
                    return fields
    return fields
