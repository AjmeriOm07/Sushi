
def create_usage_tracker() -> dict:
    """Initialize cumulative API usage."""

    return {
        "requests": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "total_latency": 0.0
    }


def update_usage(
    tracker: dict,
    usage: dict,
    latency: float
) -> None:
    """Add the latest request usage to cumulative totals."""

    tracker["requests"] += 1

    tracker["input_tokens"] += usage["input_tokens"]
    tracker["output_tokens"] += usage["output_tokens"]
    tracker["total_tokens"] += usage["total_tokens"]

    tracker["total_latency"] += latency


def get_usage_summary(tracker: dict) -> dict:
    """Calculate average latency and return usage statistics."""

    requests = tracker["requests"]

    average_latency = (
        tracker["total_latency"] / requests
        if requests > 0
        else 0.0
    )

    return {
        **tracker,
        "average_latency": round(average_latency, 3)
    }
