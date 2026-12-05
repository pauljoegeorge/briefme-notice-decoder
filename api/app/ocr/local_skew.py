"""Estimate and correct the predominant text slope inside a retry crop."""

import cv2
import numpy as np
from PIL import Image

from .preprocess import ImageVariant


def _text_pixels(gray: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    # Isolate ink strokes across uneven lighting. Long rules and solid patches
    # otherwise dominate a projection on forms.
    kernel = np.ones((9, 9), np.uint8)
    ink = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, kernel)
    _, mask = cv2.threshold(ink, 30, 255, cv2.THRESH_BINARY)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    width, height, area = stats[:, 2], stats[:, 3], stats[:, 4]
    keep = (width <= 45) & (height <= 40) & (height >= 3) & (area >= 4)
    keep[0] = False
    return np.nonzero(keep[labels])


def straighten_crop(image: Image.Image) -> ImageVariant | None:
    """Horizontal text concentrates into fewer rows when its slope is removed."""
    sample = image.convert("L")
    sample.thumbnail((720, 360))
    y, x = _text_pixels(np.asarray(sample))
    if len(x) < 150 or np.ptp(x) < sample.width * 0.35:
        return None
    # Bound projection work on heavily textured crops.
    step = max(1, (len(x) + 11999) // 12000)
    x = x[::step] - sample.width / 2
    y = y[::step] + sample.width
    angles = np.arange(-12, 13)
    scores = []
    for angle in angles:
        rows = np.rint(y - x * np.tan(np.deg2rad(angle))).astype(int)
        counts = np.bincount(rows).astype(float)
        scores.append(np.dot(counts, counts))
    best = int(np.argmax(scores))
    angle = int(angles[best])
    if abs(angle) < 2 or scores[best] < scores[12] * 1.15:
        return None
    # Shear vertically, preserving x and padding both edges to retain all pixels.
    slope = (
        np.tan(np.deg2rad(angle)) * (image.height / sample.height) / (image.width / sample.width)
    )
    margin = int(np.ceil(abs(slope) * image.width / 2))
    transform = np.float64([[1, 0, 0], [-slope, 1, margin + slope * image.width / 2]])
    upright = cv2.warpAffine(
        np.asarray(image),
        transform,
        (image.width, image.height + 2 * margin),
        borderValue=(255, 255, 255),
    )
    return ImageVariant(Image.fromarray(upright), np.linalg.inv(np.vstack([transform, [0, 0, 1]])))
