import { useEffect, useState } from "react";
import Sidebar from "../components/Sidebar.jsx";
import TopBar from "../components/TopBar.jsx";
import WelcomeScreen from "../components/WelcomeScreen.jsx";
import MessageList from "../components/MessageList.jsx";
import ChatComposer from "../components/ChatComposer.jsx";
import AuthModal from "../components/AuthModal.jsx";
import { getCurrentUser, loginUser, logoutUser, registerUser, TOKEN_KEY } from "../services/authService.js";

const API_BASE = "/api";
const STAGING_MODE = import.meta.env.VITE_LOECHAT_STAGING_MODE === "true";
const initialMessage = {
  id: "welcome",
  role: "system",
  content: STAGING_MODE
    ? "Private staging is connected to an experimental LoeLM checkpoint. Model replies are raw generated output and may be incoherent. This test chat stays in this browser session; do not enter private information."
    : "Welcome to LoeChat. Sign in to start a saved conversation."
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
    if (STAGING_MODE || !sessionStorage.getItem(TOKEN_KEY)) return () => { active = false; };

    getCurrentUser()
      .then(currentUser => {
        if (active && currentUser) setUser(currentUser);
      })
      .catch(() => {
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
      const credentials = { email: authForm.email, password: authForm.password };
      const data = authMode === "register"
        ? await registerUser(authForm)
        : await loginUser(credentials);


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
    setView("chat");
    try {
      await logoutUser();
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
    setView("chat");
    setError("");
    setInput("");
    setSidebarOpen(false);

    if (STAGING_MODE) {
      setActiveConversationId(null);
      setMessages([initialMessage]);
      return;
    }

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
    setView("chat");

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

    if (STAGING_MODE) {
      setInput("");
      setError("");
      setLoading(true);
      try {
        const result = await apiRequest("/staging/generate", {
          method: "POST",
          body: JSON.stringify({
            content: message,
            history: messages.filter(item => item.id !== "welcome" && ["user", "assistant"].includes(item.role))
              .slice(-6).map(item => ({ role: item.role, content: item.content }))
          })
        });
        if (result.source !== "model-generated" || typeof result.text !== "string") {
          throw new Error("Staging did not return an explicitly model-generated response.");
        }
        setMessages(previous => [
          ...previous.filter(item => item.id !== "welcome"),
          { id: crypto.randomUUID(), role: "user", content: message },
          { id: crypto.randomUUID(), role: "assistant", source: "model-generated", model: result.model,
            content: result.text, generatedTokens: result.generatedTokens, qualityCheck: result.responseCheck }
        ]);
      } catch (err) {
        setError(`The staging model request failed: ${err.message}`);
        setInput(message);
      } finally {
        setLoading(false);
      }
      return;
    }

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

      const generated = await apiRequest(
        `/ai/conversations/${conversationId}`,
        {
          method: "POST",
          body: JSON.stringify({
            content: message,
            history: messages
              .filter(item => item.id !== "welcome")
              .slice(-6)
              .map(item => ({ role: item.role, content: item.content }))
          })
        }
      );

      setMessages(previous => [
        ...previous.filter(item => item.id !== "welcome"),
        {
          id: generated.userMessage.id,
          role: generated.userMessage.role,
          content: generated.userMessage.content,
          createdAt: generated.userMessage.created_at
        },
        {
          id: generated.assistantMessage.id,
          role: generated.assistantMessage.role,
          content: generated.assistantMessage.content,
          createdAt: generated.assistantMessage.created_at,
          qualityCheck: generated.responseCheck
        }
      ]);

      setConversations(previous => {
        const updated = {
          id: conversationId,
          title: generated.conversation.title,
          updated_at: new Date().toISOString(),
          last_message: generated.assistantMessage.content
        };
        return [updated, ...previous.filter(item => item.id !== conversationId)];
      });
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
      <Sidebar
        isOpen={sidebarOpen}
        user={user}
        conversations={conversations}
        activeConversationId={activeConversationId}
        historyLoading={historyLoading}
        stagingMode={STAGING_MODE}
        onClose={() => setSidebarOpen(false)}
        onNewChat={startNewChat}
        onOpenConversation={openConversation}
        onArchiveConversation={archiveConversation}
        onLogout={logout}
      />

      <main className="main-panel">
        <TopBar
          user={user}
          pageTitle="LoeChat AI"
          stagingMode={STAGING_MODE}
          onOpenMenu={() => setSidebarOpen(true)}
          onSignIn={() => openAuth("login")}
          onLogout={logout}
        />

        {STAGING_MODE && <div className="staging-banner" role="status"><strong>PRIVATE MODEL STAGING</strong><span>loelm-seed-recovery-v3 · experimental · messages are not saved · never use private data</span></div>}
        {authSuccess && <div className="auth-toast" role="status">{authSuccess}</div>}

        <>
          <section className="chat-area">
            {messages.length === 1 && messages[0].id === "welcome" ? (
              <WelcomeScreen onChooseSuggestion={setInput} stagingMode={STAGING_MODE} />
            ) : (
              <MessageList messages={messages} loading={loading} stagingMode={STAGING_MODE} />
            )}
          </section>

          <ChatComposer
            input={input}
            onInputChange={setInput}
            onSubmit={sendMessage}
            loading={loading}
            user={user}
            stagingMode={STAGING_MODE}
            error={error}
          />
        </>
      </main>

      {showAuth && (
        <AuthModal
          mode={authMode}
          form={authForm}
          loading={authLoading}
          error={authError}
          onClose={() => setShowAuth(false)}
          onSubmit={submitAuth}
          onFormChange={updateAuthForm}
          onSwitchMode={() => {
            setAuthMode(authMode === "register" ? "login" : "register");
            setAuthError("");
          }}
        />
      )}
    </div>
  );
}
