from leettools.common import exceptions


def simple_split_text(text: str, num_parts: int) -> list[str]:
    words = text.split()  # Split the text into words
    if num_parts > len(words):
        raise exceptions.UnexpectedCaseException(
            f"Number of parts exceeds the number of words in the text: {num_parts} > {len(words)}.\n"
            f"{text}\n"
        )

    # Calculate the base size of each part
    part_size = len(words) // num_parts
    # Calculate how many parts need an extra word
    larger_parts = len(words) % num_parts

    parts = []
    index = 0
    for i in range(num_parts):
        # Each part will have the base size plus one extra word if needed
        current_part_size = part_size + (1 if i < larger_parts else 0)
        # Append the current part to the list
        parts.append(" ".join(words[index : index + current_part_size]))
        # Update the index to the start of the next part
        index += current_part_size

    return parts


def est_token_count(text: str, model_name: str = "gpt-4o-mini") -> int:
    """
    Estimate the token count of the text, since we do not want to import
    transformers in the common module.
    """
    import tiktoken

    # We use gpt-4o-mini as the default model for estimating the token count
    try:
        encoding = tiktoken.encoding_for_model(model_name)
        return len(encoding.encode(text))
    except Exception:
        encoding = tiktoken.encoding_for_model("gpt-4o-mini")
        return len(encoding.encode(text))
