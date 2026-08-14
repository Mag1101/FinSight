/**
 * SummaryPanel — Displays the AI-generated 8-section research summary.
 * Each section is shown as a styled card with a colour-coded title.
 */

const SECTIONS = [
  { key: "company_overview",          label: "Company Overview",             icon: "🏢", theme: "default"  },
  { key: "revenue_performance",       label: "Revenue Performance",          icon: "📈", theme: "default"  },
  { key: "profitability",             label: "Profitability",                icon: "💹", theme: "default"  },
  { key: "cash_flow_situation",       label: "Cash Flow Situation",          icon: "💧", theme: "default"  },
  { key: "debt_and_financial_position", label: "Debt & Financial Position",  icon: "🏦", theme: "warning"  },
  { key: "positive_trends",           label: "Positive Trends",              icon: "✅", theme: "positive" },
  { key: "potential_risks",           label: "Potential Risks",              icon: "⚠️", theme: "risks"    },
  { key: "important_observations",    label: "Important Observations",       icon: "🔍", theme: "default"  },
];

export default function SummaryPanel({ summary }) {
  return (
    <div className="card">
      <p className="card-title">AI Research Summary</p>
      <p className="text-muted" style={{ marginBottom: "20px" }}>
        Generated from the uploaded document. Always verify against the original report.
      </p>
      <div className="summary-grid">
        {SECTIONS.map(({ key, label, icon, theme }) => (
          <div className="summary-section" key={key} id={`summary-${key}`}>
            <div className={`summary-section-title ${theme}`}>
              {icon} {label}
            </div>
            <p>{summary[key] || "Information not available."}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
