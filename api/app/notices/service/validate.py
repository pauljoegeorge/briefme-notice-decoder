from app.ocr.schemas import OcrLine

from ..constants import PHONE_LABEL, TRACKING_LABEL
from ..schemas import ExtractedField
from .layout import adjacent_label


def validate_evidence(
    lines: list[OcrLine], fields: list[ExtractedField]
) -> tuple[list[ExtractedField], bool]:
    """Keep only fields whose value and quote occur on the cited OCR line."""
    valid: list[ExtractedField] = []
    for field in fields:
        if field.source_line >= len(lines) or (
            field.label_line is not None and field.label_line >= len(lines)
        ):
            continue
        if field.label_line is not None:
            patterns = {"Phone": PHONE_LABEL, "Tracking number": TRACKING_LABEL}
            pattern = patterns.get(field.label)
            if (
                pattern is None
                or adjacent_label(lines, field.source_line, pattern) != field.label_line
            ):
                continue
        line = lines[field.source_line]
        if field.source_quote in line.text and field.value in field.source_quote:
            valid.append(field)
    return valid, len(valid) != len(fields)
