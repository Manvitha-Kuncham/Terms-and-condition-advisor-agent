import { useState, useEffect, useRef } from "react";
import "./App.css";

const API = "http://127.0.0.1:8000";

export default function App() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState(null);
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const endRef = useRef(null);
  const fileRef = useRef(null);

  useEffect(() => {
    const stored = localStorage.getItem("session_id");
    setSessionId(stored);
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send() {
    const text = input.trim();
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
    } catch (e) {
      setMessages((m) => [
        ...m,
        { role: "assistant", content: `Error: ${e.message}` },
      ]);
    } finally {
      setBusy(false);
    }
  }

  async function uploadFile(file) {
    if (!file || !sessionId) {
      // If no session yet, create one by sending a dummy message first
      if (!sessionId) {
        setMessages((m) => [
          ...m,
          { role: "system", content: "Please start a conversation first before uploading." },
        ]);
        return;
      }
    }
    setUploading(true);
    setMessages((m) => [
      ...m,
      { role: "user", content: `📎 Uploading: ${file.name}…` },
    ]);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("session_id", sessionId);
      const res = await fetch(`${API}/upload`, { method: "POST", body: form });
      const data = await res.json();
      if (!data.success) {
        setMessages((m) => [
          ...m,
          { role: "assistant", content: `Upload failed: ${data.error}` },
        ]);
        return;
      }
      // Tell the agent about the uploaded file
      const filePath = data.file_path;
      setMessages((m) => [
        ...m,
        { role: "user", content: `I've uploaded my agreement document: ${file.name}` },
      ]);
      setBusy(true);
      const chatRes = await fetch(`${API}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: `The document has been saved at: ${filePath}. Please parse and analyze it now.`,
          session_id: sessionId,
        }),
      });
      const chatData = await chatRes.json();
      setMessages((m) => [...m, { role: "assistant", content: chatData.reply }]);
    } catch (e) {
      setMessages((m) => [
        ...m,
        { role: "assistant", content: `Upload error: ${e.message}` },
      ]);
    } finally {
      setUploading(false);
      setBusy(false);
    }
  }

  function handleFileChange(e) {
    const file = e.target.files?.[0];
    if (file) uploadFile(file);
    e.target.value = "";
  }

  function resetSession() {
    localStorage.removeItem("session_id");
    setSessionId(null);
    setMessages([]);
  }

  function renderMessage(content) {
    // Very basic: bold **text**, render ⚠ ✓ ◐ with colored spans
    const lines = content.split("\n");
    return lines.map((line, i) => {
      let className = "";
      if (line.startsWith("⚠")) className = "unfavorable";
      else if (line.startsWith("✓")) className = "favorable";
      else if (line.startsWith("◐")) className = "in_between";
      return (
        <span key={i} className={className}>
          {line}
          {i < lines.length - 1 && <br />}
        </span>
      );
    });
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
            <p className="hint">Example: "I want to install solar panels on my home" or "I'm reviewing a rental lease"</p>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`bubble ${m.role}`}>
            {renderMessage(m.content)}
          </div>
        ))}
        {(busy || uploading) && <div className="bubble assistant typing">…</div>}
        <div ref={endRef} />
      </main>

      <footer>
        <input
          type="file"
          ref={fileRef}
          accept=".pdf,.docx,.doc"
          style={{ display: "none" }}
          onChange={handleFileChange}
        />
        <button
          className="upload-btn"
          onClick={() => fileRef.current?.click()}
          disabled={busy || uploading || !sessionId}
          title={!sessionId ? "Start a conversation first" : "Upload PDF or DOCX"}
        >
          📎
        </button>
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
        <button onClick={send} disabled={busy || uploading || !input.trim()}>
          Send
        </button>
      </footer>
    </div>
  );
}
