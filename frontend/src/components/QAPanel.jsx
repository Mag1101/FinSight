/**
 * QAPanel — Document Q&A interface.
 * User types a question, clicks Ask, and receives a grounded answer
 * with a source reference from the uploaded document.
 */

import { useState } from "react";
import { askQuestion } from "../api";

const EXAMPLE_QUESTIONS = [
  "What was the company's revenue?",
  "What are the major risks mentioned?",
  "What caused changes in cash flow?",
  "What does the report say about debt?",
  "What were the key highlights of the year?",
];

export default function QAPanel({ documentId }) {
  const [question, setQuestion]   = useState("");
  const [answer, setAnswer]       = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError]         = useState(null);

  async function handleAsk() {
    const q = question.trim();
    if (!q || isLoading) return;

    setIsLoading(true);
    setError(null);
    setAnswer(null);

    try {
      const result = await askQuestion(documentId, q);
      setAnswer(result);
    } catch (err) {
      setError(err.message || "Could not get an answer. Please try again.");
    } finally {
      setIsLoading(false);
    }
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleAsk();
    }
  }

  function useExample(q) {
    setQuestion(q);
    setAnswer(null);
  }

  return (
    <div className="card">
      <p className="card-title">Document Q&amp;A</p>
      <p className="text-muted" style={{ marginBottom: "16px" }}>
        Ask questions about the uploaded financial report. Answers are grounded in the document.
      </p>

      {/* Example question chips */}
      <div className="example-questions">
        {EXAMPLE_QUESTIONS.map((q) => (
          <button
            key={q}
            className="example-chip"
            onClick={() => useExample(q)}
            disabled={isLoading}
          >
            {q}
          </button>
        ))}
      </div>

      {/* Input row */}
      <div className="qa-input-row">
        <input
          id="qa-question-input"
          className="qa-input"
          type="text"
          placeholder="Ask a question about the document…"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={isLoading}
        />
        <button
          id="qa-ask-btn"
          className="btn btn-primary"
          onClick={handleAsk}
          disabled={!question.trim() || isLoading}
        >
          Ask
        </button>
      </div>

      {/* Loading indicator */}
      {isLoading && (
        <div className="qa-loading">
          <div className="spinner" />
          Searching the document and generating answer…
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="error-banner" style={{ marginTop: "16px" }}>
          <span className="error-icon">⚠️</span>
          <p><strong>Could not get an answer</strong>{error}</p>
        </div>
      )}

      {/* Answer */}
      {answer && !isLoading && (
        <div className="qa-answer-box fade-in" id="qa-answer-box">
          <p className="qa-answer-text">{answer.answer}</p>
          <div className="qa-source">
            <span>📍</span>
            <div>
              <strong style={{ display: "block", marginBottom: "2px" }}>Source</strong>
              {answer.source_reference}
              {answer.confidence_note && (
                <div style={{ marginTop: "6px", fontStyle: "italic", opacity: 0.8 }}>
                  {answer.confidence_note}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
