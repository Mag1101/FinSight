/**
 * FinSight — API client
 * All fetch calls to the FastAPI backend are centralised here.
 * This makes it easy to change the base URL or add auth headers later.
 */

const BASE_URL = "http://localhost:8000";

/**
 * Upload a PDF and receive the full analysis result.
 * @param {File} file - The PDF file from the file input
 * @returns {Promise<Object>} AnalysisResult matching backend schema
 */
export async function analyzeDocument(file) {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${BASE_URL}/api/analyze`, {
    method: "POST",
    body: formData,
    // Note: Do NOT set Content-Type header — browser sets it automatically
    //       with the correct multipart boundary for FormData
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "Unknown error" }));
    throw new Error(error.detail || `Server error ${response.status}`);
  }

  return response.json();
}

/**
 * Ask a question about an already-analysed document.
 * @param {string} documentId - UUID from the analyzeDocument response
 * @param {string} question - The user's free-text question
 * @returns {Promise<Object>} QuestionResponse with answer + source reference
 */
export async function askQuestion(documentId, question) {
  const response = await fetch(`${BASE_URL}/api/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ document_id: documentId, question }),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "Unknown error" }));
    throw new Error(error.detail || `Server error ${response.status}`);
  }

  return response.json();
}

/**
 * Check that the backend is running.
 * @returns {Promise<boolean>} true if backend is healthy
 */
export async function checkHealth() {
  try {
    const response = await fetch(`${BASE_URL}/health`);
    return response.ok;
  } catch {
    return false;
  }
}
