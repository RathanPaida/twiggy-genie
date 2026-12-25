import json
import os

import httpx
import pytest

from app import config, controls, demo, generation, semantic, auth


def chat(client, message):
    response = client.post("/api/chat", json={"message": message}).raise_for_status()
    return [json.loads(s[6:]) for s in response.text.splitlines() if s.startswith("data: ")]


def test_judge_profile_only(monkeypatch):
    monkeypatch.setattr(config, "PRODUCTION", True)
    monkeypatch.setattr(config, "EVAL_ENABLED", False)
    monkeypatch.setattr(config, "EVAL_ADMIN_KEY", "")
    monkeypatch.setattr(config, "JUDGE_MODE", "public")
    with httpx.Client(base_url=config.PUBLIC_URL) as client:
        def issue(city):
            return client.post("/api/eval/token", json={"diet": "veg", "city": city})

        assert issue("invalid").status_code == 422
        a, b = issue("Bengaluru"), issue("Delhi")
        assert a.headers["cache-control"] == "no-store" and not a.cookies
        for response, city in [(a, "Bengaluru"), (b, "Delhi")]:
            headers = {"Authorization": "Bearer " + response.json()["token"]}
            assert client.get("/api/profile", headers=headers).json()["city"] == city
            assert client.get("/api/cart", headers=headers).json()["items"] == []
        assert client.post("/api/refresh").status_code == 401
        monkeypatch.setattr(config, "LLM_API_KEY", "fake")
        assert issue("Delhi").status_code == 403
        monkeypatch.setattr(config, "LLM_API_KEY", "")
        monkeypatch.setattr(config, "EVAL_ADMIN_KEY", "test")
        assert issue("Delhi").status_code == 403
        monkeypatch.setattr(config, "EVAL_ADMIN_KEY", "")
        for mode in ("off", "standard", "unknown"):
            monkeypatch.setattr(config, "JUDGE_MODE", mode)
            assert issue("Delhi").status_code == 403


def test_judge_quota(monkeypatch):
    monkeypatch.setattr(config, "JUDGE_MODE", "public")
    monkeypatch.setattr(auth, "limit", lambda key, count, **kw: controls.limit("judge-test:" + key, 1))
    with httpx.Client(base_url=config.PUBLIC_URL) as client:
        assert client.post("/api/eval/token", json={}).status_code == 200
        assert client.post("/api/eval/token", json={}).status_code == 429


@pytest.mark.parametrize("message,food,count", [
    ("four dosai", "dosa", 4), ("do idly", "idli", 2), ("do you have idli", "idli", 1),
    ("two panner biriyani", "paneer biryani", 2), ("चार समोसा", "samosa", 4),
    ("butter chicken", "butter chicken", 1), ("chocolate brownie", "chocolate brownie", 1),
])
def test_language(message, food, count):
    assert demo.parse(demo.translate(message)) == (food, count)


def test_constraints():
    assert demo.plan("do dosa 300 ke andar", [], [], None)[1]["max_total"] == 299
    assert isinstance(demo.plan("don't order dosa", [], [], None), str)
    assert not semantic.matches_preferences("large dosa", "Dosa (Regular)")
    assert not semantic.matches_preferences("dessert without chocolate", "Chocolate Cake")
    assert semantic.matches_preferences("dessert without chocolate", "Fruit Custard")
    assert generation.unique_names(["Dosa", "Dosa (Large)", "[text withheld]", "Tea"]) == ["Dosa", "Tea"]


def test_recommendation_flow(monkeypatch):
    class Stub:
        def generate(self, request, names, slot):
            return {"text": f"How about {names[0]} or {names[1]}?", "options": names[:2]}
    monkeypatch.setattr(generation, "generator", Stub())
    with httpx.Client(base_url=config.PUBLIC_URL, timeout=30) as client:
        token = client.post("/api/eval/token", json={"diet": "veg"}).json()["token"]
        client.headers["Authorization"] = "Bearer " + token
        reply = chat(client, "make it two")[-1]
        assert reply["model"] == generation.MODEL
        assert not client.get("/api/cart").json()["items"]
        second = reply["generation"]["options"][1]
        preview = chat(client, "the second one")[-2]
        assert preview["name"] == "preview_order"
        item = preview["result"]["items"][0]
        assert item["name"] == second and item["quantity"] == 2
        assert not client.get("/api/orders").json()
        chat(client, "suggest a dosa under 1")
        assert not any(e.get("name") == "place_order" for e in chat(client, "yes"))


@pytest.mark.skipif(os.getenv("GENERATION_TEST") != "1", reason="Requires FLAN-T5")
def test_real_generation():
    model = generation.Generator()
    names = ["Masala Dosa", "Coffee", "Tea", "Paneer Tikka"]
    response = model.generate("a warm drink", names, "breakfast")
    assert response["decoder_steps"] > 0 and response["text"].endswith("?")
    assert len(set(response["options"])) == 2
    assert set(response["options"]) <= set(names)


def test_variety_and_repeat(monkeypatch):
    class Stub:
        def generate(self, message, names, slot):
            return {"options": names[:2]}
    monkeypatch.setattr(generation, "generator", Stub())
    names = ["Idli", "Dosa (Regular)", "Dosa (Large)", "Dal", "Vada"]
    prior = ["Idli", "Dosa"]
    assert generation.suggest("something else", names, "lunch", prior)["options"] == ["Dal", "Vada"]
    assert generation.suggest("same again", names, "lunch", prior)["options"] == names[:2]
    assert generation.suggest("more", names[:2], "lunch", prior)["options"] == names[:2]


def test_internal_mcp_still_authenticates(monkeypatch):
    from urllib.parse import urlsplit
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://example.org")
    monkeypatch.setenv("PORT", str(urlsplit(config.PUBLIC_URL).port))
    with httpx.Client(base_url=config.PUBLIC_URL, timeout=30) as client:
        token = client.post("/api/eval/token", json={"diet": "veg"}).json()["token"]
        client.headers["Authorization"] = "Bearer " + token
        assert chat(client, "masala dosa")[-2]["name"] == "preview_order"
