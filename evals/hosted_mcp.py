"""Exercise the eight core tools on the hosted simulator with a disposable account."""
import asyncio
import secrets

import httpx

from app.client import connect
from app.config import PUBLIC_URL


async def check(token):
    async with connect(token) as client:
        tools = (await client.list_tools()).tools
        print(f"Discovered {len(tools)} tools")
        invalid = await client.call_tool("place_order", {"confirmation_id": "fake"})
        assert invalid.is_error and "INVALID_CONFIRMATION" in invalid.content[0].text

        async def call(name, **args):
            result = await client.call_tool(name, args)
            assert not result.is_error, name
            print(name, "passed")
            return result.structured_content

        search = await call("search_restaurants", query="masala dosa")
        venue = search["restaurants"][0]
        await call("get_menu", restaurant_id=venue["restaurant_id"])
        dish = venue["matching_dishes"][0]["dish_id"]
        await call("add_to_cart", dish_id=dish)
        cart = await call("get_cart")
        assert cart["items"][0]["dish_id"] == dish
        preview = await call("preview_order")
        assert not preview["warnings"] and preview["total"] == cart["total"]
        order = await call("place_order", confirmation_id=preview["confirmation_id"])
        status = await call("get_order_status", order_id=order["order_id"])
        cancelled = await call("cancel_order", order_id=order["order_id"])
        assert status["status"] == "PLACED" and cancelled["status"] == "CANCELLED"


if __name__ == "__main__":
    if not PUBLIC_URL.startswith("https://"):
        raise ValueError("Set PUBLIC_URL to the HTTPS simulator")
    with httpx.Client(base_url=PUBLIC_URL, timeout=120) as http:
        http.post("/api/signup", json=dict(email=f"mcp-{secrets.token_hex(10)}@example.org",
                  password=secrets.token_urlsafe(24), city="Bengaluru", diet="veg")).raise_for_status()
        try:
            asyncio.run(check(http.cookies["twiggy"]))
        finally:
            http.post("/api/logout").raise_for_status()
