import { useEffect, useState } from "react";

const API_BASE = "/api";
const TOKEN_KEY = "loechat_session_token";
const initialMessage = {
  id: "welcome",
  role: "assistant",
  content: "Hello! I'm LoeChat AI. I'm being prepared to become your personal AI assistant. What would you like to explore?"
};

async function apiRequest(path, options = {}) {
  const token = sessionStorage.getItem(TOKEN_KEY);
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {})
    }
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.message || "The request could not be completed.");
  }
  return data;
}

export default function HomePage() {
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
  const [authForm, setAuthForm] = useState({ name: "", email: "", password: "" });
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [historyLoading, setHistoryLoading] = useState(false);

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

  useEffect(() => {
    let active = true;

    if (!user) {
      setConversations([]);
      setActiveConversationId(null);
      setMessages([initialMessage]);
      return () => { active = false; };
    }

    setHistoryLoading(true);
    apiRequest("/conversations")
      .then(data => {
        if (active) setConversations(data.conversations || []);
      })
      .catch(err => {
        if (active) setError(`Could not load chat history: ${err.message}`);
      })
      .finally(() => {
        if (active) setHistoryLoading(false);
      });

    return () => { active = false; };
  }, [user?.id]);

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

      if (!response.ok) throw new Error(data.message || "Authentication failed.");

      sessionStorage.setItem(TOKEN_KEY, data.token);
      setUser(data.user);
      setAuthForm({ name: "", email: "", password: "" });
      setAuthSuccess(data.message || "You're signed in.");
      setShowAuth(false);
      setAuthError("");
      setActiveConversationId(null);
      setMessages([initialMessage]);
    } catch (err) {
      setAuthError(err.message || "Unable to connect. Please try again.");
    } finally {
      setAuthLoading(false);
    }
  }

  async function logout() {
    try {
      await apiRequest("/auth/logout", { method: "POST" });
    } catch {
      // Always clear the local session when the user chooses to sign out.
    } finally {
      sessionStorage.removeItem(TOKEN_KEY);
      setUser(null);
      setConversations([]);
      setActiveConversationId(null);
      setMessages([initialMessage]);
      setAuthSuccess("You have been signed out.");
      setShowAuth(false);
    }
  }

  async function startNewChat() {
    setError("");
    setInput("");
    setSidebarOpen(false);

    if (!user) {
      setActiveConversationId(null);
      setMessages([initialMessage]);
      openAuth("login");
      setAuthError("Sign in to save and access your chat history.");
      return;
    }

    try {
      const data = await apiRequest("/conversations", {
        method: "POST",
        body: JSON.stringify({ title: "New chat" })
      });
      const conversation = data.conversation;
      setConversations(previous => [
        conversation,
        ...previous.filter(item => item.id !== conversation.id)
      ]);
      setActiveConversationId(conversation.id);
      setMessages([initialMessage]);
    } catch (err) {
      setError(`Could not create a new chat: ${err.message}`);
    }
  }

  async function openConversation(conversationId) {
    if (!user || loading) return;

    setHistoryLoading(true);
    setError("");
    setSidebarOpen(false);

    try {
      const data = await apiRequest(`/conversations/${conversationId}/messages`);
      setActiveConversationId(data.conversation.id);
      const loadedMessages = (data.messages || []).map(message => ({
        id: message.id,
        role: message.role,
        content: message.content,
        createdAt: message.created_at
      }));
      setMessages(loadedMessages.length ? loadedMessages : [initialMessage]);
    } catch (err) {
      setError(`Could not open this conversation: ${err.message}`);
    } finally {
      setHistoryLoading(false);
    }
  }

  async function archiveConversation(conversationId, event) {
    event.stopPropagation();
    try {
      await apiRequest(`/conversations/${conversationId}`, { method: "DELETE" });
      setConversations(previous => previous.filter(item => item.id !== conversationId));
      if (activeConversationId === conversationId) {
        setActiveConversationId(null);
        setMessages([initialMessage]);
      }
    } catch (err) {
      setError(`Could not archive this chat: ${err.message}`);
    }
  }

  async function sendMessage(event) {
    event.preventDefault();
    const message = input.trim();
    if (!message || loading) return;

    if (!user) {
      openAuth("login");
      setAuthError("Please sign in before starting a saved conversation.");
      return;
    }

    setInput("");
    setError("");
    setLoading(true);

    try {
      let conversationId = activeConversationId;

      if (!conversationId) {
        const created = await apiRequest("/conversations", {
          method: "POST",
          body: JSON.stringify({ title: "New chat" })
        });
        conversationId = created.conversation.id;
        setActiveConversationId(conversationId);
        setConversations(previous => [created.conversation, ...previous]);
      }

      const saved = await apiRequest(
        `/conversations/${conversationId}/messages`,
        {
          method: "POST",
          body: JSON.stringify({ content: message })
        }
      );

      setMessages(previous => [
        ...previous.filter(item => item.id !== "welcome"),
        {
          id: saved.message.id,
          role: saved.message.role,
          content: saved.message.content,
          createdAt: saved.message.created_at
        }
      ]);

      setConversations(previous => {
        const updated = {
          id: conversationId,
          title: saved.conversation.title,
          updated_at: new Date().toISOString(),
          last_message: saved.message.content
        };
        return [updated, ...previous.filter(item => item.id !== conversationId)];
      });

      // The message is safely stored. LoeLM is not connected yet, so no
      // generated assistant response is created or saved at this stage.
    } catch (err) {
      setError(`Your message could not be saved: ${err.message}`);
      setInput(message);
    } finally {
      setLoading(false);
    }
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

        <button className="new-chat-button" onClick={startNewChat}>
          <span>＋</span> New chat
        </button>

        <div className="sidebar-label">YOUR CHATS</div>
        <div className="conversation-list">
          {!user && <div className="history-empty">Sign in to keep your conversations.</div>}
          {user && historyLoading && conversations.length === 0 && (
            <div className="history-empty">Loading your chats...</div>
          )}
          {user && !historyLoading && conversations.length === 0 && (
            <div className="history-empty">Your saved chats will appear here.</div>
          )}
          {conversations.map(conversation => (
            <div
              key={conversation.id}
              className={`conversation-item ${activeConversationId === conversation.id ? "selected" : ""}`}
            >
              <button className="conversation-open" onClick={() => openConversation(conversation.id)}>
                <span className="conversation-icon">▤</span>
                <span className="conversation-title">{conversation.title || "New chat"}</span>
              </button>
              <button
                className="conversation-archive"
                onClick={event => archiveConversation(conversation.id, event)}
                aria-label="Archive conversation"
                title="Archive conversation"
              >×</button>
            </div>
          ))}
        </div>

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
          {messages.length === 1 && messages[0].id === "welcome" ? (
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
              {loading && <div className="loading-message">Saving your message...</div>}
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
              placeholder={user ? "Message LoeChat..." : "Sign in to save your messages..."}
              rows={2}
              disabled={loading}
            />
            <div className="composer-bottom">
              <span className="composer-note">Your messages are saved to your LoeChat account.</span>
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
