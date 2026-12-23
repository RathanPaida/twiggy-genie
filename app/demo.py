"""Small deterministic tool planner for offline demonstrations."""
import re

FOODS = ("chocolate cake", "egg fried rice", "peanut chaat", "sesame toast", "mango lassi",
         "paneer tikka", "masala dosa", "dosa", "idli", "veg biryani", "chicken biryani", "biryani", "fried rice",
         "paneer", "chaat", "dal rice", "naan", "chole", "poha", "rajma", "prawn", "lassi", "momos",
         "noodles", "thali", "fish", "kaju", "cake", "soup", "toast", "chicken tikka", "chef special",
         "uttapam", "paniyaram", "pulao", "chow mein", "kathi roll", "paratha", "kulfi",
         "salad", "smoothie", "milkshake", "samosa", "muffin", "chicken wings", "crab",
         "khichdi", "upma", "rice bowl", "sandesh", "mackerel", "phirni", "dum biryani",
         "south indian", "punjabi", "chinese", "pizza", "burger")
NUMBERS = {"one": 1, "two": 2, "three": 3, "do": 2, "ek": 1}


def plan(message, history, usual, order_id):
    text = message.lower()
    food = max((f for f in FOODS if f in text), key=len, default="")
    match = re.search(r"\b(\d+|one|two|three|do|ek)\b", text)
    count = NUMBERS.get(match[1], match[1]) if match else 1
    price = re.search(r"(?:under|below|max|₹)\s*₹?(\d+)", text)
    if price and match and match[1] == price[1]:
        count = 1
    if history:
        tool, data = history[-1]
        if tool == "search_restaurants":
            if not data["restaurants"]:
                return "I found no matching dishes. Try something else?"
            dish = data["restaurants"][0]["matching_dishes"][0]
            return "add_to_cart", dict(dish_id=dish["dish_id"], quantity=int(count))
        if tool == "get_cart" and data["items"] and ("make it" in text or "remove" in text):
            matches = [i for i in data["items"] if food in i["name"].lower()]
            if len(matches) != 1:
                return "Which dish should I change? You can also edit quantities in your cart."
            return "add_to_cart", dict(dish_id=matches[0]["dish_id"], mode="set",
                                       quantity=0 if "remove" in text else int(count))
        if tool in ("get_cart", "add_to_cart"):
            if not data["items"]:
                return "Your cart is empty."
            return "preview_order", {}
        return "Order status — " + data["status"]
    if order_id and any(w in text for w in ("cancel", "track", "status")):
        return "get_order_status", {"order_id": order_id}
    if any(w in text for w in ("make it", "remove", "cart", "preview", "checkout")):
        return "get_cart", {}
    if "usual" in text and usual:
        return "add_to_cart", {"dish_id": usual[0]["dish_id"]}
    spicy = "spicy" in text or "teekha" in text
    if not food and not spicy:
        return "What sounds good today — a dish, a cuisine, or something spicy?"
    args = dict(query=food, min_spice=4 if spicy else 0)
    if price:
        units = 1 if "each" in text else max(1, int(count))
        args["max_price"] = (int(price[1]) - 1) // units
    return "search_restaurants", args
