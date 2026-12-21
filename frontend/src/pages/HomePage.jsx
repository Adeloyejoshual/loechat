import { useEffect, useState } from "react";
import Sidebar from "../components/Sidebar.jsx";
import TopBar from "../components/TopBar.jsx";
import WelcomeScreen from "../components/WelcomeScreen.jsx";
import MessageList from "../components/MessageList.jsx";
import ChatComposer from "../components/ChatComposer.jsx";
import AuthModal from "../components/AuthModal.jsx";
import ChatDebugPanel from "../components/ChatDebugPanel.jsx";
import { getCurrentUser, loginUser, logoutUser, registerUser, TOKEN_KEY } from "../services/authService.js";
import { conversationIdFromPath, conversationPath } from "../services/conversationPath.js";
import "../styles/chat-debug.css";

const API_BASE = "/api";
const STAGING_MODE = import.meta.env.VITE_LOECHAT_STAGING_MODE === "true";
const timeNow = () => new Date().toLocaleTimeString();
function setConversationUrl(conversationId, replace = false) {
  const path = conversationPath(conversationId);
  const method = replace ? "replaceState" : "pushState";
  window.history[method]({}, "", path);
}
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
    const error = new Error(data.message || "The request could not be completed.");
    error.status = response.status;
    error.code = data.error || null;
    error.upstreamStatus = data.upstreamStatus || null;
    error.upstreamCode = data.upstreamCode || null;
    error.upstreamDiagnostics = data.upstreamDiagnostics || null;
    error.webSearch = data.webSearch || null;
    throw error;
  }
  if (data && typeof data === "object") {
    Object.defineProperty(data, "_httpStatus", { value: response.status, enumerable: false });
  }
  return data;
}

export default function HomePage() {
  const [messages, setMessages] = useState([initialMessage]);
  const [input, setInput] = useState("");
  const [webSearchEnabled, setWebSearchEnabled] = useState(false);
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
  const [initialPathConversationId] = useState(() => conversationIdFromPath(window.location.pathname));
  const [historyLoading, setHistoryLoading] = useState(false);
  const [lastRequest, setLastRequest] = useState(null);
  const [lastResponse, setLastResponse] = useState(null);
  const [lastError, setLastError] = useState(null);
  const [lastSubmittedMessage, setLastSubmittedMessage] = useState("");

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
      .then(async data => {
        if (!active) return;
        setConversations(data.conversations || []);
        if (initialPathConversationId) {
          try {
            const conversationData = await apiRequest(`/conversations/${initialPathConversationId}/messages`);
            if (!active) return;
            setActiveConversationId(conversationData.conversation.id);
            const loadedMessages = (conversationData.messages || []).map(message => ({
              id: message.id,
              role: message.role,
              content: message.content,
              createdAt: message.created_at
            }));
            setMessages(loadedMessages.length ? loadedMessages : [initialMessage]);
            setConversationUrl(conversationData.conversation.id, true);
          } catch (error) {
            if (!active) return;
            setConversationUrl(null, true);
            setError(`Could not open this conversation: ${error.message}`);
          }
        }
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
    setConversationUrl(null);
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
    setConversationUrl(null);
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

  async function openConversation(conversationId, { syncPath = true } = {}) {
    if (!user || loading) return;

    setHistoryLoading(true);
    setError("");
    setSidebarOpen(false);

    try {
      const data = await apiRequest(`/conversations/${conversationId}/messages`);
      setActiveConversationId(data.conversation.id);
      if (syncPath) setConversationUrl(data.conversation.id);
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

  useEffect(() => {
    if (STAGING_MODE) return undefined;
    const handlePopState = () => {
      const conversationId = conversationIdFromPath(window.location.pathname);
      if (conversationId && user) {
        openConversation(conversationId, { syncPath: false });
      } else if (!conversationId) {
        setActiveConversationId(null);
        setMessages([initialMessage]);
      }
    };
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, [user?.id, loading]);

  async function archiveConversation(conversationId, event) {
    event.stopPropagation();
    try {
      await apiRequest(`/conversations/${conversationId}`, { method: "DELETE" });
      setConversations(previous => previous.filter(item => item.id !== conversationId));
      if (activeConversationId === conversationId) {
        setActiveConversationId(null);
        setConversationUrl(null);
        setMessages([initialMessage]);
      }
    } catch (err) {
      setError(`Could not archive this chat: ${err.message}`);
    }
  }

  async function sendMessage(event, retryContent = "") {
    event?.preventDefault?.();
    const message = (retryContent || input).trim();
    if (!message || loading) return;
    setLastSubmittedMessage(message);
    setLastError(null);
    setLastResponse(null);

    if (STAGING_MODE) {
      setError("");
      setLoading(true);
      let stagingAccessKey = sessionStorage.getItem("LOECHAT_STAGING_ACCESS_KEY") || "";
      if (!stagingAccessKey) {
        stagingAccessKey = window.prompt("Enter the private staging access key (kept only in this browser tab):") || "";
        if (!stagingAccessKey.trim()) {
          setError("A staging access key is required to send messages in private staging.");
          setLoading(false);
          return;
        }
        stagingAccessKey = stagingAccessKey.trim();
        sessionStorage.setItem("LOECHAT_STAGING_ACCESS_KEY", stagingAccessKey);
      }
      setInput("");
      const history = messages.filter(item => item.id !== "welcome" && ["user", "assistant"].includes(item.role)).slice(-6);
      const requestPath = "/staging/generate";
      setLastRequest({
        url: `${API_BASE}${requestPath}`,
        method: "POST",
        time: timeNow(),
        payload: { content: "[redacted]", contentCharacters: message.length, historyTurns: history.length, historyContents: "[redacted]" }
      });
      try {
        const result = await apiRequest(requestPath, {
          method: "POST",
          headers: { "X-LoeChat-Staging-Key": stagingAccessKey },
          body: JSON.stringify({
            content: message,
            history: messages.filter(item => item.id !== "welcome" && ["user", "assistant"].includes(item.role))
              .slice(-6).map(item => ({ role: item.role, content: item.content }))
          })
        });
        setLastResponse({
          status: result._httpStatus,
          time: timeNow(),
          data: { success: result.success, source: result.source, model: result.model, generatedTokens: result.generatedTokens,
            outputCharacters: typeof result.text === "string" ? result.text.length : 0, responseCheck: result.responseCheck }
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
        if (err.status === 401) sessionStorage.removeItem("LOECHAT_STAGING_ACCESS_KEY");
        setLastError({ status: err.status, time: timeNow(), message: err.message || "The staging request failed." });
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
    if (!activeConversationId) {
      setLastRequest({ url: `${API_BASE}/conversations`, method: "POST", time: timeNow(), payload: { title: "New chat" } });
    }

    try {
      let conversationId = activeConversationId;

      if (!conversationId) {
        const created = await apiRequest("/conversations", {
          method: "POST",
          body: JSON.stringify({ title: "New chat" })
        });
        conversationId = created.conversation.id;
        setActiveConversationId(conversationId);
        setConversationUrl(conversationId);
        setConversations(previous => [created.conversation, ...previous]);
      }

      const requestPath = `/ai/conversations/${conversationId}`;
      const history = messages
        .filter(item => item.id !== "welcome")
        .slice(-6)
        .map(item => ({ role: item.role, content: item.content }));
      setLastRequest({
        url: `${API_BASE}${requestPath}`,
        method: "POST",
        time: timeNow(),
        payload: { content: "[redacted]", contentCharacters: message.length,
          historyTurns: history.length, historyContents: "[redacted]", conversationId, webSearch: webSearchEnabled }
      });
      const generated = await apiRequest(requestPath, {
        method: "POST",
        body: JSON.stringify({ content: message, history, webSearch: webSearchEnabled })
      });
      setLastResponse({
        status: generated._httpStatus,
        time: timeNow(),
        data: { success: generated.success, model: generated.model,
          userMessageId: generated.userMessage?.id, assistantMessageId: generated.assistantMessage?.id,
          conversationId: generated.conversation?.id, responseCheck: generated.responseCheck,
          webSearch: generated.webSearch ? { attempted: generated.webSearch.used === true, succeeded: generated.webSearch.used === true, provider: generated.webSearch.provider || null, resultCount: generated.webSearch.results?.length || 0, contextIncluded: generated.webSearch.contextIncluded || false } : { attempted: webSearchEnabled, succeeded: false, resultCount: 0 } }
      });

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
          source: generated.responseCheck?.status === "template-response" ? "built-in" : "model-generated",
          model: generated.model,
          qualityCheck: generated.responseCheck,
          webSources: generated.webSearch?.results || []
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
      const safeMessage = err.message || "The chat request failed.";
      setLastError({ status: err.status, code: err.code, upstreamStatus: err.upstreamStatus, upstreamCode: err.upstreamCode, upstreamDiagnostics: err.upstreamDiagnostics, webSearch: err.webSearch, time: timeNow(), message: safeMessage });
      if (err.webSearch?.attempted && err.webSearch.succeeded) {
        setError(`Web search returned ${err.webSearch.resultCount} result(s), but LoeLM could not finish the answer: ${safeMessage}`);
      } else if (err.webSearch?.attempted) {
        setError(`Web search could not be completed: ${safeMessage}`);
      } else {
        setError(`Your message could not be saved: ${safeMessage}`);
      }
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

          <ChatDebugPanel
            apiBase={API_BASE}
            stagingMode={STAGING_MODE}
            authenticated={Boolean(user)}
            conversationId={activeConversationId}
            lastRequest={lastRequest}
            lastResponse={lastResponse}
            lastError={lastError}
            onRetry={lastSubmittedMessage ? () => sendMessage(null, lastSubmittedMessage) : null}
            retryDisabled={loading}
          />

          <ChatComposer
            input={input}
            onInputChange={setInput}
            onSubmit={sendMessage}
            loading={loading}
            user={user}
            stagingMode={STAGING_MODE}
            webSearchEnabled={webSearchEnabled}
            onWebSearchChange={setWebSearchEnabled}
            error={error}
            fallbackSources={lastError?.webSearch?.results || []}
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
