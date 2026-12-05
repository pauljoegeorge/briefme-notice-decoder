from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from app.notices.service import NoticeAnalyzer
from app.notices.service.extract import extract_fields
from app.ocr.merge import merge_lines
from app.ocr.preprocess import rectify_document
from app.ocr.regions import retry_regions
from app.ocr.schemas import OcrLine


def line(text: str, x: float = 0.1, y: float = 0.1, confidence: float = 0.95) -> OcrLine:
    return OcrLine(text=text, x=x, y=y, width=0.12, height=0.03, confidence=confidence)


@pytest.mark.parametrize(("x", "y"), [(0.23, 0.1), (0.1, 0.14)])
def test_adjacent_phone_keeps_both_evidence_lines(x: float, y: float) -> None:
    lines = [line("お問合せ先"), line("0120-123-456", x, y)]
    (field,) = extract_fields(lines)
    assert (field.source_line, field.label_line, field.source_quote) == (1, 0, "0120-123-456")


def test_ambiguous_layout_and_wrong_labels() -> None:
    number = line("0120-123-456", 0.23)
    assert not extract_fields([line("電話"), line("発店コード", 0.23, 0.065), number])
    assert not extract_fields([line("発店コード"), number])
    assert not extract_fields([line("電話"), line("0120-123-456", 0.65)])


def test_tracking_number_needs_its_own_label() -> None:
    lines = [line("お問合せ伝票番号"), line("4082-7149-9742", 0.23)]
    (field,) = extract_fields(lines)
    assert (field.label, field.label_line) == ("Tracking number", 0)
    assert extract_fields([line("伝票番号4082-7149-9742")])[0].label == "Tracking number"
    assert not extract_fields([line("発店コード 4082-7149-9742")])


def test_conflicting_digits_survive_repeated_merge() -> None:
    readings = merge_lines(
        [line("受付日2025年12月5日", confidence=0.8)], [line("受付日2026年12月5日")]
    )
    merged = merge_lines(readings, [line("受付日 2026年12月5日"), line("配達", y=0.8)])
    assert len(merged) == 2
    (field,) = extract_fields(merged)
    assert field.value == "2026年12月5日"
    assert field.needs_verification
    assert merged[0].alternatives == ["受付日2025年12月5日"]


@pytest.mark.parametrize(
    ("lines", "risk"),
    [
        ([line("部分のみ")], "unsure"),
        ([line("再配達", confidence=0.52)], "unsure"),
        ([line("再配達").model_copy(update={"alternatives": ["裁判所"]})], "legal"),
    ],
)
def test_routes_partial_and_alternate_readings(
    tmp_path: Path, lines: list[OcrLine], risk: str
) -> None:
    path = tmp_path / "notice.png"
    Image.new("RGB", (40, 40)).save(path)

    class Reader:
        def read(self, image_path: Path) -> list[OcrLine]:
            return lines

    assert NoticeAnalyzer(Reader()).analyze(path).risk == risk


@pytest.mark.parametrize("row", [80, 510, 900])
def test_retries_unboxed_text_anywhere(row: int) -> None:
    image = Image.new("RGB", (2100, 1000), "white")
    ImageDraw.Draw(image).text((900, row), "Important small print", fill="black")
    regions = retry_regions(image, [])
    assert any(x < 900 < right and y <= row < bottom for x, y, right, bottom in regions)


def test_skips_straight_frame_filling_page() -> None:
    image = Image.new("RGB", (1200, 900), "gray")
    ImageDraw.Draw(image).rectangle((90, 60, 1110, 840), fill="white")
    assert rectify_document(image) is None


def test_caps_crop_work_on_dense_notice() -> None:
    image = Image.new("RGB", (2400, 2400), "white")
    lines = [line("small", y=i / 10, confidence=0.6) for i in range(1, 9)]
    assert len(retry_regions(image, lines)) == 2
