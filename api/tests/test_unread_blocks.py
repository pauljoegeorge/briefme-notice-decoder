import cv2
import numpy as np
import pytest
from PIL import Image

from app.ocr.colored_lines import colored_rows
from app.ocr.regions import retry_regions


@pytest.mark.parametrize("y", [130, 750, 1390])
def test_dense_unread_block_gets_a_retry_despite_competing_tilt(y: int) -> None:
    pixels = np.full((1600, 1600, 3), 255, np.uint8)
    for dy in (0, 32, 64):
        for x in range(190, 1250, 24):
            baseline = round(y + dy - 0.05 * (x - 190))
            cv2.putText(pixels, "A", (x, baseline), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 0, 0), 2)
    regions = retry_regions(Image.fromarray(pixels), [], tilted=((35, 45, 220, 76),))
    assert len(regions) <= 2
    assert any(
        left <= 190 and t <= y - 70 and r >= 1250 and b >= y + 64 for left, t, r, b in regions
    )


@pytest.mark.parametrize("color", [(185, 35, 30), (30, 65, 190)])
def test_curved_colored_row_keeps_its_bounds_and_skips_covered_text(
    color: tuple[int, int, int],
) -> None:
    pixels = np.full((200, 680, 3), 255, np.uint8)
    for x in range(70, 600, 18):
        y = round(60 + 0.0006 * (x - 330) ** 2)
        cv2.putText(pixels, "A", (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
    image = Image.fromarray(pixels)
    (row,) = colored_rows(image, [])
    x, y, r, b = row.bounds
    assert 65 <= x <= 75 and 575 < r <= 620 and y < 60 and b > 90
    assert row.pixels.shape[0] < b - y
    assert colored_rows(image, [(0, 0, 680, 200)]) == []
