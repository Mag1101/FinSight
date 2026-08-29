"""
FinSight — Analysis Router
Handles the two main API endpoints:

  POST /api/analyze  — upload a PDF, extract text, run LLM analysis
  POST /api/ask      — ask a question about an already-analysed document
  GET  /api/document/{id} — retrieve metadata for a previously uploaded document
"""

import io
from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse

from models.schemas import AnalysisResult, QuestionRequest, QuestionResponse
from services import database, pdf_service, llm_service

router = APIRouter(prefix="/api", tags=["analysis"])


# ---------------------------------------------------------------------------
# POST /api/analyze
# ---------------------------------------------------------------------------
@router.post("/analyze", response_model=AnalysisResult, status_code=status.HTTP_200_OK)
async def analyze_document(file: UploadFile = File(...)):
    """
    Upload a financial report PDF.
    The backend will:
      1. Validate the file
      2. Extract text with pdfminer
      3. Store chunks in SQLite
      4. Call Gemini to extract financial metrics
      5. Call Gemini to generate an AI research summary
      6. Return the full analysis result

    This endpoint is the core of FinSight.
    """
    # --- Step 1: Read file bytes ---
    try:
        pdf_bytes = await file.read()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not read uploaded file: {str(e)}",
        )

    # --- Step 2: Validate ---
    try:
        pdf_service.validate_pdf(
            filename=file.filename or "",
            content_type=file.content_type or "",
            file_size_bytes=len(pdf_bytes),
            pdf_bytes=pdf_bytes,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )

    # --- Step 3: Extract text ---
    try:
        full_text, page_count = pdf_service.extract_text_from_bytes(pdf_bytes)
    except RuntimeError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )

    # --- Step 4: Chunk the text ---
    chunks = pdf_service.chunk_text(full_text)

    # --- Step 5: LLM — Extract company name ---
    try:
        company_name = llm_service.extract_company_name(full_text)
    except Exception as e:
        company_name = "Unknown Company"  # Non-fatal — don't block the analysis

    # --- Step 6: LLM — Extract financial metrics ---
    try:
        metrics = llm_service.extract_financial_metrics(full_text)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI metric extraction failed: {str(e)}. Check your GEMINI_API_KEY.",
        )

    # --- Step 7: LLM — Generate research summary ---
    try:
        summary = llm_service.generate_research_summary(full_text, company_name)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI summary generation failed: {str(e)}.",
        )

    # --- Step 8: Save to database ---
    try:
        document_id = database.save_document(
            filename=file.filename or "upload.pdf",
            full_text=full_text,
            page_count=page_count,
            company_name=company_name,
            chunks=chunks,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}",
        )

    return AnalysisResult(
        document_id=document_id,
        company_name=company_name,
        filename=file.filename or "upload.pdf",
        page_count=page_count,
        metrics=metrics,
        summary=summary,
    )


# ---------------------------------------------------------------------------
# POST /api/ask
# ---------------------------------------------------------------------------
@router.post("/ask", response_model=QuestionResponse, status_code=status.HTTP_200_OK)
async def ask_question(request: QuestionRequest):
    """
    Ask a question about an already-analysed document.
    The backend will:
      1. Look up the document in SQLite
      2. Retrieve the stored chunks
      3. Use keyword scoring to find the most relevant chunks
      4. Send those chunks + the question to Gemini
      5. Return the grounded answer with an approximate source reference

    Rule: Never fabricate answers or source references.
    """
    # --- Step 1: Verify document exists ---
    if not database.document_exists(request.document_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found. Please upload your PDF again.",
        )

    doc = database.get_document(request.document_id)
    company_name = doc["company_name"] or "the company"
    page_count = doc["page_count"] or 1
    total_chars = len(doc["full_text"] or "")

    # --- Step 2: Get chunks ---
    chunks = database.get_chunks(request.document_id)
    if not chunks:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Document chunks not found. Please re-upload your PDF.",
        )

    # --- Step 3: Retrieve relevant chunks ---
    relevant_chunks = pdf_service.retrieve_relevant_chunks(
        question=request.question,
        chunks=chunks,
        top_k=4,
    )

    # --- Step 4: Build a source reference (approximate, never fabricated) ---
    if relevant_chunks:
        first_chunk = relevant_chunks[0]
        estimated_page = pdf_service.estimate_page_from_char_position(
            char_start=first_chunk.get("char_start", 0),
            total_chars=total_chars,
            page_count=page_count,
        )
        source_hint = f"Based on uploaded document — approximately page {estimated_page} of {page_count}"
    else:
        source_hint = "Based on uploaded document"

    # --- Step 5: LLM Q&A ---
    try:
        answer, source_reference, confidence_note = llm_service.answer_question(
            question=request.question,
            relevant_chunks=relevant_chunks,
            company_name=company_name,
            source_hint=source_hint,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI Q&A failed: {str(e)}",
        )

    return QuestionResponse(
        answer=answer,
        source_reference=source_reference,
        confidence_note=confidence_note,
    )


# ---------------------------------------------------------------------------
# GET /api/document/{document_id}
# ---------------------------------------------------------------------------
@router.get("/document/{document_id}")
async def get_document_info(document_id: str):
    """Retrieve metadata for a previously uploaded and analysed document."""
    doc = database.get_document(document_id)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    return {
        "document_id": doc["id"],
        "filename": doc["filename"],
        "company_name": doc["company_name"],
        "page_count": doc["page_count"],
        "created_at": doc["created_at"],
    }
