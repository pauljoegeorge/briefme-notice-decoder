"""Reconcile readings in upright original-photo coordinates."""

import unicodedata

from .schemas import OcrLine


def normalized(text: str) -> str:
    return "".join(unicodedata.normalize("NFKC", text).split())


def _overlap(first: OcrLine, second: OcrLine) -> float:
    width = min(first.x + first.width, second.x + second.width) - max(first.x, second.x)
    height = min(first.y + first.height, second.y + second.height) - max(first.y, second.y)
    intersection = max(0, width) * max(0, height)
    union = first.width * first.height + second.width * second.height - intersection
    return intersection / union if union else 0.0


def merge_lines(lines: list[OcrLine], candidates: list[OcrLine]) -> list[OcrLine]:
    merged = list(lines)
    for candidate in candidates:
        matches = [(i, _overlap(line, candidate)) for i, line in enumerate(merged)]
        index, overlap = max(matches, key=lambda pair: pair[1], default=(-1, 0.0))
        if overlap < 0.45:
            merged.append(candidate)
            continue
        current = merged[index]
        best = max((current, candidate), key=lambda line: line.confidence)
        readings = [current.text, *current.alternatives, candidate.text]
        alternatives = list(
            dict.fromkeys(t for t in readings if normalized(t) != normalized(best.text))
        )
        merged[index] = best.model_copy(update={"alternatives": alternatives})
    return merged
