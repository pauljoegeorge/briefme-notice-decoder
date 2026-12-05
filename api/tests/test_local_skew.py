import cv2
import numpy as np
import pytest
from PIL import Image, ImageDraw

from app.ocr.local_skew import straighten_crop


@pytest.mark.parametrize("slope", [-0.10, 0.07])
def test_local_tilt_is_removed_and_evidence_maps_back(slope: float) -> None:
    pixels = np.full((220, 540, 3), 255, np.uint8)
    for row in (50, 84, 120):
        for x in range(55, 470, 17):
            y = round(row + slope * (x - 250))
            cv2.putText(pixels, "A", (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1)
    variant = straighten_crop(Image.fromarray(pixels))
    assert variant is not None
    points = np.float32([[[70, 84 + slope * (70 - 250)], [460, 84 + slope * (460 - 250)]]])
    corrected = cv2.perspectiveTransform(points, np.linalg.inv(variant.to_original))
    assert abs(corrected[0, 0, 1] - corrected[0, 1, 1]) < 4
    assert np.allclose(cv2.perspectiveTransform(corrected, variant.to_original), points)


def test_flat_or_blank_crop_keeps_original_pixels() -> None:
    image = Image.new("RGB", (720, 300), "white")
    assert straighten_crop(image) is None
    draw = ImageDraw.Draw(image)
    for row in [80, 100, 120]:
        draw.text((70, row), "Correspondence and notice details " * 3, fill="black")
    assert straighten_crop(image) is None
