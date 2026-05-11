def get_prompt_for_log(prompt: str, snippet_len: int | None = 30) -> str:
    """
    Get the prompt for logging.
    """
    if snippet_len is None:
        return prompt
    if len(prompt) <= 2 * snippet_len:
        return prompt
    return f"{prompt[:snippet_len]} ... {prompt[-snippet_len:]}"
