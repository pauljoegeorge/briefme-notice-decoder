"""Choose a bounded number of original-resolution regions for small-print OCR."""

import cv2
import numpy as np
from PIL import Image
from rapidocr.utils.output import RapidOCROutput

from .blocks import unread_blocks
from .schemas import OcrLine

Box = tuple[int, int, int, int]
MAX_REGIONS = 2


def _unread_regions(image: Image.Image, lines: list[OcrLine]) -> list[Box]:
    # Search at detector scale. Suppress known lines before grouping nearby glyphs.
    width, height = image.size
    scale = min(1.0, 2000 / max(image.size))
    sample = image.resize((max(1, round(width * scale)), max(1, round(height * scale))))
    gray = np.asarray(sample.convert("L"))
    ink = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, np.ones((7, 7), np.uint8))
    mask = cv2.threshold(ink, 35, 255, cv2.THRESH_BINARY)[1]
    for line in lines:
        x, y = round(line.x * sample.width), round(line.y * sample.height)
        w, h = round(line.width * sample.width), round(line.height * sample.height)
        mask[max(0, y - 2) : y + h + 2, max(0, x - 2) : x + w + 2] = 0
    groups = cv2.dilate(mask, np.ones((3, 9), np.uint8))
    contours, _ = cv2.findContours(groups, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if 5 <= h <= 32 and 3 * h <= w <= 600:
            density = cv2.countNonZero(mask[y : y + h, x : x + w]) / (w * h)
            if 0.08 <= density <= 0.65:
                boxes.append((x, y, w, h))
    blocks = unread_blocks(mask)
    return [tuple(round(v / scale) for v in bounds) for bounds in blocks] + [
        tuple(round(v / scale) for v in (x, y, x + w, y + h))
        for x, y, w, h in sorted(boxes, key=lambda box: box[2], reverse=True)[:32]
    ]


def tilted_regions(result: RapidOCROutput) -> list[Box]:
    """Find long, oblique text even when its enclosing rectangle looks tall."""
    if result.boxes is None or result.scores is None:
        return []
    candidates: list[tuple[float, Box]] = []
    for box, confidence in zip(result.boxes, result.scores, strict=True):
        dx, dy = box[1] - box[0]
        if dx < 80 or not 0.035 <= abs(dy / dx) <= 0.22 or confidence >= 0.96:
            continue
        left, top = np.floor(np.min(box, axis=0)).astype(int)
        right, bottom = np.ceil(np.max(box, axis=0)).astype(int)
        candidates.append((float(confidence), (int(left), int(top), int(right), int(bottom))))
    return [bounds for _, bounds in sorted(candidates)]


def retry_regions(
    image: Image.Image, lines: list[OcrLine], tilted: tuple[Box, ...] = ()
) -> list[Box]:
    width, height = image.size
    if width <= 720 and height <= 300:
        return []
    # Reserve an opportunity for both a weak tilted line and completely missed text.
    unread = _unread_regions(image, lines)
    candidates = [*unread[:1], *tilted[:1], *unread[1:], *tilted[1:]]
    for line in sorted(lines, key=lambda item: item.confidence):
        if line.height * height * min(1, 2000 / max(image.size)) <= 16 or line.confidence < 0.75:
            candidates.append(
                (
                    int(line.x * width),
                    int(line.y * height),
                    round((line.x + line.width) * width),
                    round((line.y + line.height) * height),
                )
            )
    regions: list[Box] = []
    for left, top, right, bottom in candidates:
        if any(x <= left and y <= top and r >= right and b >= bottom for x, y, r, b in regions):
            continue
        if right - left > 2600 or bottom - top > 900:
            continue
        cx, cy = (left + right) // 2, (top + bottom) // 2
        half_width = max(360, (right - left) // 2 + 40)
        regions.append(
            (
                max(0, cx - half_width),
                max(0, min(top - 32, cy - 150)),
                min(width, cx + half_width),
                min(height, max(bottom + 32, cy + 150)),
            )
        )
        if len(regions) == MAX_REGIONS:
            break
    return regions
