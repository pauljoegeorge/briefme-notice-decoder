import logging
from functools import cached_property
from pathlib import Path
from typing import Protocol

import cv2
import numpy as np
from PIL import Image, ImageOps
from rapidocr import EngineType, ModelType, OCRVersion, RapidOCR
from rapidocr.main import RapidOCRError
from rapidocr.utils.output import RapidOCROutput

from .colored_lines import colored_rows
from .local_skew import straighten_crop
from .merge import merge_lines
from .preprocess import deskew_text, rectify_document
from .regions import Box, retry_regions, tilted_regions
from .schemas import OcrLine


class OcrReader(Protocol):
    def read(self, image_path: Path) -> list[OcrLine]: ...


class RapidOcrReader:
    @cached_property
    def engine(self) -> RapidOCR:
        return RapidOCR(
            params={
                "Rec.engine_type": EngineType.ONNXRUNTIME,
                "Rec.lang_type": "japan",
                "Rec.model_type": ModelType.MOBILE,
                "Rec.ocr_version": OCRVersion.PPOCRV4,
            }
        )

    def read(self, image_path: Path) -> list[OcrLine]:
        with Image.open(image_path) as uploaded:
            # Use the same upright orientation that the browser shows for the original photo.
            original = ImageOps.exif_transpose(uploaded).convert("RGB")
        result: RapidOCROutput = self.engine(original)
        # A reliable page outline gives perspective correction; otherwise use OCR line angles.
        corrected = rectify_document(original) or deskew_text(original, result)
        lines = _lines(result, np.eye(3), original.size)
        if corrected is not None:
            corrected_result = self.engine(corrected.image)
            lines = merge_lines(
                lines, _lines(corrected_result, corrected.to_original, original.size)
            )
        for region in retry_regions(original, lines, tuple(tilted_regions(result))):
            lines = merge_lines(lines, self._read_crop(original, region, lines))
        return sorted(lines, key=lambda line: (line.y, line.x))

    def _read_crop(self, original: Image.Image, region: Box, lines: list[OcrLine]) -> list[OcrLine]:
        left, top, right, bottom = region
        source_crop = original.crop((left, top, right, bottom))
        crop = source_crop
        transform = np.float64([[1, 0, left], [0, 1, top], [0, 0, 1]])
        straightened = straighten_crop(crop)
        if straightened is not None:
            crop = straightened.image
            transform = transform @ straightened.to_original
        recovered = _lines(self.engine(crop), transform, original.size)
        recovered.extend(
            self._colored_readings(source_crop, original, left, top, [*lines, *recovered])
        )
        # A line clipped by an internal crop edge is unreliable evidence.
        return [
            line
            for line in recovered
            if (left == 0 or line.x * original.width > left + 2)
            and (top == 0 or line.y * original.height > top + 2)
            and (right == original.width or (line.x + line.width) * original.width < right - 2)
            and (bottom == original.height or (line.y + line.height) * original.height < bottom - 2)
        ]

    def _colored_readings(
        self,
        source_crop: Image.Image,
        original: Image.Image,
        left: int,
        top: int,
        lines: list[OcrLine],
    ) -> list[OcrLine]:
        covered = [
            (
                round(line.x * original.width) - left,
                round(line.y * original.height) - top,
                round((line.x + line.width) * original.width) - left,
                round((line.y + line.height) * original.height) - top,
            )
            for line in lines
        ]
        rows = colored_rows(source_crop, covered)
        if not rows:
            return []
        try:
            readings = self.engine.recognize_txt([row.pixels for row in rows])
        except RapidOCRError:
            logging.getLogger(__name__).warning("No recognition result for supplemental rows")
            return []
        recovered = []
        for row, text, score in zip(rows, readings.txts, readings.scores, strict=True):
            if score < 0.8 or len(text.strip()) < 3:
                continue
            x, y, r, b = row.bounds
            recovered.append(
                OcrLine(
                    text=text,
                    confidence=float(score),
                    x=(left + x) / original.width,
                    y=(top + y) / original.height,
                    width=(r - x) / original.width,
                    height=(b - y) / original.height,
                )
            )
        return recovered


def _lines(result: RapidOCROutput, to_original: np.ndarray, size: tuple[int, int]) -> list[OcrLine]:
    """Map OCR boxes to the original photo and express them as 0–1 UI coordinates."""
    width, height = size
    boxes = result.boxes if result.boxes is not None else ()
    lines: list[OcrLine] = []
    for text, score, box in zip(result.txts or (), result.scores or (), boxes, strict=True):
        # Transform all four corners before taking the enclosing box for the current UI.
        corners = cv2.perspectiveTransform(
            np.asarray(box, dtype=np.float32).reshape(1, 4, 2), to_original
        )[0]
        left, right = np.clip((corners[:, 0].min(), corners[:, 0].max()), 0, width)
        top, bottom = np.clip((corners[:, 1].min(), corners[:, 1].max()), 0, height)
        if right <= left or bottom <= top:
            continue
        lines.append(
            OcrLine(
                text=text,
                confidence=float(score),
                x=float(left / width),
                y=float(top / height),
                width=float((right - left) / width),
                height=float((bottom - top) / height),
            )
        )
    return lines
