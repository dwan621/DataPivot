from fastapi import Request


def get_trace_id(request: Request) -> str | None:
    return getattr(request.state, "trace_id", None)
