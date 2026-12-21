"""Generation budget helpers that keep the complete prompt in model context."""


def fit_prompt_to_context(
    full_prompt_ids: list[int],
    bos_token_id: int,
    context_window_tokens: int,
    reserved_generation_tokens: int = 32,
) -> list[int]:
    """Keep BOS and the newest prompt suffix while reserving reply capacity."""
    if context_window_tokens < 3:
        raise ValueError("context_window_tokens must be at least three")
    if not full_prompt_ids:
        raise ValueError("prompt token IDs cannot be empty")
    if reserved_generation_tokens < 1 or reserved_generation_tokens >= context_window_tokens:
        raise ValueError("reserved_generation_tokens must fit within the context window")
    max_prompt_tokens = context_window_tokens - reserved_generation_tokens
    if len(full_prompt_ids) <= max_prompt_tokens:
        return list(full_prompt_ids)
    if full_prompt_ids[0] != bos_token_id:
        raise ValueError("prompt token IDs must begin with BOS")
    return [bos_token_id, *full_prompt_ids[-(max_prompt_tokens - 1):]]


def bound_generation_budget(requested_new_tokens: int, prompt_tokens: int, context_window_tokens: int) -> int:
    """Limit completion length so prompt plus generated tokens fit the context.

    The prompt token count includes any BOS token. At least one generation token
    must fit; inference already reserves one position when truncating input.
    """
    if requested_new_tokens < 1:
        raise ValueError("requested_new_tokens must be at least one")
    if context_window_tokens < 2:
        raise ValueError("context_window_tokens must be at least two")
    if prompt_tokens < 1 or prompt_tokens >= context_window_tokens:
        raise ValueError("prompt must leave at least one model context position for generation")
    return min(requested_new_tokens, context_window_tokens - prompt_tokens)
