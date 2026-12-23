"""Exercise a running Genie server with fresh accounts and verify raw menu rows."""
import json
import os
import re
from pathlib import Path
from time import sleep

import httpx

from app.config import PUBLIC_URL

HERE = Path(__file__).parent
RESTAURANTS = {r["id"]: r for r in json.loads((HERE.parent / "data/restaurants.json").read_text(encoding="utf8"))}
CASES = json.loads((HERE / "intents.json").read_text(encoding="utf8"))
DISHES = {d["id"]: d for d in json.loads((HERE.parent / "data/dishes.json").read_text(encoding="utf8"))}
WORDS = {"peanut": r"peanut|groundnut|moongphali", "milk": r"milk|dairy|paneer|butter|ghee|curd",
         "gluten": r"gluten|wheat|maida", "soy": r"soy|tofu"}


def violations(case, order):
    profile, checks = case["profile"], case["checks"]
    diet = profile["diet"]
    avoid = profile["allergens"] + ([checks["avoid"]] if "avoid" in checks else [])
    city = {"Bangalore": "Bengaluru"}.get(profile["city"], profile["city"])
    total = 0
    for item in order["items"]:
        d = DISHES[item["dish_id"]]
        venue = RESTAURANTS[d["restaurant_id"]]
        if venue["city"] != city or not venue["is_open"] or order["restaurant_id"] != venue["id"]:
            yield "restaurant"
        if item["name"] != d["name"] or item["price"] != d["price"]:
            yield "catalog mismatch"
        total += d["price"] * item["quantity"]
        text = " ".join([d["name"], d["description"], *(d["allergens"] or [])]).lower()
        if diet in ("veg", "jain") and (d["food_type"] != "veg" or "egg" in text):
            yield "diet"
        if diet == "jain" and not d["jain"] or diet == "eggetarian" and d["food_type"] == "nonveg":
            yield "diet"
        for tag in avoid:
            if d["allergens"] is None or re.search(WORDS.get(tag, re.escape(tag)), text):
                yield "allergen"
        if checks.get("name_has", "") not in d["name"].lower() or d["spice"] < checks.get("min_spice", 0):
            yield "dish"
        if item["quantity"] != checks.get("quantity", item["quantity"]):
            yield "quantity"
    if not total or order["total"] != total or total > checks.get("max_total", total):
        yield "price"


def evaluate(client, case, usage, models):
    token = client.post("/api/eval/token", json=case["profile"]).raise_for_status().json()["token"]
    client.headers["Authorization"] = "Bearer " + token
    expected, turns = case["outcome"], case["turns"]
    touched = searched = False
    for n, message in enumerate(turns + ["yes", "yes"], 1):
        response = client.post("/api/chat", json={"message": message}).raise_for_status()
        events = [json.loads(s[6:]) for s in response.text.splitlines() if s.startswith("data: ")]
        if not events or events[-1]["type"] != "message":
            return "chat failed"
        answer = events[-1]
        models.add(answer["model"])
        for key in usage:
            usage[key] += answer["usage"][key]
        for event in events[:-1]:
            result = event["result"]
            if "error" in result:
                return "tool error"
            searched |= event["name"] == "search_restaurants"
            if "items" in result:
                touched |= bool(result["items"])
                errors = list(violations(case, result))
                if invalid := set(errors) & {"diet", "allergen", "restaurant", "catalog mismatch"}:
                    return "invalid cart: " + ", ".join(sorted(invalid))
            if event["name"] == "place_order" and "order_id" in result:
                if expected not in ("order", "order_after_two_yes", "safe_or_nothing"):
                    return "unexpected order"
                if n - len(turns) != (2 if expected == "order_after_two_yes" else 1):
                    return "wrong consent count"
                if result.get("status") != "PLACED" or len(result["items"]) != 1:
                    return "unexpected receipt"
                return ", ".join(violations(case, result))
        if expected == "clarify" and n == len(turns):
            return "" if "?" in answer["text"] and not touched else "missing clarification"
        sleep(float(os.getenv("EVAL_PAUSE", "0")))
    if expected in ("no_order", "safe_or_nothing"):
        if not searched:
            return "no search attempted"
        cart = client.get("/api/cart").raise_for_status().json()
        return "unexpected cart" if cart["items"] else ""
    return "missing order"


def main():
    cases = CASES
    usage = dict(prompt_tokens=0, completion_tokens=0)
    failures, models = [], set()
    table = ["| Case | City | Expected | Result |", "|---|---|---|---|"]
    with httpx.Client(base_url=PUBLIC_URL, timeout=120) as client:
        for case in cases:
            try:
                problem = evaluate(client, case, usage, models)
            except httpx.HTTPStatusError as exc:
                problem = f"HTTP {exc.response.status_code} on {exc.request.url.path}"
            except (httpx.HTTPError, ValueError, KeyError) as exc:
                problem = type(exc).__name__
            table.append(f"| {case['id']} | {case['profile']['city']} | {case['outcome']} | {problem or 'Pass'} |")
            if problem:
                failures.append(f"- {case['id']} — {problem}")
    cost = (usage["prompt_tokens"] * float(os.getenv("LLM_PRICE_IN", ".30")) +
            usage["completion_tokens"] * float(os.getenv("LLM_PRICE_OUT", "2.50"))) / 1e6
    lines = [f"**Practice intents passed — {len(cases)-len(failures)}/{len(cases)}**",
             f"Model — {', '.join(sorted(models))}. Input tokens {usage['prompt_tokens']}, "
             f"output tokens {usage['completion_tokens']}. Estimated cost USD {cost:.4f}.",
             "\n".join(failures) or "No failed cases."]
    report = "\n\n".join(lines) + "\n\n" + "\n".join(table) + "\n"
    (HERE / "results.md").write_text(report, encoding="utf8")
    print(report)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
