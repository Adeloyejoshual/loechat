import { Fragment, useState } from "react";
import { conversationPath } from "../services/conversationPath.js";

function timeNow() {
  return new Date().toLocaleTimeString();
}

function JsonBlock({ value }) {
  return <pre className="chat-debug-json">{JSON.stringify(value, null, 2)}</pre>;
}

function DebugSection({ title, tone = "info", children }) {
  return <section className={`chat-debug-section ${tone}`}><h4>{title}</h4>{children}</section>;
}

export default function ChatDebugPanel({ apiBase, stagingMode, authenticated, conversationId, lastRequest, lastResponse, lastError, onRetry, retryDisabled }) {
  const [collapsed, setCollapsed] = useState(true);
  const responseCheck = lastResponse?.data?.responseCheck;
  const qualityFlagged = responseCheck?.status === "degraded" || responseCheck?.modelDiagnostics?.reliability_status === "flagged";

  if (collapsed) {
    return <button className="chat-debug-collapsed" type="button" aria-expanded="false" onClick={() => setCollapsed(false)}><span className="diagnostics-dot" />Diagnostics <span className="diagnostics-hint">Private values hidden</span><span className="diagnostics-open">Open ↗</span></button>;
  }

  return (
    <aside className="chat-debug-panel" aria-label="Live chat debug panel">
      <header className="chat-debug-header">
        <div><strong>🔎 LIVE CHAT CHECK</strong><span>Request/response diagnostics · private values redacted</span></div>
        <div className="chat-debug-actions">
          {lastRequest && <button type="button" onClick={onRetry} disabled={!onRetry || retryDisabled}>Retry last message</button>}
          <button type="button" className="chat-debug-close" onClick={() => setCollapsed(true)} aria-label="Collapse live chat debug">−</button>
        </div>
      </header>

      <DebugSection title="CONFIG">
        <dl className="chat-debug-rows">
          <dt>API base</dt><dd>{apiBase}</dd>
          <dt>Mode</dt><dd>{stagingMode ? "Private experimental staging" : "Saved chat"}</dd>
          <dt>Authentication</dt><dd>{stagingMode ? "Not used (session-only)" : authenticated ? "Session present (token hidden)" : "Not signed in"}</dd>
          <dt>Conversation URL</dt><dd>{conversationId
            ? <a href={conversationPath(conversationId)}>{window.location.origin}{conversationPath(conversationId)}</a>
            : (stagingMode ? "Session-only chat; no persistent URL" : "Created on first message")}</dd>
          <dt>Privacy</dt><dd>Prompt text, history, auth token, and personal profile fields are hidden from diagnostics and never persisted by the panel.</dd>
        </dl>
      </DebugSection>

      {lastRequest && <DebugSection title="LAST REQUEST">
        <dl className="chat-debug-rows">
          <dt>URL</dt><dd>{lastRequest.url}</dd>
          <dt>Method</dt><dd>{lastRequest.method}</dd>
          <dt>Time</dt><dd>{lastRequest.time}</dd>
        </dl>
        <JsonBlock value={lastRequest.payload} />
      </DebugSection>}

      {lastResponse && <DebugSection title={qualityFlagged ? "LAST RESPONSE · QUALITY FLAGGED" : "LAST RESPONSE"} tone={qualityFlagged ? "error" : "success"}>
        <dl className="chat-debug-rows">
          <dt>HTTP status</dt><dd><span className={`chat-debug-status ${lastResponse.status >= 200 && lastResponse.status < 300 ? "ok" : "bad"}`}>{lastResponse.status || "Network"}</span></dd>
          <dt>Model check</dt><dd>{responseCheck?.status || "Not returned"}</dd>
          {responseCheck?.modelIdentity && <>
            <dt>Loaded checkpoint</dt><dd>{responseCheck.modelIdentity.experimentLabel || responseCheck.modelIdentity.model || "LoeLM"}</dd>
            <dt>Checkpoint SHA-256</dt><dd className="chat-debug-hash" title={responseCheck.modelIdentity.checkpointSha256 || "Not returned"}>{responseCheck.modelIdentity.checkpointSha256 || "Not returned by model service"}</dd>
          </>}
          {responseCheck?.signals?.length > 0 && <><dt>Signals</dt><dd>{responseCheck.signals.join(", ")}</dd></>}
          {responseCheck?.applicationInput && <>
            <dt>Prompt sent by app</dt><dd>{responseCheck.applicationInput.bytes_sent}/{responseCheck.applicationInput.limit_bytes} bytes</dd>
            <dt>History included</dt><dd>{responseCheck.applicationInput.history_turns_included}/{responseCheck.applicationInput.history_turns_available} turns</dd>
            {responseCheck.applicationInput.current_message_truncated && <><dt>Current message</dt><dd>Truncated to fit model context</dd></>}
          </>}
          {lastResponse.data?.webSearch && <>
            <dt>Web search</dt><dd>{lastResponse.data.webSearch.attempted ? lastResponse.data.webSearch.succeeded ? `Completed · ${lastResponse.data.webSearch.resultCount} result(s)` : "No results returned" : "Not requested"}</dd>
            {lastResponse.data.webSearch.provider && <><dt>Provider</dt><dd>{lastResponse.data.webSearch.provider}</dd></>}
            {lastResponse.data.webSearch.contextIncluded && <><dt>Search context</dt><dd>Included in LoeLM prompt</dd></>}
          </>}
          {responseCheck?.generation && <>
            {Number.isFinite(responseCheck.generation.request_latency_ms) && <><dt>Model request</dt><dd>{responseCheck.generation.request_latency_ms} ms</dd></>}
            {Number.isFinite(responseCheck.generation.latency_ms) && <><dt>Generation</dt><dd>{responseCheck.generation.latency_ms} ms</dd></>}
            {Number.isFinite(responseCheck.generation.prompt_tokens_used) && <><dt>Prompt context</dt><dd>{responseCheck.generation.prompt_tokens_used}/{responseCheck.generation.prompt_tokens_before_truncation} tokens used{responseCheck.generation.prompt_truncated ? ` (${responseCheck.generation.prompt_tokens_removed} removed)` : ""}</dd><dt>Stop condition</dt><dd>{responseCheck.generation.eos_reached ? "EOS" : responseCheck.generation.hit_token_limit ? "Token cap (no EOS)" : "Unknown"}</dd></>}
            {Number.isFinite(responseCheck.generation.max_new_tokens_requested) && <><dt>Completion token cap</dt><dd>{responseCheck.generation.max_new_tokens} effective / {responseCheck.generation.max_new_tokens_requested} requested{responseCheck.generation.generation_budget_limited_by_context ? " (bounded to preserve prompt)" : ""}</dd></>}
          </>}
          <dt>Time</dt><dd>{lastResponse.time}</dd>
        </dl>
        <JsonBlock value={lastResponse.data} />
      </DebugSection>}

      {lastError && <DebugSection title="LAST ERROR" tone="error">
        <dl className="chat-debug-rows">
          <dt>HTTP status</dt><dd>{lastError.status || "Network / no HTTP response"}</dd>
          {lastError.code && <><dt>Error code</dt><dd>{lastError.code}</dd></>}
          {lastError.upstreamStatus && <><dt>LoeLM service HTTP</dt><dd>{lastError.upstreamStatus}</dd></>}
          {lastError.upstreamCode && <><dt>LoeLM service code</dt><dd>{lastError.upstreamCode}</dd></>}
          {lastError.upstreamDiagnostics && Object.entries(lastError.upstreamDiagnostics).map(([key, value]) => <Fragment key={key}><dt>{key.replaceAll("_", " ")}</dt><dd>{value}</dd></Fragment>)}
          {lastError.webSearch?.attempted && <><dt>Web search</dt><dd>{lastError.webSearch.succeeded ? `Search succeeded · ${lastError.webSearch.resultCount} result(s)` : "Search failed before model response"}</dd></>}
          <dt>Time</dt><dd>{lastError.time}</dd>
          <dt>Error</dt><dd>{lastError.message}</dd>
        </dl>
      </DebugSection>}

      {!lastRequest && !lastError && <p className="chat-debug-empty">Waiting for a chat request. Send a message to see endpoint, status, response-check result, and error details.</p>}
    </aside>
  );
}
