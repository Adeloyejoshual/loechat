
import { useState } from "react";

const initialMessage = {
  id: "welcome",
  role: "assistant",
  content: "Hello! I'm LoeChat AI. I'm being prepared to become your personal AI assistant. What would you like to explore?"
};

export default function App() {
  const [messages, setMessages] = useState([initialMessage]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [error, setError] = useState("");

  async function sendMessage(event) {
    event.preventDefault();

    const message = input.trim();

    if (!message || loading) return;

    const userMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: message
    };

    setMessages(previous => [...previous, userMessage]);
    setInput("");
    setError("");
    setLoading(true);

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          message,
          conversationId: "default"
        })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.message || "Unable to contact LoeChat AI.");
      }

      setMessages(previous => [
        ...previous,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: data.reply
        }
      ]);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function newChat() {
    setMessages([initialMessage]);
    setInput("");
    setError("");
    setSidebarOpen(false);
  }

  return (
    <div className="app-shell">

      {sidebarOpen && (
        <div
          className="mobile-overlay"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-icon">L</div>
          <span>LoeChat</span>
          <button
            className="icon-button close-sidebar"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close sidebar"
          >
            ×
          </button>
        </div>

        <button className="new-chat-button" onClick={newChat}>
          <span>＋</span> New chat
        </button>

        <div className="sidebar-label">WORKSPACE</div>

        <div className="sidebar-item active">
          <span>▤</span> New conversation
        </div>

        <div className="sidebar-bottom">
          <div className="account-avatar">L</div>
          <div>
            <strong>LoeChat AI</strong>
            <small>Personal AI assistant</small>
          </div>
        </div>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <button
            className="icon-button menu-button"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open menu"
          >
            ☰
          </button>

          <div className="model-selector">
            <strong>LoeChat AI</strong>
            <span className="model-badge">Preview</span>
          </div>

          <button className="profile-button" title="Account">
            L
          </button>
        </header>

        <section className="chat-area">
          {messages.length === 1 ? (
            <div className="welcome-screen">
              <div className="welcome-logo">L</div>
              <h1>What can I help you with?</h1>
              <p>
                Welcome to LoeChat. Your own AI experience
                is taking shape.
              </p>

              <div className="suggestion-grid">
                <button onClick={() => setInput("Explain how artificial intelligence works.")}>
                  <strong>Learn something</strong>
                  <span>Understand a new topic</span>
                </button>

                <button onClick={() => setInput("Help me write a professional document.")}>
                  <strong>Write something</strong>
                  <span>Create and improve content</span>
                </button>

                <button onClick={() => setInput("Help me understand programming.")}>
                  <strong>Explore coding</strong>
                  <span>Learn software development</span>
                </button>

                <button onClick={() => setInput("Help me solve a difficult problem.")}>
                  <strong>Solve a problem</strong>
                  <span>Think through an idea</span>
                </button>
              </div>
            </div>
          ) : (
            <div className="messages">
              {messages.map(message => (
                <div
                  key={message.id}
                  className={`message-row ${message.role}`}
                >
                  <div className="message-avatar">
                    {message.role === "assistant" ? "L" : "Y"}
                  </div>

                  <div className="message-content">
                    <strong>
                      {message.role === "assistant" ? "LoeChat" : "You"}
                    </strong>
                    <p>{message.content}</p>
                  </div>
                </div>
              ))}

              {loading && (
                <div className="loading-message">
                  LoeChat is preparing a response...
                </div>
              )}
            </div>
          )}
        </section>

        <footer className="composer-area">
          {error && (
            <div className="error-message">
              {error}
            </div>
          )}

          <form className="composer" onSubmit={sendMessage}>
            <textarea
              value={input}
              onChange={event => setInput(event.target.value)}
              onKeyDown={event => {
                if (
                  event.key === "Enter" &&
                  !event.shiftKey
                ) {
                  event.preventDefault();
                  event.currentTarget.form.requestSubmit();
                }
              }}
              placeholder="Message LoeChat..."
              rows={2}
              disabled={loading}
            />

            <div className="composer-bottom">
              <span className="composer-note">
                AI responses will be available when the model is connected.
              </span>

              <button
                className="send-button"
                type="submit"
                disabled={!input.trim() || loading}
                aria-label="Send message"
              >
                ↑
              </button>
            </div>
          </form>

          <p className="disclaimer">
            LoeChat AI can make mistakes. Verify important information.
          </p>
        </footer>
      </main>
    </div>
  );
}
