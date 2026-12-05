from pydantic import BaseModel, Field


class OcrLine(BaseModel):
    text: str
    alternatives: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    width: float = Field(ge=0, le=1)
    height: float = Field(ge=0, le=1)
