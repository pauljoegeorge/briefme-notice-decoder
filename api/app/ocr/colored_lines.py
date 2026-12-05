"""Recover curved rows of colored print in a selected full-resolution crop."""

from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image


@dataclass(frozen=True)
class PrintedRow:
    pixels: np.ndarray
    bounds: tuple[int, int, int, int]


def _ink_mask(image: Image.Image) -> np.ndarray | None:
    rgb = np.asarray(image)
    hue, saturation, _ = cv2.split(cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    strokes = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, np.ones((9, 9), np.uint8))
    samples = hue[(saturation > 60) & (strokes > 25)]
    if samples.size < 150:
        return None
    dominant = np.bincount(samples, minlength=180).argmax()
    distance = np.abs(hue.astype(int) - dominant)
    mask = ((np.minimum(distance, 180 - distance) <= 9) & (saturation > 60)).astype(np.uint8)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    # Exclude large solid shapes and page backgrounds.
    keep = (stats[:, 2] < 90) & (stats[:, 3] < 90) & (stats[:, 4] > 5)
    keep[0] = False
    return keep[labels].astype(np.uint8) * 255


def _flatten(ink: np.ndarray) -> np.ndarray:
    height, width = ink.shape
    centers = np.arange(16, width, 32)
    medians = []
    for x in centers:
        ys = np.nonzero(ink[:, max(0, x - 20) : x + 20])[0]
        medians.append(float(np.median(ys)) if ys.size else height / 2)
    xs, ys = np.meshgrid(
        np.arange(width, dtype=np.float32), np.arange(height + 24, dtype=np.float32)
    )
    offsets = np.interp(xs[0], centers, medians).astype(np.float32) - height / 2 - 12
    flat = cv2.remap(ink, xs, ys + offsets, cv2.INTER_LINEAR)
    x, y, w, h = cv2.boundingRect(flat)
    padded = cv2.copyMakeBorder(flat[y : y + h, x : x + w], 3, 3, 4, 4, cv2.BORDER_CONSTANT)
    return cv2.cvtColor(255 - padded, cv2.COLOR_GRAY2BGR)


def colored_rows(image: Image.Image, covered: list[tuple[int, int, int, int]]) -> list[PrintedRow]:
    mask = _ink_mask(image)
    if mask is None:
        return []
    grouped = cv2.dilate(mask, np.ones((1, 25), np.uint8))
    contours, _ = cv2.findContours(grouped, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    rows = []
    for contour in sorted(contours, key=cv2.contourArea, reverse=True):
        x, y, w, h = cv2.boundingRect(contour)
        if w < 110 or h < 9 or w < h * 3 or h > 200:
            continue
        if any(
            min(x + w, r) - max(x, left) > w * 0.75 and min(y + h, b) - max(y, t) > h * 0.65
            for left, t, r, b in covered
        ):
            continue
        ink = np.zeros((h, w), np.uint8)
        cv2.drawContours(ink, [contour], 0, 255, -1, offset=(-x, -y))
        ink &= mask[y : y + h, x : x + w]
        left, top, width, height = cv2.boundingRect(ink)
        if width < 100 or np.count_nonzero(ink) < 0.045 * width * height:
            continue
        bounds = (x + left, y + top, x + left + width, y + top + height)
        rows.append(PrintedRow(_flatten(ink), bounds))
        if len(rows) == 6:
            break
    return rows
