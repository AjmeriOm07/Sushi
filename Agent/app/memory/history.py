
def create_history(system_prompt: str) -> list[dict]:
    """Create a new conversation with its system prompt."""

    return [
        {"role": "system", "content": system_prompt}
    ]


def add_message(
    messages: list[dict],
    role: str,
    content: str
) -> None:
    """Add a message to the conversation."""

    messages.append({
        "role": role,
        "content": content
    })


def trim_history(
    messages: list[dict],
    max_turns: int = 5
) -> list[dict]:
    """Keep the system prompt and the most recent complete turns."""

    if max_turns < 1:
        raise ValueError("max_turns must be at least 1")

    system_message = messages[0]
    conversation = messages[1:]

    user_indices = [
        index
        for index, message in enumerate(conversation)
        if message["role"] == "user"
    ]

    if len(user_indices) <= max_turns:
        return messages

    start_index = user_indices[-max_turns]

    return [system_message] + conversation[start_index:]

def get_context(
    messages: list[dict],
    max_turns: int = 5
) -> list[dict]:
    """Prepare conversation history for the LLM."""

    return trim_history(messages, max_turns)


def split_history(
    messages: list[dict],
    keep_turns: int = 5
) -> tuple[list[dict], list[dict]]:
    """Separate older messages from recent conversation turns."""

    if keep_turns < 1:
        raise ValueError("keep_turns must be at least 1")

    system_message = messages[0]
    conversation = messages[1:]

    user_indices = [
        index
        for index, message in enumerate(conversation)
        if message["role"] == "user"
    ]

    if len(user_indices) <= keep_turns:
     return [], conversation

    split_index = user_indices[-keep_turns]

    older_messages = conversation[:split_index]
    recent_messages = conversation[split_index:]

    return older_messages, recent_messages

