from contextlib import contextmanager
from typing import Literal
from urllib.parse import urlsplit

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings
from typing_extensions import TypedDict

from . import commerce
from .guards import Refused
from .auth import token_id
from .config import PUBLIC_URL
from .db import SessionLocal, User


class TwiggyVerifier:
    async def verify_token(self, token):
        if uid := token_id(token):
            return AccessToken(token=token, client_id="twiggy", subject=str(uid), scopes=[])


mcp = MCPServer("Twiggy Genie", token_verifier=TwiggyVerifier(),
                auth=AuthSettings(issuer_url=PUBLIC_URL, resource_server_url=PUBLIC_URL + "/mcp",
                                  validate_token_resource=False))
security = TransportSecuritySettings(
    allowed_hosts=[urlsplit(PUBLIC_URL).netloc, "localhost:*", "127.0.0.1:*", "[::1]:*"],
    allowed_origins=[PUBLIC_URL, "http://localhost:*", "http://127.0.0.1:*"])
mcp_app = mcp.streamable_http_app(stateless_http=True, json_response=True, transport_security=security)


@contextmanager
def session():
    with SessionLocal.begin() as db:
        user = db.get(User, int(get_access_token().subject))
        if not user:
            raise ValueError("Unknown account")
        try:
            yield db, user
        except Refused as error:
            raise ToolError(str(error)) from error


class MenuOut(TypedDict):
    restaurant_id: str
    name: str
    description: str
    is_open: bool
    eta_minutes: int
    matching_dishes: list[dict]


class SearchOut(TypedDict):
    restaurants: list[MenuOut]


class CartOut(TypedDict):
    restaurant_id: str | None
    restaurant: str | None
    items: list[dict]
    allergens: list[str]
    total: int


class PreviewOut(CartOut):
    confirmation_id: str
    warnings: list[str]
    expires_at: str


class OrderOut(CartOut):
    order_id: str
    status: str


@mcp.tool()
def search_restaurants(query: str = "", max_price: int | None = None, min_spice: int = 0,
                       include_closed: bool = False) -> SearchOut:
    """Find suitable restaurants by dish, cuisine or name. Prices in INR, spice 0–5. Returns five fastest matches."""
    with session() as (db, user):
        rows = commerce.search(db, user, query, max_price, min_spice, include_closed)
        return {"restaurants": rows[:5]}


@mcp.tool()
def get_menu(restaurant_id: str) -> MenuOut:
    """List dishes matching the user's restrictions at this restaurant."""
    with session() as (db, user):
        return commerce.menu(db, user, restaurant_id)


@mcp.tool()
def get_cart() -> CartOut:
    """Read current dishes, quantities, restrictions and total in INR."""
    with session() as (db, user):
        return commerce.get_cart(db, user)


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1, mode: Literal["add", "set"] = "add",
                allergens: list[str] = []) -> CartOut:
    """Add a dish with any extra allergies. Set an exact quantity with mode=set, zero removes. Limit 20."""
    with session() as (db, user):
        return commerce.add_to_cart(db, user, dish_id, quantity, mode, allergens)


@mcp.tool()
def preview_order() -> PreviewOut:
    """Validate and show the current cart, warnings and total. Ask for confirmation before placing."""
    with session() as (db, user):
        return commerce.preview(db, user)


@mcp.tool()
def place_order(confirmation_id: str, acknowledged_warnings: list[str] = []) -> OrderOut:
    """Use the latest preview id only after explicit consent. Acknowledge warning codes only after a second yes."""
    with session() as (db, user):
        return commerce.place(db, user, confirmation_id, acknowledged_warnings)


@mcp.tool()
def get_order_status(order_id: str) -> OrderOut:
    """Track one of the user's orders by its order id."""
    with session() as (db, user):
        return commerce.status(db, user, order_id)


@mcp.tool()
def cancel_order(order_id: str) -> OrderOut:
    """Cancel a PLACED or ACCEPTED order only when requested."""
    with session() as (db, user):
        return commerce.status(db, user, order_id, cancel=True)
