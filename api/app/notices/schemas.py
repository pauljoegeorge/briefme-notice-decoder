from typing import Literal

from pydantic import BaseModel, Field

from app.ocr.schemas import OcrLine

Risk = Literal[
    "routine", "money", "legal", "immigration", "medical", "threatening", "unreadable", "unsure"
]
FieldLabel = Literal["Date", "Amount", "Phone", "Tracking number"]


class ExtractedField(BaseModel):
    label: FieldLabel
    value: str
    source_line: int = Field(ge=0)
    label_line: int | None = Field(default=None, ge=0)
    needs_verification: bool = False
    source_quote: str
    confidence: float = Field(ge=0, le=1)


class AnalysisResult(BaseModel):
    risk: Risk
    kind: str
    lines: list[OcrLine]
    fields: list[ExtractedField]
    what_happened: str
    action_needed: str
    key_details: str
    warning: str
