"""Canonical text delimiters shared by instruction tuning and inference."""
USER_MARKER = "User:"
ASSISTANT_MARKER = "Assistant:"


def format_assistant_prompt(prompt: str) -> str:
    """Wrap a single user message or preserve a full transcript ending at Assistant:."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Instruction prompt must be a non-empty string.")
    prompt=prompt.strip()
    if prompt.startswith(USER_MARKER) and prompt.endswith(ASSISTANT_MARKER):
        return prompt
    return f"{USER_MARKER} {prompt}\n{ASSISTANT_MARKER}"
