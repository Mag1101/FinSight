"""
FinSight — PDF Service
Handles PDF text extraction, validation, and text chunking for Q&A retrieval.
Uses pdfminer.six (already in .venv).
"""

import io
from typing import Optional

from pdfminer.high_level import extract_text_to_fp
from pdfminer.layout import LAParams


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
MAX_FILE_SIZE_MB = 50
ALLOWED_CONTENT_TYPE = "application/pdf"
CHUNK_SIZE_CHARS = 1500    # ~375 tokens — fits comfortably in context
CHUNK_OVERLAP_CHARS = 200  # overlap so context isn't cut mid-sentence


# ---------------------------------------------------------------------------
# PDF Validation
# ---------------------------------------------------------------------------
def validate_pdf(
    filename: str,
    content_type: str,
    file_size_bytes: int,
    pdf_bytes: bytes | None = None,
) -> None:
    """
    Raises ValueError with a user-friendly message if the file is not a valid PDF.
    Does NOT raise on success.

    Checks (in order):
      1. File extension must be .pdf
      2. Content-Type must be application/pdf or application/octet-stream
      3. File size must be within limit
      4. File content must start with the PDF magic bytes (%PDF-)
    """
    if not filename.lower().endswith(".pdf"):
        raise ValueError("Only PDF files are accepted. Please upload a .pdf file.")

    if content_type not in (ALLOWED_CONTENT_TYPE, "application/octet-stream"):
        raise ValueError(f"Invalid file type '{content_type}'. Please upload a PDF.")

    max_bytes = MAX_FILE_SIZE_MB * 1024 * 1024
    if file_size_bytes > max_bytes:
        raise ValueError(
            f"File is too large ({file_size_bytes / (1024*1024):.1f} MB). "
            f"Maximum allowed size is {MAX_FILE_SIZE_MB} MB."
        )

    # Magic byte check — verify the file actually starts with the PDF header.
    # This catches files renamed to .pdf that are not real PDFs.
    if pdf_bytes is not None and not pdf_bytes[:5] == b"%PDF-":
        raise ValueError(
            "The uploaded file does not appear to be a valid PDF. "
            "Please upload a genuine PDF document."
        )


# ---------------------------------------------------------------------------
# PDF Text Extraction
# ---------------------------------------------------------------------------
def extract_text_from_bytes(pdf_bytes: bytes) -> tuple[str, int]:
    """
    Extract plain text from PDF bytes.
    Returns (extracted_text, page_count).

    Uses pdfminer for reliable extraction.
    If extraction fails, raises RuntimeError.
    """
    try:
        # Page count via pdfminer
        from pdfminer.high_level import extract_pages
        pages = list(extract_pages(io.BytesIO(pdf_bytes)))
        page_count = len(pages)

        # Full text extraction
        output_buffer = io.StringIO()
        extract_text_to_fp(
            io.BytesIO(pdf_bytes),
            output_buffer,
            laparams=LAParams(),
            output_type="text",
            codec="utf-8",
        )
        text = output_buffer.getvalue().strip()

        if not text:
            raise RuntimeError(
                "Could not extract any text from this PDF. "
                "The file may be scanned/image-based. "
                "Please use a text-based PDF."
            )

        return text, page_count

    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"PDF extraction failed: {str(e)}")


# ---------------------------------------------------------------------------
# Text Chunking (for Q&A retrieval)
# ---------------------------------------------------------------------------
def chunk_text(text: str) -> list[dict]:
    """
    Split extracted text into overlapping chunks for Q&A retrieval.
    Returns a list of dicts: {"chunk_index": int, "text": str, "char_start": int}

    Simple sliding-window approach — no embeddings needed.
    Each chunk is ~1500 chars with 200-char overlap.
    """
    chunks = []
    start = 0
    index = 0

    while start < len(text):
        end = start + CHUNK_SIZE_CHARS
        chunk_text = text[start:end]

        # Try to end at a paragraph/sentence boundary
        if end < len(text):
            # Look for last newline within the last 300 chars of chunk
            last_newline = chunk_text.rfind("\n", -300)
            if last_newline > 0:
                end = start + last_newline + 1
                chunk_text = text[start:end]

        chunks.append({
            "chunk_index": index,
            "text": chunk_text.strip(),
            "char_start": start,
        })

        index += 1
        start = end - CHUNK_OVERLAP_CHARS  # overlap
        if start >= len(text):
            break

    return chunks


# ---------------------------------------------------------------------------
# Financial term synonyms — broaden keyword matching for common Q&A terms
# ---------------------------------------------------------------------------
_FINANCIAL_SYNONYMS: dict[str, list[str]] = {
    "revenue":     ["revenue", "net sales", "sales", "turnover", "net revenue"],
    "income":      ["income", "profit", "earnings", "net income", "net profit"],
    "profit":      ["profit", "income", "earnings", "net income", "net profit"],
    "earnings":    ["earnings", "profit", "income", "net income", "eps"],
    "performance": ["performance", "results", "growth", "increase", "decrease"],
    "debt":        ["debt", "borrowing", "liabilities", "loan", "credit"],
    "cash":        ["cash", "liquidity", "cash equivalents", "cash flow"],
    "cost":        ["cost", "expense", "expenditure", "spending"],
    "margin":      ["margin", "profitability", "gross margin", "operating margin"],
    "growth":      ["growth", "increase", "rise", "grew", "higher"],
    "loss":        ["loss", "deficit", "decline", "decrease", "lower"],
}


# ---------------------------------------------------------------------------
# Chunk Retrieval (simple keyword search — no vector DB needed)
# ---------------------------------------------------------------------------
def retrieve_relevant_chunks(
    question: str,
    chunks: list[dict],
    top_k: int = 6,
) -> list[dict]:
    """
    Find the most relevant chunks for a question using keyword scoring.
    Simple but reliable: no external dependencies, no API calls, explainable.

    Scoring: count how many question keywords (and their financial synonyms)
    appear in each chunk.
    Returns top_k chunks sorted by relevance score (descending).
    """
    # Tokenise question into keywords:
    #   - lowercase and strip punctuation FIRST, then apply length/stopword filters
    stopwords = {
        "what", "when", "where", "who", "why", "how", "the", "was", "were",
        "did", "does", "has", "have", "had", "are", "is", "and", "for",
        "about", "from", "that", "this", "with", "company", "report",
    }
    raw_keywords = [
        word.lower().strip("?.,'\"")
        for word in question.split()
    ]
    # Filter after stripping so "revenue?" → "revenue" passes the length check
    keywords = [kw for kw in raw_keywords if len(kw) >= 3 and kw not in stopwords]

    if not keywords:
        return chunks[:top_k]

    # Expand keywords with financial synonyms so "revenue" also matches "net sales"
    expanded: set[str] = set(keywords)
    for kw in keywords:
        if kw in _FINANCIAL_SYNONYMS:
            expanded.update(_FINANCIAL_SYNONYMS[kw])

    scored = []
    for chunk in chunks:
        chunk_lower = chunk["text"].lower()
        score = sum(1 for term in expanded if term in chunk_lower)
        scored.append((score, chunk))

    # Sort descending by score
    scored.sort(key=lambda x: x[0], reverse=True)
    top = [chunk for score, chunk in scored[:top_k] if score > 0]

    # If nothing matched, fall back to first chunks (they often have overview info)
    if not top:
        top = chunks[:top_k]

    return top


def estimate_page_from_char_position(char_start: int, total_chars: int, page_count: int) -> int:
    """
    Estimate which page a chunk is on based on character position.
    Very approximate — used only for source references (never fabricated).
    """
    if total_chars == 0 or page_count == 0:
        return 1
    fraction = char_start / total_chars
    return max(1, min(page_count, round(fraction * page_count) + 1))
