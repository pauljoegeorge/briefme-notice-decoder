"""Find dense blocks of missed print, including widely spaced or sloped rows."""

import cv2
import numpy as np


def unread_blocks(mask: np.ndarray) -> list[tuple[int, int, int, int]]:
    # Use the residual ink mask at a bounded scale. Group neighboring glyphs before
    # measuring the block so long lines and dense paragraphs survive line-size filters.
    scale = min(1.0, 1000 / max(mask.shape))
    size = (max(1, round(mask.shape[1] * scale)), max(1, round(mask.shape[0] * scale)))
    ink = cv2.resize(mask, size, interpolation=cv2.INTER_AREA)
    _, binary = cv2.threshold(ink, 35, 255, cv2.THRESH_BINARY)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(binary)
    widths, heights, areas = stats[:, 2], stats[:, 3], stats[:, 4]
    glyph = (widths <= 42) & (heights >= 2) & (heights <= 32) & (areas >= 3)
    glyph[0] = False
    glyphs = np.uint8(glyph[labels]) * 255
    groups = cv2.dilate(glyphs, np.ones((13, 25), np.uint8))
    contours, _ = cv2.findContours(groups, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    ranked = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if w < 55 or h < 17 or w < h or h > 300:
            continue
        count = cv2.countNonZero(glyphs[y : y + h, x : x + w])
        if count < 110 or not 0.04 <= count / (w * h) <= 0.55:
            continue
        ranked.append((count, (x, y, x + w, y + h)))
    return [tuple(round(v / scale) for v in box) for _, box in sorted(ranked, reverse=True)[:8]]
