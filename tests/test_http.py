import asyncio

import httpx

from app.client import connect
from app.config import PUBLIC_URL


def test_mcp_tools():
    with httpx.Client(base_url=PUBLIC_URL) as c:
        for header in ("", "Bearer bad"):
            assert c.post("/mcp", headers={"Authorization": header}).status_code == 401
        token = c.post("/api/eval/token", json={"diet": "veg"}).json()["token"]

    async def check():
        async with connect(token) as client:
            assert len((await client.list_tools()).tools) == 8
            fake = await client.call_tool("place_order", {"confirmation_id": "fake"})
            assert fake.is_error and "INVALID_CONFIRMATION" in fake.content[0].text

            async def call(name, **args):
                result = await client.call_tool(name, args)
                assert not result.is_error, result
                return result.structured_content

            r = (await call("search_restaurants", query="dosa"))["restaurants"][0]
            await call("get_menu", restaurant_id=r["restaurant_id"])
            await call("add_to_cart", dish_id=r["matching_dishes"][0]["dish_id"])
            assert (await call("get_cart"))["total"] > 0
            preview = await call("preview_order")
            order = await call("place_order", confirmation_id=preview["confirmation_id"])
            assert (await call("get_order_status", order_id=order["order_id"]))["status"] == "PLACED"
            assert (await call("cancel_order", order_id=order["order_id"]))["status"] == "CANCELLED"

    asyncio.run(check())


def test_chat():
    import json

    with httpx.Client(base_url=PUBLIC_URL, timeout=20) as c:
        token = c.post("/api/eval/token", json={"budget": 300}).json()["token"]
        c.headers["Authorization"] = "Bearer " + token

        def send(message):
            response = c.post("/api/chat", json={"message": message})
            return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]

        assert "?" in send("I'm hungry")[-1]["text"]
        assert not c.get("/api/cart").json()["items"]
        assert send("Something spicy under ₹300")[-2]["name"] == "preview_order"
        preview = send("Yes but make it two")[-2]["result"]
        assert preview["items"][0]["quantity"] == 2
        assert "again" in send("yes")[-1]["text"]
        assert send("haan")[-2]["result"]["status"] == "PLACED"
        assert send("my usual")[-2]["name"] == "preview_order"
