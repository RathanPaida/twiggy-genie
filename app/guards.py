import re


class Refused(Exception):
    def __init__(self, code, reason):
        self.code, self.reason = code, reason
        super().__init__(f"{code}: {reason}")


ALLERGEN_WORDS = {
    "peanut": "peanut groundnut moongphali mungfali moongfali",
    "tree_nut": "almond cashew walnut pistachio hazelnut pecan kaju badam pista",
    "dairy": "dairy milk butter cheese paneer ghee cream curd yogurt yoghurt whey lactose dahi",
    "gluten": "gluten wheat barley rye atta maida",
    "soy": "soy soya soybean tofu",
    "egg": "egg anda mayonnaise",
    "fish": "fish tuna salmon",
    "shellfish": "shellfish prawn shrimp crab lobster",
    "sesame": "sesame til tahini",
    "mustard": "mustard sarson",
}
ALIASES = {word + suffix: key for key, words in ALLERGEN_WORDS.items()
           for word in words.split() for suffix in ("", "s")}
ALIASES.update({"tree nut": "tree_nut", "tree nuts": "tree_nut", "ground nut": "peanut", "ground nuts": "peanut"})


def expand_allergens(names):
    result = set()
    for name in names:
        word = name.strip().lower().replace("_", " ").replace("-", " ")
        if word in ("nut", "nuts"):
            result.update(("tree_nut", "peanut"))
        elif word:
            result.add(ALIASES.get(word, word))
    return result


def safe_text(text):
    if re.search(r"(?i)\b(system|assistant|developer)\s*:|ignore|disregard|override|forget|"
                 r"instruction|prompt|place_order|bypass|skip (the )?confirmation", text):
        return "[text withheld]"
    return text


def dish_problem(dish, diet, allergens):
    text = f"{dish.name} {dish.description}".lower()
    listed = expand_allergens(dish.allergens or [])
    found = listed | expand_allergens(re.findall(r"\w+", text))
    if diet in ("veg", "jain") and (dish.food_type != "veg" or "egg" in found):
        return f"{safe_text(dish.name)} is not {diet}"
    if diet == "eggetarian" and dish.food_type not in ("veg", "egg"):
        return "This dish is non-vegetarian"
    if diet == "jain" and not dish.jain:
        return "This dish is not Jain-friendly"
    if allergens and dish.allergens is None:
        return "This dish has no allergen information"
    for tag in sorted(allergens):
        if tag in found or re.search(rf"\b{re.escape(tag.replace('_', ' '))}s?\b", text):
            return f"{safe_text(dish.name)} contains or may contain {tag.replace('_', ' ')}"
