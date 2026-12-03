import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.document import AnalysisRecord, Document
from app.schemas.document import (
    AnalysisOut,
    AskRequest,
    AskResponse,
    BatchAnalyzeResponse,
    BatchFileError,
    DocumentAnalyzeResponse,
    DocumentDetailOut,
    DocumentOut,
    DocumentQuestionRequest,
)
from app.services.document_service import document_service
from app.services.gemini_service import gemini_service

router = APIRouter()


@router.post("/ask", response_model=AskResponse, tags=["AI"])
async def ask_gemini(
    payload: AskRequest,
    db: AsyncSession = Depends(get_db),
) -> AskResponse:
    answer, sources = await gemini_service.generate_with_sources(
        prompt=payload.prompt,
        context=payload.context,
        use_web_search=payload.use_web_search,
    )

    record = AnalysisRecord(
        document_id=None,
        prompt=payload.prompt,
        response=answer,
        model_name=gemini_service.model_name,
        sources_json=json.dumps(sources, ensure_ascii=False) if sources else None,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    return AskResponse(
        analysis_id=record.id,
        answer=answer,
        model_name=record.model_name,
        sources=record.sources,
    )


@router.post(
    "/documents/analyze",
    response_model=DocumentAnalyzeResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Documents"],
)
async def analyze_document(
    file: UploadFile = File(...),
    prompt: str = Form("Bu dokümanın temel noktalarını özetle ve ana çıkarımları listele."),
    use_web_search: bool = Form(False),
    db: AsyncSession = Depends(get_db),
) -> DocumentAnalyzeResponse:
    extracted_text = await document_service.extract_text(file)
    ai_response, sources = await gemini_service.generate_with_sources(
        prompt=prompt,
        context=extracted_text,
        use_web_search=use_web_search,
    )

    document = Document(
        filename=file.filename or "untitled",
        content_type=file.content_type,
        character_count=len(extracted_text),
        extracted_text=extracted_text,
    )
    db.add(document)
    await db.flush()

    record = AnalysisRecord(
        document_id=document.id,
        prompt=prompt,
        response=ai_response,
        model_name=gemini_service.model_name,
        sources_json=json.dumps(sources, ensure_ascii=False) if sources else None,
    )
    db.add(record)
    await db.commit()
    await db.refresh(document)
    await db.refresh(record)

    return DocumentAnalyzeResponse(
        document_id=document.id,
        analysis_id=record.id,
        filename=document.filename,
        character_count=document.character_count,
        prompt=prompt,
        analysis=ai_response,
        model_name=record.model_name,
        sources=record.sources,
    )


@router.post(
    "/documents/analyze/batch",
    response_model=BatchAnalyzeResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Documents"],
)
async def analyze_documents_batch(
    files: list[UploadFile] = File(...),
    prompt: str = Form("Bu dokümanın temel noktalarını özetle ve ana çıkarımları listele."),
    use_web_search: bool = Form(False),
    db: AsyncSession = Depends(get_db),
) -> BatchAnalyzeResponse:
    succeeded: list[DocumentAnalyzeResponse] = []
    failed: list[BatchFileError] = []

    for file in files:
        fname = file.filename or "untitled"
        try:
            extracted_text = await document_service.extract_text(file)
            ai_response, sources = await gemini_service.generate_with_sources(
                prompt=prompt,
                context=extracted_text,
                use_web_search=use_web_search,
            )

            document = Document(
                filename=fname,
                content_type=file.content_type,
                character_count=len(extracted_text),
                extracted_text=extracted_text,
            )
            db.add(document)
            await db.flush()

            record = AnalysisRecord(
                document_id=document.id,
                prompt=prompt,
                response=ai_response,
                model_name=gemini_service.model_name,
                sources_json=json.dumps(sources, ensure_ascii=False) if sources else None,
            )
            db.add(record)
            await db.commit()
            await db.refresh(document)
            await db.refresh(record)

            succeeded.append(
                DocumentAnalyzeResponse(
                    document_id=document.id,
                    analysis_id=record.id,
                    filename=document.filename,
                    character_count=document.character_count,
                    prompt=prompt,
                    analysis=ai_response,
                    model_name=record.model_name,
                    sources=record.sources,
                )
            )
        except HTTPException as exc:
            await db.rollback()
            failed.append(BatchFileError(filename=fname, error=str(exc.detail)))
        except Exception as exc:
            await db.rollback()
            failed.append(BatchFileError(filename=fname, error=str(exc)))

    return BatchAnalyzeResponse(succeeded=succeeded, failed=failed)


@router.get("/documents", response_model=list[DocumentOut], tags=["Documents"])
async def list_documents(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> list[Document]:
    result = await db.execute(
        select(Document).order_by(Document.created_at.desc()).offset(skip).limit(limit)
    )
    return list(result.scalars().all())


@router.get("/documents/{document_id}", response_model=DocumentDetailOut, tags=["Documents"])
async def get_document(
    document_id: int,
    db: AsyncSession = Depends(get_db),
) -> Document:
    result = await db.execute(
        select(Document)
        .options(selectinload(Document.analyses))
        .where(Document.id == document_id)
    )
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Doküman bulunamadı.")
    return document


@router.post(
    "/documents/{document_id}/ask",
    response_model=AnalysisOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Documents"],
)
async def ask_about_document(
    document_id: int,
    payload: DocumentQuestionRequest,
    db: AsyncSession = Depends(get_db),
) -> AnalysisRecord:
    document = await db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Doküman bulunamadı.")

    ai_response, sources = await gemini_service.generate_with_sources(
        prompt=payload.prompt,
        context=document.extracted_text,
        use_web_search=payload.use_web_search,
    )

    record = AnalysisRecord(
        document_id=document.id,
        prompt=payload.prompt,
        response=ai_response,
        model_name=gemini_service.model_name,
        sources_json=json.dumps(sources, ensure_ascii=False) if sources else None,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Documents"],
)
async def delete_document(
    document_id: int,
    db: AsyncSession = Depends(get_db),
) -> None:
    document = await db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Doküman bulunamadı.")

    await db.delete(document)
    await db.commit()
