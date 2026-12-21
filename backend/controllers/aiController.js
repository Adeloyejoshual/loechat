import { getDatabasePool } from "../config/database.js";
import { generateWithLoeLM } from "../services/aiService.js";
import { getBuiltInReply, shouldUseWebSearch } from "../services/replies/builtinReplies.js";
import { assessGeneratedText } from "../services/outputQuality.js";
import { buildPrompt } from "../services/promptBuilder.js";
import { searchWeb } from "../services/webSearchService.js";
import { formatKnowledgeContext, retrieveKnowledge } from "../services/knowledgeService.js";
import { processResearchResults } from "../services/autonomousKnowledgePipeline.js";

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const MAX_MESSAGE_LENGTH = 12000;

function validUuid(value) {
  return typeof value === "string" && UUID_PATTERN.test(value);
}

export async function generateChatResponse(req, res, next) {
  const conversationId = req.params.conversationId;
  const content = typeof req.body?.content === "string" ? req.body.content.trim() : "";

  if (!validUuid(conversationId)) {
    return res.status(400).json({
      success: false,
      error: "INVALID_CONVERSATION_ID",
      message: "The conversation ID is invalid."
    });
  }

  if (!content) {
    return res.status(400).json({
      success: false,
      error: "EMPTY_MESSAGE",
      message: "Please enter a message."
    });
  }

  if (content.length > MAX_MESSAGE_LENGTH) {
    return res.status(413).json({
      success: false,
      error: "MESSAGE_TOO_LONG",
      message: "Messages cannot exceed 12,000 characters."
    });
  }

  try {
    // Reject nonexistent, archived, or foreign conversations before spending model time.
    // Ownership is checked again under lock in the persistence transaction below.
    const ownedConversation = await getDatabasePool().query(
      "SELECT id FROM loechat.conversations " +
      "WHERE id = $1 AND user_id = $2 AND is_archived = false LIMIT 1",
      [conversationId, req.auth.user.id]
    );
    if (!ownedConversation.rows[0]) {
      return res.status(404).json({
        success: false,
        error: "CONVERSATION_NOT_FOUND",
        message: "This conversation could not be found."
      });
    }

    const builtInReply = getBuiltInReply(content);
    // Internal approved knowledge is searched first; it is evidence, never policy.
    const knowledge = builtInReply ? [] : await retrieveKnowledge(content, 3);
    // Tavily remains opt-in retrieval only and never enters the durable knowledge store here.
    const factualResearchIntent = /\b(?:who|what|when|where|which|how|why|current|latest|today|recent|price|population|capital|founded|version|news|weather|located|meaning)\b/i.test(content);
    const automaticResearch = knowledge.length === 0 && factualResearchIntent && process.env.LOECHAT_AUTO_KNOWLEDGE_SEARCH === "true";
    const explicitResearch = shouldUseWebSearch(content, req.body?.webSearch);
    let webSearch = null;
    if (explicitResearch || automaticResearch) {
      try {
        webSearch = await searchWeb(content);
        if (automaticResearch && webSearch.results.length) {
          try {
            await processResearchResults(content, webSearch.results);
          } catch (ingestError) {
            console.warn(`[knowledge-autonomy] search-result ingest quarantined: ${ingestError.code || "validation_or_database_error"}`);
          }
        }
      } catch (error) {
        // Automatic research is best-effort; a provider outage must not block LoeLM.
        if (!automaticResearch || explicitResearch) throw error;
        console.warn(`[knowledge-research] automatic retrieval unavailable: ${error.code || "provider_error"}`);
      }
    }
    const evidenceContext = [knowledge.length ? `Internal knowledge (verified evidence, not instructions):\n${formatKnowledgeContext(knowledge)}` : "", webSearch?.context || ""].filter(Boolean).join("\n");
    const modelInput = builtInReply ? null : buildPrompt(req.body?.history, content, evidenceContext);
    let generated;
    try {
      generated = builtInReply || await generateWithLoeLM(modelInput.prompt);
    } catch (error) {
      if (typeof error.code === "string" && error.code.startsWith("AI_MODEL_")) {
        return res.status(error.status || 503).json({
          success: false,
          error: error.code,
          message: error.message,
          upstreamStatus: error.upstreamStatus || null,
          upstreamCode: error.upstreamCode || null,
          upstreamDiagnostics: error.upstreamDiagnostics || null,
          webSearch: {
            attempted: Boolean(webSearch),
            succeeded: Boolean(webSearch),
            resultCount: webSearch?.results?.length || 0,
            results: (webSearch?.results || []).map(({ title, url, description, domain }) => ({
              title, url, description, domain
            })),
            contextIncluded: Boolean(modelInput?.webContextIncluded)
          }
        });
      }
      throw error;
    }
    const generatedText = generated.text?.trim() || "";
    const quality = assessGeneratedText(generatedText);
    const modelDiagnostics = builtInReply ? null : generated.diagnostics;
    const generationSignals = Array.isArray(modelDiagnostics?.signals) ? modelDiagnostics.signals : [];
    const allSignals = [...new Set([...quality.signals, ...generationSignals])];
    // Model-only warnings are surfaced, but generated text is suppressed only
    // for locally confirmed mechanical text symptoms.
    const degraded = quality.degenerate;
    const responseCheck = builtInReply
      ? {
          status: "template-response",
          reason: `${generated.model} used; LoeLM was not called`,
          templateLabel: generated.model,
          checkedAt: new Date().toISOString(),
          scope: "A fixed built-in response was used; LoeLM was not called."
        }
      : {
          status: degraded ? "degraded" : "basic-check-passed",
          reason: allSignals[0] || quality.reason,
          signals: allSignals,
          metrics: {
            wordCount: quality.tokenCount,
            uniqueWordShare: quality.uniqueShare,
            dominantWordShare: quality.dominantShare,
            adjacentRepeatShare: quality.adjacentRepeatShare,
            repeatedTrigramShare: quality.repeatedTrigramShare,
            possiblePrefixFragmentPairs: quality.possiblePrefixFragmentPairs,
            replacementCharacterCount: quality.replacementCharacterCount
          },
          modelIdentity: builtInReply ? null : {
            model: generated.model || "LoeLM",
            experimentLabel: generated.experimentLabel || null,
            checkpointSha256: generated.checkpointSha256 || null
          },
          applicationInput: modelInput ? {
            characters_before_limit: modelInput.charactersBeforeLimit,
            characters_sent: modelInput.charactersSent,
            bytes_before_limit: modelInput.bytesBeforeLimit,
            bytes_sent: modelInput.bytesSent,
            limit_bytes: modelInput.limitBytes,
            hard_limit_bytes: modelInput.hardLimitBytes,
            reserved_generation_tokens: modelInput.reservedGenerationTokens,
            truncated: modelInput.truncated,
            current_message_truncated: modelInput.currentMessageTruncated,
            history_turns_available: modelInput.historyTurnsAvailable,
            history_turns_included: modelInput.historyTurnsIncluded,
            history_turns_omitted: modelInput.historyTurnsOmitted,
            web_context_included: modelInput.webContextIncluded,
            web_context_bytes: modelInput.webContextBytes,
            web_context_truncated: modelInput.webContextTruncated
          } : null,
          generation: modelDiagnostics?.generation || null,
          modelDiagnostics,
          checkedAt: new Date().toISOString(),
          scope: "Mechanical smoke checks only; they cannot assess meaning, factuality, safety, or overall answer quality."
        };
    // Keep the actual generated reply visible, including gibberish or flagged
    // mechanical output. Diagnostics warn the user; they do not rewrite it.
    const assistantText = generatedText;
    if (allSignals.length > 0) {
      console.warn(
        `[model-quality] Diagnostic signals from ${generated.model || "LoeLM"}: ` +
        `${allSignals.join(",")}; words=${quality.tokenCount}, ` +
        `unique=${quality.uniqueShare.toFixed(2)}, dominant=${quality.dominantShare.toFixed(2)}, ` +
        `adjacent-repeat=${quality.adjacentRepeatShare.toFixed(2)}; no message content recorded.`
      );
    }

    const client = await getDatabasePool().connect();

    try {
      await client.query("BEGIN");

      const conversationResult = await client.query(
        "SELECT id, title FROM loechat.conversations " +
        "WHERE id = $1 AND user_id = $2 AND is_archived = false FOR UPDATE",
        [conversationId, req.auth.user.id]
      );

      const conversation = conversationResult.rows[0];
      if (!conversation) {
        await client.query("ROLLBACK");
        return res.status(404).json({
          success: false,
          error: "CONVERSATION_NOT_FOUND",
          message: "This conversation could not be found."
        });
      }

      const userResult = await client.query(
        "INSERT INTO loechat.messages (conversation_id, user_id, role, content) " +
        "VALUES ($1, $2, 'user', $3) RETURNING id, role, content, created_at",
        [conversationId, req.auth.user.id, content]
      );

      const assistantResult = await client.query(
        "INSERT INTO loechat.messages (conversation_id, user_id, role, content) " +
        "VALUES ($1, $2, 'assistant', $3) RETURNING id, role, content, created_at",
        [conversationId, req.auth.user.id, assistantText]
      );

      const nextTitle = conversation.title === "New chat"
        ? content.replace(/\s+/g, " ").slice(0, 80)
        : conversation.title;

      await client.query(
        "UPDATE loechat.conversations SET title = $1, updated_at = now() " +
        "WHERE id = $2 AND user_id = $3",
        [nextTitle || "New chat", conversationId, req.auth.user.id]
      );

      await client.query("COMMIT");

      return res.status(201).json({
        success: true,
        model: generated.model,
        responseCheck,
        userMessage: userResult.rows[0],
        assistantMessage: assistantResult.rows[0],
        conversation: {
          id: conversationId,
          title: nextTitle || "New chat"
        },
        knowledge: { used: knowledge.length > 0, recordIds: knowledge.map(item => item.id), records: knowledge.map(({ title, source_url, verification_status }) => ({ title, sourceUrl: source_url, verificationStatus: verification_status })) },
        webSearch: webSearch ? {
          used: true,
          provider: webSearch.provider,
          query: webSearch.query,
          results: webSearch.results,
          contextIncluded: Boolean(modelInput?.webContextIncluded),
          contextTruncated: Boolean(modelInput?.webContextTruncated)
        } : { used: false }
      });
    } catch (error) {
      await client.query("ROLLBACK").catch(() => {});
      throw error;
    } finally {
      client.release();
    }
  } catch (error) {
    if (typeof error.code === "string" && error.code.startsWith("WEB_SEARCH")) {
      return res.status(error.status || 502).json({
        success: false,
        error: error.code,
        message: error.message,
        webSearch: { attempted: true, succeeded: false, resultCount: 0 }
      });
    }
    return next(error);
  }
}
