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
