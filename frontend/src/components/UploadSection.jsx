/**
 * UploadSection — PDF upload area with drag-and-drop support.
 * Shows file info after selection and the Analyze button.
 */

import { useState, useRef } from "react";

export default function UploadSection({ onAnalyze, isLoading }) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef(null);

  function handleFileChange(e) {
    const file = e.target.files?.[0];
    if (file) setSelectedFile(file);
  }

  function handleDrop(e) {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) setSelectedFile(file);
  }

  function handleDragOver(e) { e.preventDefault(); setDragging(true); }
  function handleDragLeave()  { setDragging(false); }

  function handleSubmit() {
    if (selectedFile && !isLoading) onAnalyze(selectedFile);
  }

  const fileSizeMB = selectedFile ? (selectedFile.size / (1024 * 1024)).toFixed(1) : null;

  return (
    <div className="card fade-in">
      <p className="card-title">Upload Financial Report</p>

      <div
        className={`upload-zone ${dragging ? "dragging" : ""}`}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onClick={() => !selectedFile && inputRef.current?.click()}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,application/pdf"
          onChange={handleFileChange}
          id="pdf-upload-input"
          style={{ display: "none" }}
        />

        {selectedFile ? (
          <>
            <span className="upload-icon">📄</span>
            <h2>{selectedFile.name}</h2>
            <p style={{ color: "var(--accent)", marginBottom: "4px" }}>
              {fileSizeMB} MB — ready to analyze
            </p>
            <p style={{ fontSize: "12px", color: "var(--text-muted)" }}>
              Click below to analyze, or click here to change file
            </p>
            <label
              htmlFor="pdf-change-input"
              style={{ cursor: "pointer" }}
              onClick={(e) => e.stopPropagation()}
            >
              <input
                type="file"
                id="pdf-change-input"
                accept=".pdf,application/pdf"
                onChange={handleFileChange}
                style={{ display: "none" }}
              />
              <span className="upload-hint">Change file</span>
            </label>
          </>
        ) : (
          <>
            <span className="upload-icon">📑</span>
            <h2>Drop your annual report here</h2>
            <p>Drag & drop a PDF, or click to browse</p>
            <span className="upload-hint">PDF files only · Max 50 MB</span>
          </>
        )}
      </div>

      {selectedFile && (
        <div style={{ marginTop: "20px", display: "flex", gap: "12px", alignItems: "center" }}>
          <button
            id="analyze-btn"
            className="btn btn-primary"
            onClick={handleSubmit}
            disabled={isLoading}
          >
            {isLoading ? "⏳ Analyzing…" : "✨ Analyze Report"}
          </button>
          <button
            className="btn btn-outline"
            onClick={() => setSelectedFile(null)}
            disabled={isLoading}
          >
            Clear
          </button>
          <span className="text-muted">
            This may take 20–60 seconds depending on document length
          </span>
        </div>
      )}
    </div>
  );
}
