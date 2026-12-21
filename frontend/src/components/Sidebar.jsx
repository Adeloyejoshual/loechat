import { useMemo, useState } from "react";

export default function Sidebar({
  isOpen, user, conversations, activeConversationId, historyLoading, stagingMode = false,
  onClose, onNewChat, onOpenConversation, onArchiveConversation, onLogout
}) {
  const [searchTerm, setSearchTerm] = useState("");
  const visibleConversations = useMemo(() => {
    const query = searchTerm.trim().toLocaleLowerCase();
    return query ? conversations.filter(item => String(item.title || "New chat").toLocaleLowerCase().includes(query)) : conversations;
  }, [conversations, searchTerm]);

  return (
    <>
      {isOpen && <div className="mobile-overlay" onClick={onClose} />}
      <aside className={`sidebar ${isOpen ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-icon">L</div>
          <span>LoeChat</span>
          <button className="icon-button close-sidebar" onClick={onClose} aria-label="Close sidebar">×</button>
        </div>
        <button className="new-chat-button" onClick={onNewChat}><span>＋</span> New chat</button>
        <div className="sidebar-label">{stagingMode ? "STAGING SESSION" : "YOUR CHATS"}</div>
        {user && conversations.length > 0 && (
          <label className="chat-history-search">
            <span aria-hidden="true">⌕</span>
            <input
              type="search"
              value={searchTerm}
              onChange={event => setSearchTerm(event.target.value)}
              placeholder="Search chats"
              aria-label="Search conversation history"
            />
            {searchTerm && <button type="button" onClick={() => setSearchTerm("")} aria-label="Clear chat search">×</button>}
          </label>
        )}
        <div className="conversation-list">
          {!user && <div className="history-empty">{stagingMode ? "Messages exist only in this page session; nothing is saved." : "Sign in to keep your conversations."}</div>}
          {user && historyLoading && conversations.length === 0 && <div className="history-empty">Loading your chats...</div>}
          {user && !historyLoading && conversations.length === 0 && <div className="history-empty">Your saved chats will appear here.</div>}
          {user && !historyLoading && conversations.length > 0 && visibleConversations.length === 0 && (
            <div className="history-empty">No chats match “{searchTerm}”.</div>
          )}
          {visibleConversations.map(conversation => (
            <div key={conversation.id} className={`conversation-item ${activeConversationId === conversation.id ? "selected" : ""}`}>
              <button className="conversation-open" onClick={() => onOpenConversation(conversation.id)}>
                <span className="conversation-icon">▤</span>
                <span className="conversation-title">{conversation.title || "New chat"}</span>
              </button>
              <button className="conversation-archive" onClick={event => onArchiveConversation(conversation.id, event)} aria-label="Archive conversation" title="Archive conversation">×</button>
            </div>
          ))}
        </div>
        <div className="sidebar-bottom">
          <div className="account-avatar">{user?.name?.charAt(0)?.toUpperCase() || "L"}</div>
          <div className="sidebar-account">
            <strong>{user?.name || "LoeChat AI"}</strong>
            <small>{user?.email || (stagingMode ? "Experimental model" : "Personal AI assistant")}</small>
          </div>
          {user && <button className="sign-out-small" onClick={onLogout}>Sign out</button>}
        </div>
      </aside>
    </>
  );
}
