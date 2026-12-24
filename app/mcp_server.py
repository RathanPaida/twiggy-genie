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
from .controls import audit, refusal, limit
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
            uid = user.id
            db.rollback()
            refusal(uid, "mcp", error.code)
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
    hints: dict


class CartOut(TypedDict):
    restaurant_id: str | None
    restaurant: str | None
    items: list[dict]
    allergens: list[str]
    total: int
    item_total: int
    gst: int
    delivery_fee: int
    discount: int
    promo: str | None
    issues: list[str]
    shares: dict
    share_code: str | None
    host_user_id: int
    viewer_id: int


class PreviewOut(CartOut):
    confirmation_id: str
    warnings: list[str]
    expires_at: str


class OrderOut(CartOut):
    order_id: str
    status: str


@mcp.tool()
def search_restaurants(query: str = "", max_price: int | None = None, min_spice: int = 0,
                       include_closed: bool = False, sort_by: Literal["eta", "price", "spice"] = "eta",
                       max_total: int | None = None, quantity: int = 1, max_eta: int | None = None,
                       prefer_cart: bool = False) -> SearchOut:
    """Find suitable restaurants by dish, cuisine or name. Prices in INR, spice 0–5. Returns five ranked matches with refusal hints when empty."""
    with session() as (db, user):
        hints = {}
        rows = commerce.search(db, user, query, max_price, min_spice, include_closed, sort_by=sort_by,
                               hints=hints, max_total=max_total, quantity=quantity, max_eta=max_eta)
        if prefer_cart:
            current = commerce.get_cart(db, user)["restaurant_id"]
            if current:
                rows.sort(key=lambda r: r["restaurant_id"] != current)
        return {"restaurants": rows[:5], "hints": hints}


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
                allergens: list[str] = [], note: str | None = None) -> CartOut:
    """Add a dish with any extra allergies. Set an exact quantity with mode=set, zero removes. Limit 20."""
    with session() as (db, user):
        return commerce.add_to_cart(db, user, dish_id, quantity, mode, allergens, note)


@mcp.tool()
def preview_order() -> PreviewOut:
    """Validate and show the current cart, warnings and total. Ask for confirmation before placing."""
    with session() as (db, user):
        result = commerce.preview(db, user)
        audit(db, user.id, "mcp", "preview", total=result["total"])
        return result


@mcp.tool()
def place_order(confirmation_id: str, acknowledged_warnings: list[str] = []) -> OrderOut:
    """Use the latest preview id only after explicit consent. Acknowledge warning codes only after a second yes."""
    with session() as (db, user):
        result = commerce.place(db, user, confirmation_id, acknowledged_warnings)
        audit(db, user.id, "mcp", "placement", total=result["total"])
        return result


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


@mcp.tool()
def create_group_cart() -> CartOut:
    """Share the current cart using a new six-character code."""
    with session() as (db, user):
        return commerce.group(db, user)


@mcp.tool()
def join_group_cart(code: str) -> CartOut:
    """Join a host's group with an invitation code."""
    with session() as (db, user):
        limit(f"group:{user.id}", 15)
        return commerce.group(db, user, code)


@mcp.tool()
def clear_cart() -> CartOut:
    """Clear the cart and close its group after explicit permission."""
    with session() as (db, user):
        return commerce.clear_cart(db, user)


@mcp.tool()
def list_orders() -> dict:
    """List the signed-in user's orders, newest first."""
    with session() as (db, user):
        return {"orders": commerce.list_orders(db, user)}


@mcp.tool()
def apply_promo(code: str) -> CartOut:
    """Apply a coupon, or remove it with an empty code."""
    with session() as (db, user):
        return commerce.apply_promo(db, user, code)


class ComboItem(TypedDict):
    query: str
    quantity: int


@mcp.tool()
def add_combo(parts: list[ComboItem], sort_by: Literal["eta", "price", "spice"] = "eta",
              max_total: int | None = None) -> CartOut:
    """Find all requested dishes at one venue and add them atomically."""
    with session() as (db, user):
        return commerce.combo(db, user, parts, sort_by, max_total)
