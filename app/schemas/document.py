from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AskRequest(BaseModel):
    prompt: str = Field(..., min_length=1, description="Kullanıcı sorusu veya yönergesi")
    context: str = Field(default="", description="Opsiyonel ek bağlam metni")


class AskResponse(BaseModel):
    analysis_id: int
    answer: str
    model_name: str


class DocumentQuestionRequest(BaseModel):
    prompt: str = Field(..., min_length=1, description="Yüklenen doküman hakkında soru")


class AnalysisOut(BaseModel):
    id: int
    document_id: int | None
    prompt: str
    response: str
    model_name: str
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


class BatchFileError(BaseModel):
    filename: str
    error: str


class BatchAnalyzeResponse(BaseModel):
    succeeded: list[DocumentAnalyzeResponse] = []
    failed: list[BatchFileError] = []
