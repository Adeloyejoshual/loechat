import { useState } from "react";

export default function TopBar({ user, onOpenMenu, onSignIn, onLogout, pageTitle = "LoeChat AI", stagingMode = false, conversationId = null }) {
  const [copied, setCopied] = useState(false);

  async function copyConversationId() {
    if (!conversationId) return;
    try {
      await navigator.clipboard.writeText(String(conversationId));
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      setCopied(false);
    }
  }

  return (
    <header className="topbar">
      <button className="icon-button menu-button" onClick={onOpenMenu} aria-label="Open menu">☰</button>
      <div className="topbar-heading">
        <div className="model-selector">
          <strong>{pageTitle}</strong>
          <span className="model-badge">{stagingMode ? "Staging" : pageTitle === "LoeChat AI" ? "Preview" : "Research"}</span>
        </div>
        <div className="conversation-id" title={conversationId ? `Conversation ID: ${conversationId}` : "A conversation ID is created when the first message is sent."}>
          <span>Chat ID</span>
          {conversationId
            ? <><code>{conversationId}</code><button type="button" onClick={copyConversationId} aria-label="Copy conversation ID">{copied ? "Copied" : "Copy"}</button></>
            : <small>{stagingMode ? "Session only" : "Assigned on first message"}</small>}
        </div>
      </div>
      {user ? (
        <button className="account-control" onClick={onLogout} title="Sign out">
          <span className="profile-button">{user.name.charAt(0).toUpperCase()}</span>
          <span className="account-control-name">{user.name}</span>
        </button>
      ) : stagingMode ? <span className="staging-session-label">Test session</span> : <button className="auth-open-button" onClick={onSignIn}>Sign in</button>}
    </header>
  );
}
