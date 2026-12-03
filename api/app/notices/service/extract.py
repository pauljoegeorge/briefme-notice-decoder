from app.ocr.schemas import OcrLine

from ..constants import FIELD_PATTERNS, MIN_PHONE_DIGITS, PHONE_LABEL, PHONE_LIST_SEPARATOR
from ..schemas import ExtractedField


def extract_fields(lines: list[OcrLine]) -> list[ExtractedField]:
    fields: list[ExtractedField] = []
    for index, line in enumerate(lines):
        for label, pattern in FIELD_PATTERNS.items():
            previous_phone_end = None
            for match in pattern.finditer(line.text):
                value = match.group()
                if label == "Phone":
                    if sum(char.isdecimal() for char in value) < MIN_PHONE_DIGITS:
                        continue
                    if not _has_phone_context(line.text, match.start(), previous_phone_end):
                        continue
                    previous_phone_end = match.end()
                fields.append(
                    ExtractedField(
                        label=label,
                        value=value,
                        source_line=index,
                        source_quote=line.text,
                        confidence=round(line.confidence, 2),
                    )
                )
    return fields[:24]


def _has_phone_context(text: str, start: int, previous_end: int | None) -> bool:
    if PHONE_LABEL.search(text[:start]):
        return True
    return previous_end is not None and bool(
        PHONE_LIST_SEPARATOR.fullmatch(text[previous_end:start])
    )
