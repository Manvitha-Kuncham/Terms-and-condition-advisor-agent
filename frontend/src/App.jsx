import { useState, useEffect, useRef } from "react";
import "./App.css";

const API = "http://127.0.0.1:8000";

function SolarForm({ fields, onSubmit }) {
  const initial = Object.fromEntries(fields.map((f) => [f.id, ""]));
  const [values, setValues] = useState(initial);

  function handleChange(id, value) {
    setValues((v) => ({ ...v, [id]: value }));
  }

  function handleSubmit(e) {
    e.preventDefault();
    onSubmit(values);
  }

  const allFilled = fields.every((f) => !f.required || values[f.id] !== "");

  return (
    <form className="solar-form" onSubmit={handleSubmit}>
      <p className="form-title">Fill out the details below for your evaluation:</p>
      {fields.map((field) => (
        <div key={field.id} className="form-field">
          <label>{field.label}</label>
          {field.type === "text" && (
            <input
              type="text"
              value={values[field.id]}
              onChange={(e) => handleChange(field.id, e.target.value)}
              placeholder="Enter address..."
              required={field.required}
            />
          )}
          {field.type === "number" && (
            <input
              type="number"
              value={values[field.id]}
              onChange={(e) => handleChange(field.id, e.target.value)}
              required={field.required}
            />
          )}
          {field.type === "select" && (
            <select
              value={values[field.id]}
              onChange={(e) => handleChange(field.id, e.target.value)}
              required={field.required}
            >
              <option value="">Select...</option>
              {field.options.map((o) => (
                <option key={o} value={o}>{o}</option>
              ))}
            </select>
          )}
          {field.type === "yesno" && (
            <div className="yesno">
              {["Yes", "No"].map((opt) => (
                <button
                  key={opt}
                  type="button"
                  className={values[field.id] === opt ? "selected" : ""}
                  onMouseDown={(e) => e.preventDefault()}
                  onClick={() => handleChange(field.id, opt)}
                >
                  {opt}
                </button>
              ))}
            </div>
          )}
        </div>
      ))}
      <button type="submit" disabled={!allFilled}>Submit for Evaluation</button>
    </form>
  );
}

export default function App() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState(null);
  const [busy, setBusy] = useState(false);
  const endRef = useRef(null);

  useEffect(() => {
    const stored = localStorage.getItem("session_id");
    setSessionId(stored);
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send(overrideText) {
    const text = (overrideText ?? input).trim();
    if (!text || busy) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", content: text }]);
    setBusy(true);
    try {
      const res = await fetch(`${API}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, session_id: sessionId }),
      });
      const data = await res.json();
      if (data.session_id && data.session_id !== sessionId) {
        setSessionId(data.session_id);
        localStorage.setItem("session_id", data.session_id);
      }
      setMessages((m) => [...m, { role: "assistant", content: data.reply }]);
      if (data.form) {
        setMessages((m) => [...m, { role: "form", form: data.form }]);
      }
    } catch (e) {
      setMessages((m) => [
        ...m,
        { role: "assistant", content: `Error: ${e.message}` },
      ]);
    } finally {
      setBusy(false);
    }
  }

  function handleFormSubmit(values) {
    const summary = Object.entries(values)
      .map(([k, v]) => `${k}: ${v}`)
      .join(", ");
    setMessages((m) => m.filter((msg) => msg.role !== "form"));
    send(`Here are my answers: ${summary}`);
  }

  function resetSession() {
    localStorage.removeItem("session_id");
    setSessionId(null);
    setMessages([]);
  }

  return (
    <div className="app">
      <header>
        <h1>📋 T&amp;C Advisor</h1>
        <div className="meta">
          <span>{sessionId ? `session: ${sessionId.slice(0, 8)}…` : "new session"}</span>
          <button onClick={resetSession}>New chat</button>
        </div>
      </header>

      <main className="messages">
        {messages.length === 0 && (
          <div className="empty">
            <p>Tell me what kind of agreement you're evaluating.</p>
            <p className="hint">Example: "I want to install solar panels" or "I'm reviewing a rental lease"</p>
          </div>
        )}
        {messages.map((m, i) => {
          if (m.role === "form") {
            return (
              <div key={i} className="bubble assistant form-bubble">
                <SolarForm fields={m.form.fields} onSubmit={handleFormSubmit} />
              </div>
            );
          }
          return (
            <div key={i} className={`bubble ${m.role}`}>
              {m.content}
            </div>
          );
        })}
        {busy && <div className="bubble assistant typing">…</div>}
        <div ref={endRef} />
      </main>

      <footer>
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send();
            }
          }}
          placeholder="Type a message… (Enter to send, Shift+Enter for newline)"
          rows={2}
          disabled={busy}
        />
        <button onClick={send} disabled={busy || !input.trim()}>
          Send
        </button>
      </footer>
    </div>
  );
}