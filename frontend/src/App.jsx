import { useMemo, useState } from "react";

const presets = [
  {
    label: "Validated Bronco Sport sample",
    year: 2021,
    make: "Ford",
    model: "Bronco Sport",
    question: "What should I know before buying this car?"
  },
  {
    label: "2021 KIA Stinger GT",
    year: 2021,
    make: "KIA",
    model: "Stinger GT",
    question: "What should I know before buying this car?"
  }
];

const sourceTone = {
  complaint: "tone-complaint",
  recall: "tone-recall",
  manufacturer_communication: "tone-communication"
};

const initialForm = {
  year: presets[0].year,
  make: presets[0].make,
  model: presets[0].model,
  question: presets[0].question,
  balanced_retrieval: true
};

function App() {
  const [form, setForm] = useState(initialForm);
  const [result, setResult] = useState(null);
  const [status, setStatus] = useState("idle");
  const [error, setError] = useState("");

  const selectedVehicle = useMemo(
    () => `${form.year || ""} ${form.make || ""} ${form.model || ""}`.trim(),
    [form.year, form.make, form.model]
  );

  const updateForm = (field, value) => {
    setForm((current) => ({ ...current, [field]: value }));
  };

  const applyPreset = (preset) => {
    setForm({
      year: preset.year,
      make: preset.make,
      model: preset.model,
      question: preset.question,
      balanced_retrieval: true
    });
    setResult(null);
    setError("");
    setStatus("idle");
  };

  const submitQuestion = async (event) => {
    event.preventDefault();
    setStatus("loading");
    setError("");
    setResult(null);

    try {
      const response = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...form,
          year: Number(form.year)
        })
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.detail || "GarageLens could not answer this question.");
      }
      setResult(payload);
      setStatus("success");
    } catch (caughtError) {
      setError(caughtError.message);
      setStatus("error");
    }
  };

  return (
    <main className="app-shell">
      <header className="topbar">
        <div>
          <h1>GarageLens</h1>
          <p>Local vehicle-safety RAG demo</p>
        </div>
        <div className="stack-status" aria-label="Local stack status">
          <span>LM Studio</span>
          <span>pgvector</span>
          <span>Postgres</span>
        </div>
      </header>

      <section className="workspace">
        <aside className="query-panel" aria-label="Question controls">
          <div className="panel-heading">
            <h2>Ask a vehicle question</h2>
            <p>{selectedVehicle || "Choose a vehicle"}</p>
          </div>

          <div className="preset-row" aria-label="Demo presets">
            {presets.map((preset) => (
              <button
                type="button"
                key={preset.label}
                className="preset-button"
                onClick={() => applyPreset(preset)}
              >
                {preset.label}
              </button>
            ))}
          </div>

          <form onSubmit={submitQuestion} className="ask-form">
            <label>
              <span>Year</span>
              <input
                type="number"
                value={form.year}
                onChange={(event) => updateForm("year", event.target.value)}
              />
            </label>

            <label>
              <span>Make</span>
              <input
                value={form.make}
                onChange={(event) => updateForm("make", event.target.value)}
              />
            </label>

            <label>
              <span>Model</span>
              <input
                value={form.model}
                onChange={(event) => updateForm("model", event.target.value)}
              />
            </label>

            <label className="question-field">
              <span>Question</span>
              <textarea
                rows="5"
                value={form.question}
                onChange={(event) => updateForm("question", event.target.value)}
              />
            </label>

            <label className="toggle-row">
              <input
                type="checkbox"
                checked={form.balanced_retrieval}
                onChange={(event) => updateForm("balanced_retrieval", event.target.checked)}
              />
              <span>
                <strong>Balanced retrieval</strong>
                Reserve evidence budget for complaints, recalls, and communications.
              </span>
            </label>

            <button className="primary-action" type="submit" disabled={status === "loading"}>
              {status === "loading" ? "Asking GarageLens..." : "Ask GarageLens"}
            </button>
          </form>
        </aside>

        <section className="result-area" aria-live="polite">
          {status === "idle" && <EmptyState />}
          {status === "loading" && <LoadingState />}
          {status === "error" && <ErrorState message={error} />}
          {status === "success" && result && <AnswerResult result={result} />}
        </section>
      </section>
    </main>
  );
}

function EmptyState() {
  return (
    <div className="state-surface">
      <h2>Ready for a local answer</h2>
      <p>
        Start with the Bronco Sport sample for a known three-source result, or switch to
        the Kia Stinger GT preset to explore the no-evidence path in the current local
        dataset.
      </p>
    </div>
  );
}

function LoadingState() {
  return (
    <div className="state-surface">
      <h2>Running local retrieval and Gemma</h2>
      <div className="loading-lines" aria-hidden="true">
        <span />
        <span />
        <span />
      </div>
    </div>
  );
}

function ErrorState({ message }) {
  return (
    <div className="state-surface error-state">
      <h2>GarageLens could not answer</h2>
      <p>{message}</p>
    </div>
  );
}

function AnswerResult({ result }) {
  return (
    <div className="answer-layout">
      <section className="answer-panel">
        <div className="answer-meta">
          <span>{result.vehicle}</span>
          <span>{result.retrieval_strategy}</span>
          <span className={result.citation_audit_ok ? "audit-ok" : "audit-fail"}>
            citation_audit_ok: {String(result.citation_audit_ok)}
          </span>
        </div>

        <h2>Grounded answer</h2>
        {result.empty ? (
          <p className="empty-copy">No retrieved evidence was available for this vehicle.</p>
        ) : (
          <AnswerText answer={result.answer} />
        )}
      </section>

      <section className="mix-strip" aria-label="Evidence mix">
        {result.evidence_mix.map((item) => (
          <div className={`mix-item ${sourceTone[item.source_type]}`} key={item.source_type}>
            <span>{item.label}</span>
            <strong>{item.retrieved_count}</strong>
            <small>{item.budgeted ? `budget ${item.requested_count}` : "normal pool"}</small>
          </div>
        ))}
      </section>

      <section className="citations-panel">
        <div>
          <h2>Citations</h2>
          <p>{result.citations.length} retrieved source IDs</p>
        </div>
        <div className="citation-list">
          {result.citations.length === 0 ? (
            <span className="muted">No citations returned.</span>
          ) : (
            result.citations.map((citation) => (
              <span className="citation-chip" key={citation.citation_key}>
                {citation.citation_key}
              </span>
            ))
          )}
        </div>
      </section>

      <section className="evidence-grid" aria-label="Grouped evidence">
        {result.evidence_groups.map((group) => (
          <EvidenceGroup group={group} key={group.source_type} />
        ))}
      </section>
    </div>
  );
}

function AnswerText({ answer }) {
  return (
    <div className="answer-text">
      {answer.split("\n").map((line, index) => {
        if (line.startsWith("## ")) {
          return <h3 key={`${line}-${index}`}>{line.replace("## ", "")}</h3>;
        }
        if (!line.trim()) {
          return null;
        }
        return <p key={`${line}-${index}`}>{line}</p>;
      })}
    </div>
  );
}

function EvidenceGroup({ group }) {
  return (
    <article className="evidence-group">
      <header>
        <h3>{group.label}</h3>
        <span>{group.items.length} rows</span>
      </header>
      {group.items.length === 0 ? (
        <p className="empty-copy">No retrieved evidence in this source family.</p>
      ) : (
        <div className="evidence-list">
          {group.items.map((item) => (
            <div className="evidence-row" key={`${item.source_type}-${item.source_id}-${item.rank}`}>
              <div>
                <strong>{item.citation_key}</strong>
                <span>{item.component || "Unknown component"}</span>
              </div>
              <p>{item.preview}</p>
            </div>
          ))}
        </div>
      )}
    </article>
  );
}

export default App;
