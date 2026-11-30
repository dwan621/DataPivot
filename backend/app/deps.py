from fastapi import Request


def get_trace_id(request: Request) -> str | None:
    return getattr(request.state, "trace_id", None)


def get_client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None
