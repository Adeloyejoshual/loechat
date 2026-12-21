export default function ChatComposer({
  input,
  onInputChange,
  onSubmit,
  loading,
  user,
  error,
  fallbackSources = [],
  stagingMode = false,
  webSearchEnabled = false,
  onWebSearchChange = () => {}
}) {
  return (
    <footer className="composer-area">
      {error && <div className="error-message" role="alert">
        <p>{error}</p>
        {fallbackSources.length > 0 && <div className="fallback-sources">
          <strong>Search sources (LoeLM did not generate an answer)</strong>
          <ul>{fallbackSources.map((source, index) => <li key={`${source.url}-${index}`}>
            <a href={source.url} target="_blank" rel="noreferrer">{source.title || source.domain || source.url}</a>
            {source.description && <p>{source.description}</p>}
          </li>)}</ul>
        </div>}
      </div>}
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
          placeholder={stagingMode ? "Test a message with LoeLM..." : user ? "Message LoeChat..." : "Sign in to save your messages..."}
          rows={2}
          disabled={loading}
        />
        <div className="composer-bottom">
          <span className="composer-note">{stagingMode ? "Ephemeral staging session; messages are not saved." : "Your messages are saved to your LoeChat account."}</span>
          <button className="send-button" type="submit" disabled={!input.trim() || loading} aria-label="Send message">↑</button>
        </div>
        {!stagingMode && user && (
          <label className="web-search-toggle">
            <input
              type="checkbox"
              checked={webSearchEnabled}
              onChange={event => onWebSearchChange(event.target.checked)}
              disabled={loading}
            />
            <span>Search the web</span>
            <small>Uses current web results and shows sources</small>
          </label>
        )}
      </form>
      <p className="disclaimer">LoeChat AI can make mistakes. Verify important information.</p>
    </footer>
  );
}
