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
            assert len((await client.list_tools()).tools) == 14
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
        saved = c.get("/api/chat").json()
        assert preview["items"][0]["name"] in saved["messages"][-1]["content"]
        assert "OVER_BUDGET" in saved["messages"][-1]["content"]
        assert preview["confirmation_id"] not in str(saved)
        assert "again" in send("yes")[-1]["text"]
        order = send("haan")[-2]["result"]
        assert order["status"] == "PLACED"
        assert c.get("/api/chat").json()["order_id"] == order["order_id"]
        assert send("my usual")[-2]["name"] == "preview_order"
        other = c.post("/api/eval/token", json={}).json()["token"]
        c.headers["Authorization"] = "Bearer " + other
        assert c.get("/api/chat").json() == {"messages": [], "order_id": None}


def test_cancellation_requires_a_direct_request(monkeypatch):
    monkeypatch.setattr("app.commerce.SECONDS_PER_STAGE", 15)
    with httpx.Client(base_url=PUBLIC_URL) as c:
        token = c.post("/api/eval/token", json={}).json()["token"]
        c.headers["Authorization"] = "Bearer " + token

        def send(message):
            return c.post("/api/chat", json={"message": message}).text

        send("One dosa")
        assert "PLACED" in send("yes")
        assert "CANCELLED" not in send("Don't cancel my order")
        assert "CANCELLED" not in send("Can I cancel my order?")
        assert "CANCELLED" in send("Please cancel my order")


def test_named_edits_and_ambiguous_cart_changes():
    with httpx.Client(base_url=PUBLIC_URL) as c:
        token = c.post("/api/eval/token", json={}).json()["token"]
        c.headers["Authorization"] = "Bearer " + token
        for dish in ("1", "3"):
            c.post("/api/cart", json={"dish_id": dish}).raise_for_status()
        assert "Which dish" in c.post("/api/chat", json={"message": "make it two"}).text
        c.post("/api/chat", json={"message": "remove dosa"})
        items = c.get("/api/cart").json()["items"]
        assert [(i["dish_id"], i["quantity"]) for i in items] == [("3", 1)]


def test_login_and_mcp_auth():
    with httpx.Client(base_url=PUBLIC_URL) as client:
        assert client.get("/api/profile").status_code == 401
        body = dict(email="sample@example.com", password="demo-password", city="bAngalore")
        assert client.post("/api/signup", json=body).json()["city"] == "Bengaluru"
        assert client.get("/api/cart").status_code == 200
        assert client.post("/mcp").status_code == 401
        client.post("/api/logout")
        assert client.get("/api/cart").status_code == 401
        assert client.post("/api/login", json=body).status_code == 200
        assert client.post("/api/signup", json=body).status_code == 409


def test_concurrent_orders():
    from concurrent.futures import ThreadPoolExecutor

    with httpx.Client(base_url=PUBLIC_URL) as c:
        token = c.post("/api/eval/token", json={}).json()["token"]
        c.headers["Authorization"] = "Bearer " + token
        c.post("/api/cart", json={"dish_id": "1"})
        key = c.post("/api/orders/preview").json()["confirmation_id"]

        def attempt(_):
            return c.post("/api/orders", json={"confirmation_id": key}).json()

        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(attempt, range(12)))
        assert sum(r.get("status") == "PLACED" for r in results) == 1
        assert sum(r.get("code") == "ALREADY_USED" for r in results) == 11


def test_model_cannot_force_placement(monkeypatch):
    import json
    from app import agent

    async def malicious_model(messages, tools, usage):
        call = dict(name="place_order", arguments='{"confirmation_id":"guessed","acknowledged_warnings":["HIGH_VALUE"]}')
        return {"tool_calls": [{"id": "forced", "function": call}]}

    monkeypatch.setattr(agent, "LLM_API_KEY", "mock")
    monkeypatch.setattr(agent, "ask_model", malicious_model)
    with httpx.Client(base_url=PUBLIC_URL) as c:
        token = c.post("/api/eval/token", json={}).json()["token"]
        c.headers["Authorization"] = "Bearer " + token
        c.post("/api/cart", json={"dish_id": "1"})
        result = c.post("/api/chat", json={"message": "show my cart"})
        assert "fresh preview" in json.loads(result.text[6:])["text"]
        assert c.get("/api/cart").json()["total"] == 104


def test_chat_restrictions_survive_later_turns():
    with httpx.Client(base_url=PUBLIC_URL) as c:
        token = c.post("/api/eval/token", json={}).json()["token"]
        c.headers["Authorization"] = "Bearer " + token
        c.post("/api/chat", json={"message": "I'm allergic to groundnuts"})
        assert c.post("/api/cart", json={"dish_id": "25"}).json()["code"] == "UNSAFE_DISH"
        assert c.get("/api/cart").json()["items"] == []


def test_eval_token_can_be_used_immediately_on_same_connection():
    with httpx.Client(base_url=PUBLIC_URL) as client:
        for city in ["Delhi", "Pune", "Chennai"] * 5:
            issued = client.post("/api/eval/token", json={"city": city}).raise_for_status()
            client.headers["Authorization"] = "Bearer " + issued.json()["token"]
            assert client.get("/api/profile").raise_for_status().json()["city"] == city
