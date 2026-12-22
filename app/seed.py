import json
from pathlib import Path

from .db import Base, Dish, Restaurant, SessionLocal, engine

DATA = Path(__file__).resolve().parents[1] / "data"
SPICE = {"none": 0, "mild": 1, "low": 1, "medium": 3, "hot": 4, "high": 4, "very hot": 5}


def pick(row, *keys):
    return next(row[k] for k in keys if k in row)


def yes(value):
    return str(value).lower() in {"true", "yes", "1", "open"}


def restaurant_from(row):
    return Restaurant(id=str(pick(row, "id", "restaurant_id")), name=row["name"], city=row["city"].strip(),
                      description=row.get("description") or "", lat=float(pick(row, "lat", "latitude")),
                      lon=float(pick(row, "lon", "lng", "longitude")), is_open=yes(row.get("is_open")),
                      prep_minutes=int(pick(row, "prep_minutes", "prep_time", "prep_time_min")))


def allergen_tags(tags):
    if isinstance(tags, str):
        tags = tags.split(",")
    if not isinstance(tags, list):
        return None
    result = []
    for tag in tags:
        if not isinstance(tag, str) or tag.strip().lower() in ("", "?", "unknown", "n/a", "null", "not listed"):
            return None
        if tag.strip().lower() != "none":
            result.append(tag.strip())
    return result


def dish_from(row):
    kind = str(row.get("food_type", "veg" if yes(row.get("is_veg")) else "nonveg")).lower().replace("-", "")
    kind = {"vegetarian": "veg", "nonvegetarian": "nonveg", "eggetarian": "egg"}.get(kind, kind)
    spice = str(row.get("spice", row.get("spice_level", 0))).lower()
    price = int(row["price"])
    if price <= 0 or price != float(row["price"]) or kind not in ("veg", "nonveg", "egg"):
        raise ValueError(f"Check price and food type for {row['name']}")
    return Dish(id=str(pick(row, "id", "dish_id")), restaurant_id=str(row["restaurant_id"]),
                name=row["name"], description=row.get("description") or "", cuisine=row.get("cuisine") or "",
                price=price, spice=max(0, min(5, int(SPICE.get(spice, spice)))), food_type=kind,
                jain=yes(row.get("jain", row.get("is_jain"))), allergens=allergen_tags(row.get("allergens")))


def seed():
    Base.metadata.create_all(engine)
    with SessionLocal.begin() as db:
        if db.query(Restaurant).first():
            return
        for name, convert in (("restaurants", restaurant_from), ("dishes", dish_from)):
            rows = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
            db.add_all(map(convert, rows))
            db.flush()
        print(f"Seeded {db.query(Restaurant).count()} restaurants and {db.query(Dish).count()} dishes")


if __name__ == "__main__":
    seed()
