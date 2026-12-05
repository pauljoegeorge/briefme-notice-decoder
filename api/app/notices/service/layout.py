import re

from app.ocr.schemas import OcrLine


def _next_to(label: OcrLine, value: OcrLine) -> bool:
    h = min(label.height, value.height)
    right_gap = value.x - (label.x + label.width)
    below_gap = value.y - (label.y + label.height)
    same_row = abs(value.y + value.height / 2 - label.y - label.height / 2) <= h * 0.45
    return (same_row and -0.003 <= right_gap <= 0.055) or (
        abs(value.x - label.x) <= 0.025 and -0.002 <= below_gap <= min(h, 0.035)
    )


def adjacent_label(lines: list[OcrLine], index: int, pattern: re.Pattern[str]) -> int | None:
    neighbors = [i for i, line in enumerate(lines) if i != index and _next_to(line, lines[index])]
    if len(neighbors) != 1:
        return None
    label = neighbors[0]
    if not pattern.fullmatch(lines[label].text.strip()):
        return None
    # Multiple distinct numeric cells beside the same label are ambiguous.
    if any(
        i != index and any(c.isdecimal() for c in line.text) and _next_to(lines[label], line)
        for i, line in enumerate(lines)
    ):
        return None
    return label
