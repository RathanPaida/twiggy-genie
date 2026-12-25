"""Small deterministic tool planner for offline demonstrations."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

FOODS = ("fish fry", "grilled chicken bowl", "hyderabadi chicken biryani", "jeera rice",
         "kung pao chicken", "lemon rice", "medu vada", "millet khichdi", "mutton biryani",
         "mysore masala dosa", "paneer butter masala", "paneer tikka salad", "pani puri",
         "peanut chikki", "quinoa salad", "rava upma", "rogan josh", "schezwan fried rice",
         "sprouts chaat", "veg dum biryani", "veg hakka noodles", "veg manchurian", "veg thali",
         "butter chicken", "dal makhani", "chilli paneer", "kadai paneer", "palak paneer",
         "chocolate brownie", "fruit custard", "aloo paratha", "bhel puri", "chole bhature",
         "dabeli", "egg biryani", "idli sambar", "chicken kathi roll", "crab masala",
         "chettinad chicken", "rasmalai", "rasgulla", "jalebi", "pav bhaji", "vada pav",
         "plain dosa", "chai", "gulab jamun", "rice", "sabzi", "butter naan", "paneer biryani", "prawn curry", "dessert", "chocolate cake", "egg fried rice", "peanut chaat", "sesame toast", "mango lassi",
         "paneer tikka", "masala dosa", "dosa", "idli", "veg biryani", "chicken biryani", "biryani", "fried rice",
         "paneer", "chaat", "dal rice", "naan", "chole", "poha", "rajma", "prawn", "lassi", "momos",
         "noodles", "thali", "fish", "kaju", "cake", "soup", "toast", "chicken tikka", "chef special",
         "uttapam", "paniyaram", "pulao", "chow mein", "kathi roll", "paratha", "kulfi",
         "salad", "smoothie", "milkshake", "samosa", "muffin", "chicken wings", "crab",
         "khichdi", "upma", "rice bowl", "sandesh", "mackerel", "phirni", "dum biryani",
         "south indian", "punjabi", "chinese", "pizza", "burger")
NUMBERS = {"one": 1, "two": 2, "three": 3, "do": 2, "ek": 1, "four": 4, "five": 5, "six": 6}


MEALS = {
    "breakfast": ("poha, idli or dosa", "पोहा, इडली या डोसा"),
    "lunch": ("thali or biryani", "थाली या बिरयानी"),
    "snacks": ("chaat or momos", "चाट या मोमोज"),
    "dinner": ("soup or curry", "सूप या करी"),
    "late_night": ("light soup or idli", "हल्का सूप या इडली"),
}
ALIASES = {"dosai": "dosa", "dosae": "dosa", "biriyani": "biryani", "briyani": "biryani",
           "panner": "paneer",
           "idly": "idli", "idlys": "idlis", "sambhar": "sambar", "panir": "paneer",
           "दोसा": "dosa", "चिकन": "chicken", "समोसा": "samosa", "पराठा": "paratha",
           "मिठाई": "dessert", "meetha": "dessert", "mithai": "dessert", "sweets": "dessert",
           "सबसे सस्ता": "cheapest", "jaldi": "fastest", "चार": "four", "पाँच": "five",
           "दो": "two", "एक": "one", "तीन": "three", "डोसा": "dosa", "मसाला": "masala",
           "इडली": "idli", "चावल": "rice", "chawal": "rice", "चाय": "chai", "गुलाब जामुन": "gulab jamun",
           "subzi": "sabzi", "सब्जी": "sabzi", "तीखा": "spicy", "बिरयानी": "biryani", "पनीर": "paneer",
           "दो कर दो": "make it two", "इसे दो करो": "make it two", "मोमोज": "momos", "पोहा": "poha"}


def clock(at=None):
    at = at or datetime.now(ZoneInfo("Asia/Kolkata"))
    minute = at.hour * 60 + at.minute
    slot = next((name for name, lo, hi in [("breakfast", 360, 660), ("lunch", 660, 930),
                                         ("snacks", 930, 1140), ("dinner", 1140, 1410)]
                 if lo <= minute < hi), "late_night")
    return {"time_ist": at.strftime("%H:%M"), "meal_slot": slot}


def translate(text):
    for phrase in sorted(ALIASES, key=len, reverse=True):
        text = re.sub(r"(?<!\w)" + phrase + r"(?!\w)", ALIASES[phrase], text)
    return re.sub(r"(?:₹\s*)?(\d+)\s*(?:rupees?|rs\.?|रुपये)?\s*(?:ke andar|se kam|से कम|के अंदर)", r"under \1", text)


def parse(text):
    food = max((f for f in FOODS if re.search(r"\b" + f + r"(?:s|es)?\b", text)), key=len, default="")
    text = re.sub(r"\bdo\s+(?:you|we|i|not)\b", "", text)
    match = re.search(r"\b(\d+|one|two|three|four|five|six|do|ek)\b", text)
    count = int(NUMBERS.get(match[1], match[1])) if match else 1
    return food, count


def explain(hints, hindi):
    if hints.get("filtered_allergen"):
        reason = "एलर्जी के कारण यह उपलब्ध नहीं है।" if hindi else "Your allergy restrictions exclude these matches."
    elif hints.get("filtered_diet"):
        reason = "यह आपके आहार के अनुकूल नहीं है।" if hindi else "These matches conflict with your diet."
    elif hints.get("closed_matches"):
        reason = "रेस्तरां अभी बंद है।" if hindi else "Matching restaurants are closed."
    elif hints.get("min_price_found"):
        reason = "बजट या समय में कोई विकल्प नहीं।" if hindi else "No match within the price or delivery limit."
    else:
        reason = "कोई मेल नहीं मिला।" if hindi else "No matching dishes."
    options = ", ".join(hints.get("alternatives", []))
    if options:
        return reason + (f" {options} आज़माएँ?" if hindi else f" Try {options}?")
    return reason + (" कुछ और चाहिए?" if hindi else " Try something else?")


def plan(message, history, usual, order_id, hindi=False, slot=None):
    text = translate(message.lower())
    if not history and re.search(r"\b(?:do not|don't|dont|never)\s+(?:add|order|buy|place|want)\b", text):
        return "कार्ट नहीं बदला।" if hindi else "I left your cart unchanged."
    food, count = parse(text)
    price = re.search(r"(?:under|below|max|₹)\s*₹?(\d+)", text)
    if price:
        food, count = parse(text.replace(price[0], ""))
    eta = re.search(r"(\d+)\s*(?:mins?|minutes?)", text)
    if eta:
        food, count = parse(text.replace(eta[0], "").replace(price[0] if price else "", ""))
    if venue := re.search(r"\bfrom ([^,]+)", text):
        food, count = venue[1], 1
    sort = "price" if "cheapest" in text else "spice" if "spiciest" in text else "eta"
    if history:
        tool, data = history[-1]
        if tool == "search_restaurants":
            if not data["restaurants"]:
                return explain(data["hints"], hindi)
            dish = data["restaurants"][0]["matching_dishes"][0]
            return "add_to_cart", dict(dish_id=dish["dish_id"], quantity=int(count))
        if tool == "get_cart" and data["items"] and ("make it" in text or "remove" in text):
            matches = [i for i in data["items"] if i["added_by_user_id"] == data["viewer_id"]
                       and food in i["name"].lower()]
            if len(matches) != 1:
                return "कौन सा व्यंजन बदलना है?" if hindi else "Which dish should I change? You can also edit quantities in your cart."
            return "add_to_cart", dict(dish_id=matches[0]["dish_id"], mode="set",
                                       quantity=0 if "remove" in text else int(count))
        if tool in ("get_cart", "add_to_cart", "add_combo", "apply_promo", "clear_cart"):
            if not data["items"]:
                if "make it" in text:
                    return "कौन सा व्यंजन चाहिए?" if hindi else "Which dish should I add?"
                return "कार्ट खाली है।" if hindi else "Your cart is empty."
            if data["viewer_id"] != data["host_user_id"]:
                return "होस्ट ऑर्डर पूरा करेंगे।" if hindi else "The host can review and confirm the group cart."
            return "preview_order", {}
        return "Order status — " + data["status"]
    if text in ("clear cart", "clear my cart", "empty my cart"):
        return "clear_cart", {}
    if promo := re.fullmatch(r"apply (?:promo )?(\w+)", text):
        return "apply_promo", {"code": promo[1]}
    if order_id and any(w in text for w in ("cancel", "track", "status")):
        return "get_order_status", {"order_id": order_id}
    if any(w in text for w in ("make it", "remove", "cart", "preview", "checkout")):
        return "get_cart", {}
    if "usual" in text and usual:
        return "add_to_cart", {"dish_id": usual[0]["dish_id"]}
    spicy = "spicy" in text or "teekha" in text
    parts = re.split(r"\s+(?:and|और|&)\s+", text.replace(price[0], "") if price else text)
    if len(parts) > 1:
        parsed = [parse(part) for part in parts]
        if all(name for name, _ in parsed):
            return "add_combo", dict(parts=[dict(query=n, quantity=q) for n, q in parsed], sort_by=sort,
                                     max_total=int(price[1]) - 1 if price else None)
        return "कौन से व्यंजन चाहिए?" if hindi else "Which dishes would you like together?"
    if not food and not spicy and not any(w in text for w in ("lunch", "dinner", "jain food", "breakfast")):
        options = MEALS[slot or clock()["meal_slot"]][int(hindi)]
        return f"क्या आप {options} चाहेंगे?" if hindi else f"Would you like {options}?"
    args = dict(query=food, min_spice=4 if spicy else 0, quantity=count, sort_by=sort, prefer_cart=True)
    if price:
        args["max_price" if "each" in text else "max_total"] = int(price[1]) - 1
    if eta:
        args["max_eta"] = int(eta[1])
    return "search_restaurants", args
