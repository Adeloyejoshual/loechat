export default function MessageList({ messages, loading }) {
  return (
    <div className="messages">
      {messages.map(message => (
        <div key={message.id} className={`message-row ${message.role}`}>
          <div className="message-avatar">{message.role === "assistant" ? "L" : "Y"}</div>
          <div className="message-content">
            <strong>{message.role === "assistant" ? "LoeChat" : "You"}</strong>
            <p>{message.content}</p>
            {message.role === "assistant" && message.qualityCheck && (
              <div
                className={`response-health-check ${message.qualityCheck.status === "degraded" ? "degraded" : "basic-passed"}`}
                role="status"
              >
                <strong>
                  {message.qualityCheck.status === "degraded"
                    ? "Live response check: flagged"
                    : "Live response check: basic check passed"}
                </strong>
                <span>
                  {message.qualityCheck.status === "degraded"
                    ? ` Reason: ${message.qualityCheck.reason}.`
                    : " No obvious repetition detected; this is not a factuality, safety, or full quality evaluation."}
                </span>
              </div>
            )}
          </div>
        </div>
      ))}
      {loading && <div className="loading-message" role="status">Generating reply and running a basic response check…</div>}
    </div>
  );
}
