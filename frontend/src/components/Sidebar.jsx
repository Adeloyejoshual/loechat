export default function Sidebar({
  isOpen, user, conversations, activeConversationId, historyLoading, sourceReviewActive,
  onClose, onNewChat, onOpenConversation, onArchiveConversation, onOpenSourceReview, onLogout
}) {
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
        <button
          className={`sidebar-item source-review-nav ${sourceReviewActive ? "active" : ""}`}
          onClick={onOpenSourceReview}
        >
          <span aria-hidden="true">▤</span>
          <span>Training data review</span>
        </button>
        <div className="sidebar-label">YOUR CHATS</div>
        <div className="conversation-list">
          {!user && <div className="history-empty">Sign in to keep your conversations.</div>}
          {user && historyLoading && conversations.length === 0 && <div className="history-empty">Loading your chats...</div>}
          {user && !historyLoading && conversations.length === 0 && <div className="history-empty">Your saved chats will appear here.</div>}
          {conversations.map(conversation => (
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
            <small>{user?.email || "Personal AI assistant"}</small>
          </div>
          {user && <button className="sign-out-small" onClick={onLogout}>Sign out</button>}
        </div>
      </aside>
    </>
  );
}
