from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SourceCitation(BaseModel):
    type: Literal["document", "web"]
    title: str
    snippet: str | None = None
    url: str | None = None


class StreamChunk(BaseModel):
    """SSE stream chunk formatı"""
    type: Literal["token", "sources", "done", "error"]
    content: str = ""
    sources: list[SourceCitation] = []
    error: str | None = None


class AskRequest(BaseModel):
    prompt: str = Field(..., min_length=1, description="Kullanıcı sorusu veya yönergesi")
    context: str = Field(default="", description="Opsiyonel ek bağlam metni")
    use_web_search: bool = Field(
        default=False,
        description="Google Search Grounding ile canlı internet kaynaklarını kullan",
    )


class AskResponse(BaseModel):
    analysis_id: int
    answer: str
    model_name: str
    sources: list[SourceCitation] = []


class DocumentQuestionRequest(BaseModel):
    prompt: str = Field(..., min_length=1, description="Yüklenen doküman hakkında soru")
    use_web_search: bool = Field(
        default=False,
        description="Dokümana ek olarak internet araması da kullan",
    )


class AnalysisOut(BaseModel):
    id: int
    document_id: int | None
    prompt: str
    response: str
    model_name: str
    sources: list[SourceCitation] = []
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentOut(BaseModel):
    id: int
    filename: str
    content_type: str | None
    character_count: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentDetailOut(DocumentOut):
    extracted_text: str
    analyses: list[AnalysisOut] = []


class DocumentAnalyzeResponse(BaseModel):
    document_id: int
    analysis_id: int
    filename: str
    character_count: int
    prompt: str
    analysis: str
    model_name: str
    sources: list[SourceCitation] = []


class BatchFileError(BaseModel):
    filename: str
    error: str


class BatchAnalyzeResponse(BaseModel):
    succeeded: list[DocumentAnalyzeResponse] = []
    failed: list[BatchFileError] = []
