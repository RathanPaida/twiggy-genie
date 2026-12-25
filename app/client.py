import os

import httpx2
from mcp import Client

from .config import PUBLIC_URL


class Bearer(httpx2.Auth):
    def __init__(self, token):
        self.token = token

    def auth_flow(self, request):
        request.headers["Authorization"] = "Bearer " + self.token
        yield request


def connect(token):
    return Client(PUBLIC_URL + "/mcp", auth=Bearer(token))


def connect_agent(token):
    """Keep authenticated self-calls on the same Render instance."""
    port = os.getenv("PORT", "")
    if os.getenv("RENDER_EXTERNAL_URL") and port.isdecimal() and 0 < int(port) <= 65535:
        return Client(f"http://127.0.0.1:{int(port)}/mcp", auth=Bearer(token))
    return connect(token)
