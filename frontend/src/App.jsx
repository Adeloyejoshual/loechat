import { useEffect, useState } from "react";

const API_BASE = "/api";
const TOKEN_KEY = "loechat_session_token";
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
  const [authMode, setAuthMode] = useState("login");
  const [showAuth, setShowAuth] = useState(false);
  const [authLoading, setAuthLoading] = useState(false);
  const [authError, setAuthError] = useState("");
  const [authSuccess, setAuthSuccess] = useState("");
  const [user, setUser] = useState(null);
  const [authForm, setAuthForm] = useState({
    name: "",
    email: "",
    password: ""
  });

  useEffect(() => {
    let active = true;
    const token = sessionStorage.getItem(TOKEN_KEY);

    if (!token) return () => { active = false; };

    fetch(`${API_BASE}/auth/me`, {
      headers: { Authorization: `Bearer ${token}` }
    })
      .then(async response => {
        const data = await response.json();
        if (!response.ok) throw new Error(data.message || "Session expired.");
        if (active) setUser(data.user);
      })
      .catch(() => {
        sessionStorage.removeItem(TOKEN_KEY);
        if (active) setUser(null);
      });

    return () => { active = false; };
  }, []);

  function updateAuthForm(event) {
    const { name, value } = event.target;
    setAuthForm(previous => ({ ...previous, [name]: value }));
  }

  async function submitAuth(event) {
    event.preventDefault();
    if (authLoading) return;

    setAuthLoading(true);
    setAuthError("");
    setAuthSuccess("");

    try {
      const endpoint = authMode === "register" ? "register" : "login";
      const payload = authMode === "register"
        ? authForm
        : { email: authForm.email, password: authForm.password };

      const response = await fetch(`${API_BASE}/auth/${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.message || "Authentication failed.");
      }

      sessionStorage.setItem(TOKEN_KEY, data.token);
      setUser(data.user);
      setAuthForm({ name: "", email: "", password: "" });
      setAuthSuccess(data.message || "You're signed in.");
      setShowAuth(false);
      setAuthError("");
    } catch (err) {
      setAuthError(err.message || "Unable to connect. Please try again.");
    } finally {
      setAuthLoading(false);
    }
  }

  async function logout() {
    const token = sessionStorage.getItem(TOKEN_KEY);
    try {
      if (token) {
        await fetch(`${API_BASE}/auth/logout`, {
          method: "POST",
          headers: { Authorization: `Bearer ${token}` }
        });
      }
    } catch {
      // Clear the browser session even if the network request fails.
    } finally {
      sessionStorage.removeItem(TOKEN_KEY);
      setUser(null);
      setAuthSuccess("You have been signed out.");
      setShowAuth(false);
    }
  }

  async function sendMessage(event) {
    event.preventDefault();
    const message = input.trim();
    if (!message || loading) return;

    setMessages(previous => [...previous, {
      id: crypto.randomUUID(),
      role: "user",
      content: message
    }]);
    setInput("");
    setError("");
    setLoading(true);

    try {
      const token = sessionStorage.getItem(TOKEN_KEY);
      const response = await fetch(`${API_BASE}/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {})
        },
        body: JSON.stringify({ message, conversationId: "default" })
      });
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.message || "Unable to contact LoeChat AI.");
      }

      setMessages(previous => [...previous, {
        id: crypto.randomUUID(),
        role: "assistant",
        content: data.reply
      }]);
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

  function openAuth(mode = "login") {
    setAuthMode(mode);
    setAuthError("");
    setAuthSuccess("");
    setShowAuth(true);
  }

  return (
    <div className="app-shell">
      {sidebarOpen && (
        <div className="mobile-overlay" onClick={() => setSidebarOpen(false)} />
      )}

      <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-icon">L</div>
          <span>LoeChat</span>
          <button className="icon-button close-sidebar" onClick={() => setSidebarOpen(false)} aria-label="Close sidebar">×</button>
        </div>

        <button className="new-chat-button" onClick={newChat}>
          <span>＋</span> New chat
        </button>

        <div className="sidebar-label">WORKSPACE</div>
        <div className="sidebar-item active"><span>▤</span> New conversation</div>

        <div className="sidebar-bottom">
          <div className="account-avatar">{user?.name?.charAt(0)?.toUpperCase() || "L"}</div>
          <div className="sidebar-account">
            <strong>{user?.name || "LoeChat AI"}</strong>
            <small>{user?.email || "Personal AI assistant"}</small>
          </div>
          {user && <button className="sign-out-small" onClick={logout}>Sign out</button>}
        </div>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <button className="icon-button menu-button" onClick={() => setSidebarOpen(true)} aria-label="Open menu">☰</button>
          <div className="model-selector">
            <strong>LoeChat AI</strong>
            <span className="model-badge">Preview</span>
          </div>
          {user ? (
            <button className="account-control" onClick={logout} title="Sign out">
              <span className="profile-button">{user.name.charAt(0).toUpperCase()}</span>
              <span className="account-control-name">{user.name}</span>
            </button>
          ) : (
            <button className="auth-open-button" onClick={() => openAuth("login")}>Sign in</button>
          )}
        </header>

        {authSuccess && <div className="auth-toast" role="status">{authSuccess}</div>}

        <section className="chat-area">
          {messages.length === 1 ? (
            <div className="welcome-screen">
              <div className="welcome-logo">L</div>
              <h1>What can I help you with?</h1>
              <p>Welcome to LoeChat. Your own AI experience is taking shape.</p>
              <div className="suggestion-grid">
                <button onClick={() => setInput("Explain how artificial intelligence works.")}>
                  <strong>Learn something</strong><span>Understand a new topic</span>
                </button>
                <button onClick={() => setInput("Help me write a professional document.")}>
                  <strong>Write something</strong><span>Create and improve content</span>
                </button>
                <button onClick={() => setInput("Help me understand programming.")}>
                  <strong>Explore coding</strong><span>Learn software development</span>
                </button>
                <button onClick={() => setInput("Help me solve a difficult problem.")}>
                  <strong>Solve a problem</strong><span>Think through an idea</span>
                </button>
              </div>
            </div>
          ) : (
            <div className="messages">
              {messages.map(message => (
                <div key={message.id} className={`message-row ${message.role}`}>
                  <div className="message-avatar">{message.role === "assistant" ? "L" : "Y"}</div>
                  <div className="message-content">
                    <strong>{message.role === "assistant" ? "LoeChat" : "You"}</strong>
                    <p>{message.content}</p>
                  </div>
                </div>
              ))}
              {loading && <div className="loading-message">LoeChat is preparing a response...</div>}
            </div>
          )}
        </section>

        <footer className="composer-area">
          {error && <div className="error-message">{error}</div>}
          <form className="composer" onSubmit={sendMessage}>
            <textarea
              value={input}
              onChange={event => setInput(event.target.value)}
              onKeyDown={event => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  event.currentTarget.form.requestSubmit();
                }
              }}
              placeholder="Message LoeChat..."
              rows={2}
              disabled={loading}
            />
            <div className="composer-bottom">
              <span className="composer-note">AI responses will be available when the model is connected.</span>
              <button className="send-button" type="submit" disabled={!input.trim() || loading} aria-label="Send message">↑</button>
            </div>
          </form>
          <p className="disclaimer">LoeChat AI can make mistakes. Verify important information.</p>
        </footer>
      </main>

      {showAuth && (
        <div className="auth-modal-backdrop" role="presentation" onMouseDown={event => {
          if (event.target === event.currentTarget) setShowAuth(false);
        }}>
          <section className="auth-modal" role="dialog" aria-modal="true" aria-labelledby="auth-title">
            <button className="auth-close" onClick={() => setShowAuth(false)} aria-label="Close">×</button>
            <div className="auth-logo">L</div>
            <h2 id="auth-title">{authMode === "register" ? "Create your account" : "Welcome back"}</h2>
            <p className="auth-subtitle">{authMode === "register" ? "Create your LoeChat account to get started." : "Sign in to continue to LoeChat AI."}</p>

            <form className="auth-form" onSubmit={submitAuth}>
              {authMode === "register" && (
                <label>
                  Full name
                  <input name="name" type="text" autoComplete="name" value={authForm.name} onChange={updateAuthForm} minLength={2} maxLength={120} required />
                </label>
              )}
              <label>
                Email address
                <input name="email" type="email" autoComplete="email" value={authForm.email} onChange={updateAuthForm} maxLength={320} required />
              </label>
              <label>
                Password
                <input name="password" type="password" autoComplete={authMode === "register" ? "new-password" : "current-password"} value={authForm.password} onChange={updateAuthForm} minLength={authMode === "register" ? 10 : undefined} maxLength={128} required />
                {authMode === "register" && <small>Use at least 10 characters.</small>}
              </label>

              {authError && <div className="auth-form-error" role="alert">{authError}</div>}
              <button className="auth-submit" type="submit" disabled={authLoading}>
                {authLoading ? "Please wait..." : authMode === "register" ? "Create account" : "Sign in"}
              </button>
            </form>

            <p className="auth-switch">
              {authMode === "register" ? "Already have an account?" : "New to LoeChat?"}
              <button onClick={() => {
                setAuthMode(authMode === "register" ? "login" : "register");
                setAuthError("");
              }}>
                {authMode === "register" ? "Sign in" : "Create an account"}
              </button>
            </p>
          </section>
        </div>
      )}
    </div>
  );
}
