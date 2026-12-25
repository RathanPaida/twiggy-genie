"""Verify the public judge contract, generated choices and session isolation."""
import asyncio
import json

import httpx

from app.client import connect
from app.config import PUBLIC_URL


def issue(client):
    response = client.post("/api/eval/token", json=dict(city="Bengaluru", diet="veg", allergens=["peanut"]))
    response.raise_for_status()
    assert response.headers["cache-control"] == "no-store"
    token = response.json()["token"]
    client.headers["Authorization"] = "Bearer " + token
    return token


def chat(client, message):
    response = client.post("/api/chat", json=dict(message=message)).raise_for_status()
    events = [json.loads(row[6:]) for row in response.text.splitlines() if row.startswith("data: ")]
    print(message, events[-1].get("model"), events[-1]["text"], flush=True)
    assert events[-1]["type"] == "message"
    return events


async def tools(token):
    async with connect(token) as client:
        names = {t.name for t in (await client.list_tools()).tools}
        assert {"search_restaurants", "get_menu", "add_to_cart", "get_cart", "preview_order",
                "place_order", "get_order_status", "cancel_order"} <= names
        result = await client.call_tool("get_cart", {})
        assert not result.is_error and not result.structured_content["items"]
        print("Judge token accepted by MCP,", len(names), "tools", flush=True)


def main():
    with httpx.Client(base_url=PUBLIC_URL, timeout=90) as client:
        token = issue(client)
        asyncio.run(tools(token))
        previous = set()\n        for phrase in ("I'm hungry", "suggest lunch", "make it two"):
            events = chat(client, phrase)
            reply = events[-1]
            assert reply["model"] == "flan-t5-small"
            generated = reply["generation"]
            assert generated["decoder_steps"] > 0 and len(set(generated["options"])) == 2
            current = {name.partition(" (")[0] for name in generated["options"]}
            if phrase == "suggest lunch":
                assert current.isdisjoint(previous)
            previous = current
            assert all(name in reply["text"] for name in generated["options"])
            assert not client.get("/api/cart").json()["items"]
        preview = chat(client, "the second one")[-2]
        assert preview["name"] == "preview_order"
        item = preview["result"]["items"][0]
        assert item["name"] == generated["options"][1] and item["quantity"] == 2
        assert not client.get("/api/orders").json()
        assert issue(client) != token
        assert not client.get("/api/cart").json()["items"]
        assert not client.get("/api/chat").json()["messages"]
        print("Separate cart and conversation confirmed", flush=True)
        client.post("/api/logout").raise_for_status()
        assert client.get("/api/cart").status_code == 401


if __name__ == "__main__":
    main()
