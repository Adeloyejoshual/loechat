"""Privacy-safe, heuristic diagnostics for LoeLM generations.

These metrics can flag mechanical risk signals; they cannot establish meaning,
factuality, safety, or overall answer quality.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)
REPEATED_CHAR_RE = re.compile(r"(.)\1{3,}", re.UNICODE)


def diagnose_generated_text(text: str) -> dict[str, Any]:
    if not isinstance(text, str):
        return {
            "reliability_status": "flagged",
            "signals": ["non-text"],
            "word_count": 0,
            "unique_word_share": 0.0,
            "dominant_word_share": 0.0,
            "adjacent_repeat_share": 0.0,
            "repeated_trigram_share": 0.0,
            "replacement_character_count": 0,
            "scope": "mechanical text checks only; not semantic, factuality, or safety evaluation",
        }

    words = [word.casefold() for word in WORD_RE.findall(text)]
    signals: list[str] = []
    counts = Counter(words)
    word_count = len(words)
    unique_share = len(counts) / word_count if word_count else 0.0
    dominant_share = max(counts.values()) / word_count if word_count else 0.0
    adjacent_repeats = sum(words[i] == words[i - 1] for i in range(1, word_count))
    adjacent_share = adjacent_repeats / max(1, word_count - 1)

    trigrams = [tuple(words[i:i + 3]) for i in range(max(0, word_count - 2))]
    trigram_counts = Counter(trigrams)
    repeated_trigram_share = (
        sum(count for count in trigram_counts.values() if count > 1) / len(trigrams)
        if trigrams else 0.0
    )
    # Flag a possible clipped word only when a short token is immediately
    # followed by its longer prefix completion (e.g. "pla place").
    prefix_fragments = sum(
        1 for left, right in zip(words, words[1:])
        if 3 <= len(left) <= 4 and len(right) >= len(left) + 2 and right.startswith(left)
    )
    replacement_count = text.count("\ufffd")
    repeated_char_count = len(REPEATED_CHAR_RE.findall(text))

    if not text.strip() or word_count == 0:
        signals.append("empty-or-no-words")
    if replacement_count:
        signals.append("invalid-utf8-replacement-character")
    if word_count >= 9 and dominant_share > 0.34:
        signals.append("dominant-token")
    if word_count >= 14 and unique_share < 0.42:
        signals.append("low-lexical-diversity")
    if word_count >= 9 and adjacent_share > 0.2:
        signals.append("adjacent-repetition")
    if len(trigrams) >= 6 and repeated_trigram_share > 0.25:
        signals.append("repeated-three-word-phrase")
    if prefix_fragments:
        signals.append("possible-word-fragment")
    if repeated_char_count:
        signals.append("long-repeated-character-run")

    return {
        "reliability_status": "flagged" if signals else "no-obvious-mechanical-issue",
        "signals": signals,
        "word_count": word_count,
        "unique_word_share": round(unique_share, 3),
        "dominant_word_share": round(dominant_share, 3),
        "adjacent_repeat_share": round(adjacent_share, 3),
        "repeated_trigram_share": round(repeated_trigram_share, 3),
        "possible_prefix_fragment_pairs": prefix_fragments,
        "replacement_character_count": replacement_count,
        "long_repeated_character_runs": repeated_char_count,
        "scope": "mechanical text checks only; not semantic, factuality, or safety evaluation",
    }


def build_inference_diagnostics(
    text_diagnostics: dict[str, Any],
    *,
    prompt_tokens_before_truncation: int,
    prompt_tokens_used: int,
    context_window_tokens: int,
    generated_tokens: int,
    max_new_tokens: int,
    max_new_tokens_requested: int | None = None,
    eos_reached: bool,
    temperature_requested: float,
    temperature_used: float,
    top_k_requested: int,
    top_k_used: int,
    latency_ms: float,
) -> dict[str, Any]:
    """Combine text signals with context and stopping facts, without prompt text."""
    prompt_truncated = prompt_tokens_used < prompt_tokens_before_truncation
    tokens_removed = max(0, prompt_tokens_before_truncation - prompt_tokens_used)
    hit_token_limit = not eos_reached and generated_tokens >= max_new_tokens
    signals = list(text_diagnostics.get("signals", []))
    if prompt_truncated:
        signals.append("prompt-truncated-to-context-window")
    if hit_token_limit:
        signals.append("generation-ended-at-token-limit-without-eos")

    return {
        "reliability_status": "flagged" if signals else "no-obvious-mechanical-issue",
        "signals": signals,
        "text": text_diagnostics,
        "generation": {
            "prompt_tokens_before_truncation": prompt_tokens_before_truncation,
            "prompt_tokens_used": prompt_tokens_used,
            "context_window_tokens": context_window_tokens,
            "prompt_truncated": prompt_truncated,
            "prompt_tokens_removed": tokens_removed,
            "generated_tokens": generated_tokens,
            "max_new_tokens": max_new_tokens,
            "max_new_tokens_requested": max_new_tokens_requested if max_new_tokens_requested is not None else max_new_tokens,
            "generation_budget_limited_by_context": (
                max_new_tokens_requested is not None and max_new_tokens < max_new_tokens_requested
            ),
            "prompt_preserved_during_generation": True,
            "hit_token_limit": hit_token_limit,
            "eos_reached": eos_reached,
            "temperature_requested": temperature_requested,
            "temperature_used": temperature_used,
            "top_k_requested": top_k_requested,
            "top_k_used": top_k_used,
            "latency_ms": latency_ms,
        },
        "scope": "Heuristic diagnostics can flag repetition, text corruption, truncation, or stopping limits; they cannot establish correctness, relevance, safety, or overall reliability.",
    }
