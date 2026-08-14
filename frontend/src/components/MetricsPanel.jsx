/**
 * MetricsPanel — Displays the 8 extracted financial metrics in a grid.
 * Shows "Not available" gracefully for missing metrics.
 */

const METRICS = [
  { key: "revenue",              label: "Revenue",              icon: "💰" },
  { key: "net_income",           label: "Net Income",           icon: "📈" },
  { key: "operating_income",     label: "Operating Income",     icon: "⚙️"  },
  { key: "total_debt",           label: "Total Debt",           icon: "🏦" },
  { key: "cash_and_equivalents", label: "Cash & Equivalents",   icon: "💵" },
  { key: "operating_cash_flow",  label: "Operating Cash Flow",  icon: "🔄" },
  { key: "free_cash_flow",       label: "Free Cash Flow",       icon: "🆓" },
  { key: "eps",                  label: "EPS",                  icon: "📊" },
];

const UNAVAILABLE = "Not available in the uploaded document.";

export default function MetricsPanel({ metrics }) {
  return (
    <div className="card">
      <p className="card-title">Key Financial Metrics</p>
      <div className="metrics-grid">
        {METRICS.map(({ key, label, icon }) => {
          const value = metrics[key] || UNAVAILABLE;
          const isUnavailable = value === UNAVAILABLE;

          return (
            <div className="metric-card" key={key} id={`metric-${key}`}>
              <div className="metric-label">
                {icon} {label}
              </div>
              <div className={`metric-value ${isUnavailable ? "unavailable" : ""}`}>
                {isUnavailable ? "Not available" : value}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
