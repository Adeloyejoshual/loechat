export default function ChatComposer({ input, onInputChange, onSubmit, loading, user, error }) {
  return (
    <footer className="composer-area">
      {error && <div className="error-message">{error}</div>}
      <form className="composer" onSubmit={onSubmit}>
        <textarea
          value={input}
          onChange={event => onInputChange(event.target.value)}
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
  );
}
