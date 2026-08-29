"""
FinSight — Pydantic schemas for request/response models.
Defines the data shapes that travel between frontend and backend.
"""

from pydantic import BaseModel, Field
from typing import Optional


# ---------------------------------------------------------------------------
# Financial metrics extracted from the uploaded PDF
# ---------------------------------------------------------------------------
class FinancialMetrics(BaseModel):
    revenue: str = "Not available in the uploaded document."
    net_income: str = "Not available in the uploaded document."
    operating_income: str = "Not available in the uploaded document."
    total_debt: str = "Not available in the uploaded document."
    cash_and_equivalents: str = "Not available in the uploaded document."
    operating_cash_flow: str = "Not available in the uploaded document."
    free_cash_flow: str = "Not available in the uploaded document."
    eps: str = "Not available in the uploaded document."


# ---------------------------------------------------------------------------
# AI-generated research summary sections
# ---------------------------------------------------------------------------
class ResearchSummary(BaseModel):
    company_overview: str
    revenue_performance: str
    profitability: str
    cash_flow_situation: str
    debt_and_financial_position: str
    positive_trends: str
    potential_risks: str
    important_observations: str


# ---------------------------------------------------------------------------
# Full analysis result returned after PDF upload
# ---------------------------------------------------------------------------
class AnalysisResult(BaseModel):
    document_id: str           # UUID stored in SQLite
    company_name: str
    filename: str
    page_count: int
    metrics: FinancialMetrics
    summary: ResearchSummary


# ---------------------------------------------------------------------------
# Q&A request / response
# ---------------------------------------------------------------------------
class QuestionRequest(BaseModel):
    document_id: str = Field(..., max_length=100)
    question: str    = Field(..., min_length=1, max_length=2000)


class QuestionResponse(BaseModel):
    answer: str
    source_reference: str      # e.g. "Section: Risk Factors (Page ~23)" or "Based on uploaded document"
    confidence_note: str       # honest note about grounding
