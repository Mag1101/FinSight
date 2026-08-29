"""
FinSight — LLM Service
Handles all calls to the Google Gemini API.

Uses the current google-genai SDK (google.genai) with gemini-3.6-flash.
  - Free tier: 15 requests/min, 1M tokens/day
  - 1M token context window — entire financial reports fit in one call
  - Fast and reliable for structured output tasks

API key is loaded from environment variable GEMINI_API_KEY (never hardcoded).
"""

import json
import os
import re

from google import genai
from google.genai import types
from google.genai.errors import APIError, ClientError, ServerError

from models.schemas import FinancialMetrics, ResearchSummary

# Module-level client — initialised once via init_gemini()
_client: genai.Client | None = None
MODEL = "gemini-3.6-flash"

# Maximum characters of document text sent to the summary prompt.
# Prevents token-limit failures and excessive latency on very large PDFs.
# (~200 000 chars ≈ 50 000 tokens — well inside the 1M window but a safe cap.)
SUMMARY_TEXT_LIMIT = 200_000


# ---------------------------------------------------------------------------
# Initialisation — called once at startup
# ---------------------------------------------------------------------------
def init_gemini():
    """Configure the Gemini client with the API key from environment."""
    global _client
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key or api_key == "YOUR_GEMINI_API_KEY_HERE":
        raise RuntimeError(
            "GEMINI_API_KEY is not set or is still the placeholder. "
            "Please edit backend/.env and add your real Gemini API key."
        )
    _client = genai.Client(api_key=api_key)


def _get_client() -> genai.Client:
    if _client is None:
        raise RuntimeError("Gemini client not initialised. Call init_gemini() first.")
    return _client


# ---------------------------------------------------------------------------
# Helper: safe JSON extraction from LLM response
# ---------------------------------------------------------------------------
def _extract_json(text: str) -> dict:
    """
    Extract JSON from LLM response text.
    Handles cases where the model wraps JSON in markdown code fences.
    """
    text = text.strip()
    # Strip markdown code fences if present
    text = re.sub(r"^```[a-z]*\n?", "", text)
    text = re.sub(r"\n?```$", "", text.strip())

    try:
        return json.loads(text.strip())
    except json.JSONDecodeError as e:
        raise RuntimeError(
            f"Could not parse structured response from AI. "
            f"Raw response (first 300 chars): {text[:300]}... Error: {e}"
        )


def _generate(prompt: str) -> str:
    """
    Send a prompt to Gemini and return the text response.

    Translates google-genai API errors into RuntimeErrors with clear,
    user-friendly messages so callers don't need to import SDK error types.
    """
    client = _get_client()
    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=8192,
            ),
        )
        return response.text
    except ClientError as e:
        # 4xx errors — includes 429 (quota/rate-limit) and 400 (invalid request)
        if getattr(e, "code", None) == 429 or "429" in str(e):
            raise RuntimeError(
                "Gemini API rate limit reached. "
                "Please wait a moment and try again."
            ) from e
        raise RuntimeError(
            f"Gemini API rejected the request (client error): {e.message or str(e)}"
        ) from e
    except ServerError as e:
        # 5xx errors — transient Gemini service issues
        raise RuntimeError(
            "The Gemini API is temporarily unavailable. "
            "Please try again in a few seconds."
        ) from e
    except APIError as e:
        # Catch-all for any other SDK API error
        raise RuntimeError(
            f"Gemini API error: {e.message or str(e)}"
        ) from e


# ---------------------------------------------------------------------------
# Company Name Extraction
# ---------------------------------------------------------------------------
def extract_company_name(document_text: str) -> str:
    """Extract the company name from the document."""
    text_sample = document_text[:5000]

    prompt = f"""From the following text from a financial report, extract the company name.
Respond with ONLY the company name, nothing else. If uncertain, give your best guess.

Text:
{text_sample}"""

    return _generate(prompt).strip().strip('"').strip("'")


# ---------------------------------------------------------------------------
# Financial Metrics Extraction
# ---------------------------------------------------------------------------
def extract_financial_metrics(document_text: str) -> FinancialMetrics:
    """
    Use Gemini to extract key financial metrics from the PDF text.

    IMPORTANT: The prompt explicitly instructs the model NOT to invent values.
    If a metric is not found, it must say 'Not available in the uploaded document.'
    """
    text_sample = document_text[:300_000]

    prompt = f"""You are a financial analyst assistant. Extract specific financial metrics from the following financial report text.

CRITICAL RULES:
1. Only extract information that is EXPLICITLY stated in the document.
2. If a metric is not found, respond with exactly: "Not available in the uploaded document."
3. Never estimate, calculate, or invent values.
4. Include the currency and time period if mentioned (e.g., "₹45,678 crore (FY2024)" or "$1.2B (Q3 2023)").
5. If multiple periods are mentioned, prefer the most recent full year.

Extract these metrics:
- revenue: Total revenue or net sales
- net_income: Net income, net profit, or profit after tax
- operating_income: Operating profit or EBIT
- total_debt: Total debt or total borrowings
- cash_and_equivalents: Cash and cash equivalents
- operating_cash_flow: Cash flow from operations
- free_cash_flow: Free cash flow (if explicitly stated)
- eps: Earnings per share (basic or diluted)

Respond ONLY with valid JSON in this exact format (no explanation, no markdown):
{{
  "revenue": "...",
  "net_income": "...",
  "operating_income": "...",
  "total_debt": "...",
  "cash_and_equivalents": "...",
  "operating_cash_flow": "...",
  "free_cash_flow": "...",
  "eps": "..."
}}

Document text:
---
{text_sample}
---"""

    data = _extract_json(_generate(prompt))

    na = "Not available in the uploaded document."
    return FinancialMetrics(
        revenue=data.get("revenue", na),
        net_income=data.get("net_income", na),
        operating_income=data.get("operating_income", na),
        total_debt=data.get("total_debt", na),
        cash_and_equivalents=data.get("cash_and_equivalents", na),
        operating_cash_flow=data.get("operating_cash_flow", na),
        free_cash_flow=data.get("free_cash_flow", na),
        eps=data.get("eps", na),
    )


# ---------------------------------------------------------------------------
# AI Research Summary Generation
# ---------------------------------------------------------------------------
def generate_research_summary(document_text: str, company_name: str) -> ResearchSummary:
    """
    Generate a structured 8-section AI research summary based on the uploaded document.

    Text is capped at SUMMARY_TEXT_LIMIT characters to prevent token-limit
    failures and excessive latency on very large PDFs while still covering
    the vast majority of standard annual reports.
    """
    # Cap text to avoid token-limit failures on very large PDFs.
    text_for_summary = document_text[:SUMMARY_TEXT_LIMIT]
    truncated = len(document_text) > SUMMARY_TEXT_LIMIT
    truncation_note = (
        f" (Note: document text was truncated to {SUMMARY_TEXT_LIMIT:,} characters "
        "for this analysis. Very large sections near the end may not be reflected.)"
        if truncated else ""
    )

    prompt = f"""You are a professional financial analyst writing a structured research report for {company_name}.{truncation_note}

Analyze the following financial report and generate a structured summary.

CRITICAL RULES:
1. Base ALL analysis strictly on information in the provided document.
2. Never fabricate financial figures or events not mentioned in the document.
3. Be specific — cite actual numbers from the document where possible.
4. Use professional but accessible language.
5. Keep each section concise (3-6 sentences).

Generate analysis for these 8 sections:

1. company_overview: What does the company do, what industry, what is its scale/size.
2. revenue_performance: Revenue figures, growth/decline trend, drivers of revenue.
3. profitability: Net income, operating profit margins, profitability trends.
4. cash_flow_situation: Operating cash flow, free cash flow, cash generation quality.
5. debt_and_financial_position: Total debt, debt-to-equity if available, liquidity position.
6. positive_trends: Clear strengths, growth areas, achievements mentioned in the report.
7. potential_risks: Risks explicitly mentioned (market, regulatory, operational, financial).
8. important_observations: Other notable findings — accounting changes, one-time items, strategic shifts, management commentary.

Respond ONLY with valid JSON in this exact format (no explanation, no markdown fences):
{{
  "company_overview": "...",
  "revenue_performance": "...",
  "profitability": "...",
  "cash_flow_situation": "...",
  "debt_and_financial_position": "...",
  "positive_trends": "...",
  "potential_risks": "...",
  "important_observations": "..."
}}

Financial report text:
---
{text_for_summary}
---"""

    data = _extract_json(_generate(prompt))

    return ResearchSummary(
        company_overview=data.get("company_overview", "Could not generate overview."),
        revenue_performance=data.get("revenue_performance", "Revenue data not available."),
        profitability=data.get("profitability", "Profitability data not available."),
        cash_flow_situation=data.get("cash_flow_situation", "Cash flow data not available."),
        debt_and_financial_position=data.get("debt_and_financial_position", "Debt data not available."),
        positive_trends=data.get("positive_trends", "No specific positive trends identified."),
        potential_risks=data.get("potential_risks", "No specific risks identified."),
        important_observations=data.get("important_observations", "No additional observations."),
    )


# ---------------------------------------------------------------------------
# Document Q&A
# ---------------------------------------------------------------------------
def answer_question(
    question: str,
    relevant_chunks: list[dict],
    company_name: str,
    source_hint: str,
) -> tuple[str, str, str]:
    """
    Answer a user question using retrieved document chunks.
    Returns: (answer_text, source_reference, confidence_note)
    """
    context_text = "\n\n---\n\n".join([chunk["text"] for chunk in relevant_chunks])

    prompt = f"""You are a financial research assistant helping a user understand a financial report from {company_name}.

Answer the user's question using ONLY the context provided below.

CRITICAL RULES:
1. Only answer based on the provided context. Do not use outside knowledge.
2. If the answer is not in the context, say clearly: "I cannot find information about this in the uploaded document."
3. Be specific — include actual numbers, dates, and facts from the context.
4. Keep your answer concise and clear (3-8 sentences).
5. Do NOT make up page numbers or sources.

Context from the document:
---
{context_text}
---

User question: {question}

Provide only the answer. Do not repeat the question or add unnecessary preamble."""

    answer = _generate(prompt).strip()
    confidence_note = (
        "Answer is based on the most relevant sections of the uploaded document. "
        "Always verify critical figures against the original report."
    )

    return answer, source_hint, confidence_note
