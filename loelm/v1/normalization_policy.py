"""Versioned U+2060 word-joiner normalization policy (Milestone 55B, R1 DEFERRED).

Policy ID: ``u2060-context-aware-v1`` (see ``NORMALIZATION_POLICY.md``).

Status: DEFERRED by human decision for Milestone 55B. This module defines
the policy as pure functions only. It is intentionally NOT wired into
extraction, dataset preparation, or any pipeline path: original pinned
payloads are preserved byte-for-byte, and no normalized output exists yet.
Any future application requires a new pinned corpus generation with its
own manifest, hashes, approved register entries for the new payload
hashes, and two-build reproducibility verification (see the policy
document). Importing this module changes nothing.
"""
from __future__ import annotations

POLICY_ID = "u2060-context-aware-v1"
WORD_JOINER = "\u2060"


def normalize_word_joiners(text: str) -> str:
    """Apply policy ``u2060-context-aware-v1`` to *text*.

    Remove every U+2060 WORD JOINER unless the immediately following
    character is alphanumeric (``str.isalnum()``), in which case the
    joiner is an intra-word break guard (e.g. ``⸺⁠shire``) and is
    preserved. A joiner at end-of-text has no following character and is
    removed. The transform is idempotent and touches no other character.
    """
    out: list[str] = []
    last = len(text) - 1
    for i, ch in enumerate(text):
        if ch == WORD_JOINER and not (i < last and text[i + 1].isalnum()):
            continue
        out.append(ch)
    return "".join(out)


def joiner_context_counts(text: str) -> dict[str, int]:
    """Count U+2060 occurrences in *text* by policy disposition.

    Returns ``{"total", "removed", "preserved_intra_word"}`` where
    "preserved" means the following character is alphanumeric.
    """
    counts = {"total": 0, "removed": 0, "preserved_intra_word": 0}
    last = len(text) - 1
    for i, ch in enumerate(text):
        if ch != WORD_JOINER:
            continue
        counts["total"] += 1
        if i < last and text[i + 1].isalnum():
            counts["preserved_intra_word"] += 1
        else:
            counts["removed"] += 1
    return counts
