export default function MessageList({ messages, loading }) {
  return (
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
  );
}
