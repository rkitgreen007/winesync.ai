"use client";

import { useEffect, useState } from "react";

type Role = "wholesaler" | "reseller" | "retailer";

type Scenario = {
  id: string;
  title: string;
  default_role: Role;
  prompt: string;
};

type Quote = {
  channel: string;
  seller: string;
  region: string;
  vintage: number;
  format_ml: number;
  price_eur_750ml: number;
  availability: string;
};

type Citation = {
  document_id: string;
  filename: string;
  page: number;
  score: number;
  text: string;
};

type AgentResponse = {
  canonical_wine: string;
  lwin_ref: string;
  role: Role;
  answer: string;
  pricing_summary: { min_eur_750ml?: number; median_eur_750ml?: number; max_eur_750ml?: number };
  quotes: Quote[];
  citations: Citation[];
  warnings: string[];
  llm_mode: string;
};

const API = process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";

export default function HomePage() {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [scenarioId, setScenarioId] = useState("wholesale_arbitrage");
  const [role, setRole] = useState<Role>("wholesaler");
  const [question, setQuestion] = useState(
    "Compare 750ml case economics for Sassicaia 2020 against the uploaded PDF allocation sheet."
  );
  const [docId, setDocId] = useState<string | null>(null);
  const [docLabel, setDocLabel] = useState<string | null>(null);
  const [response, setResponse] = useState<AgentResponse | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetch(`${API}/api/scenarios`)
      .then((r) => r.json())
      .then((d) => setScenarios(d.scenarios || []))
      .catch(() => {});
  }, []);

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    const res = await fetch(`${API}/api/pdf/upload`, { method: "POST", body: form });
    const data = await res.json();
    setDocId(data.document_id);
    setDocLabel(`${data.filename} (${data.pages}p, ${data.chunks_indexed} chunks)`);
  }

  async function handleQuery(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await fetch(`${API}/api/agent/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          role,
          scenario_id: scenarioId,
          document_id: docId,
          history: [],
        }),
      });
      setResponse(await res.json());
    } finally {
      setLoading(false);
    }
  }

  return (
    <main style={{ maxWidth: 1120, margin: "0 auto", padding: 24 }}>
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 24 }}>WineSync RAG</h1>
          <p style={{ margin: "4px 0 0", color: "#475569" }}>
            PDF-grounded pricing agent for wholesalers, resellers, and retailers
          </p>
        </div>
        <label style={{ background: "#6b1d2f", color: "#fff", padding: "10px 14px", borderRadius: 8, cursor: "pointer" }}>
          {docLabel ? `PDF: ${docLabel}` : "Upload Price / Allocation PDF"}
          <input type="file" accept="application/pdf" onChange={handleUpload} hidden />
        </label>
      </header>

      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 16 }}>
        {scenarios.map((s) => (
          <button
            key={s.id}
            type="button"
            onClick={() => {
              setScenarioId(s.id);
              setRole(s.default_role);
              setQuestion(s.prompt);
            }}
            style={{
              padding: "8px 12px",
              borderRadius: 8,
              border: "1px solid #cbd5e1",
              background: scenarioId === s.id ? "#0f172a" : "#fff",
              color: scenarioId === s.id ? "#fff" : "#0f172a",
              cursor: "pointer",
            }}
          >
            {s.title}
          </button>
        ))}
      </div>

      <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
        {(["wholesaler", "reseller", "retailer"] as Role[]).map((r) => (
          <button
            key={r}
            type="button"
            onClick={() => setRole(r)}
            style={{
              padding: "6px 12px",
              borderRadius: 6,
              border: "1px solid #6b1d2f",
              background: role === r ? "#6b1d2f" : "#fff",
              color: role === r ? "#fff" : "#6b1d2f",
              cursor: "pointer",
            }}
          >
            {r}
          </button>
        ))}
      </div>

      <form onSubmit={handleQuery} style={{ display: "flex", gap: 8, marginTop: 14 }}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          style={{ flex: 1, padding: 12, borderRadius: 8, border: "1px solid #cbd5e1", background: "#fff" }}
        />
        <button
          type="submit"
          disabled={loading}
          style={{ padding: "12px 20px", borderRadius: 8, border: 0, background: "#0f172a", color: "#fff", cursor: "pointer" }}
        >
          {loading ? "Retrieving..." : "Ask Agent"}
        </button>
      </form>

      {response && (
        <section style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 16, marginTop: 20 }}>
          <div style={{ background: "#fff", border: "1px solid #e2e8f0", borderRadius: 12, padding: 18 }}>
            <div style={{ fontSize: 12, color: "#64748b", marginBottom: 8 }}>
              {response.canonical_wine} · {response.lwin_ref} · {response.llm_mode}
            </div>
            <p style={{ marginTop: 0, lineHeight: 1.6 }}>{response.answer}</p>

            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 14, marginTop: 12 }}>
              <thead>
                <tr style={{ borderBottom: "1px solid #e2e8f0", textAlign: "left" }}>
                  <th style={{ padding: 6 }}>Channel</th>
                  <th style={{ padding: 6 }}>Seller</th>
                  <th style={{ padding: 6 }}>Region</th>
                  <th style={{ padding: 6 }}>750ml EUR</th>
                </tr>
              </thead>
              <tbody>
                {response.quotes.map((q, i) => (
                  <tr key={i} style={{ borderBottom: "1px solid #f1f5f9" }}>
                    <td style={{ padding: 6 }}>{q.channel}</td>
                    <td style={{ padding: 6 }}>{q.seller}</td>
                    <td style={{ padding: 6 }}>{q.region}</td>
                    <td style={{ padding: 6 }}>€{q.price_eur_750ml.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <aside style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            <div style={{ background: "#fff", border: "1px solid #e2e8f0", borderRadius: 12, padding: 16 }}>
              <h3 style={{ margin: "0 0 8px", fontSize: 15 }}>PDF Citations ({response.citations.length})</h3>
              {response.citations.length === 0 ? (
                <p style={{ margin: 0, fontSize: 13, color: "#64748b" }}>Upload a PDF to retrieve grounded excerpts.</p>
              ) : (
                response.citations.map((c, i) => (
                  <div key={i} style={{ fontSize: 13, marginBottom: 8 }}>
                    <strong>{c.filename} p.{c.page}</strong> (score {c.score}): {c.text}
                  </div>
                ))
              )}
            </div>

            <div style={{ background: "#fff", border: "1px solid #e2e8f0", borderRadius: 12, padding: 16 }}>
              <h3 style={{ margin: "0 0 8px", fontSize: 15 }}>Trade Caveats</h3>
              <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
                {response.warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          </aside>
        </section>
      )}
    </main>
  );
}
