import argparse
import json
import os
import zipfile
from collections import defaultdict
from pathlib import Path

from alembic import command
from alembic.config import Config
from .guards import safe_text

from .db import Dish, Restaurant, SessionLocal, engine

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
                      prep_minutes=int(row.get("prep_minutes", row.get("prep_time", row.get("prep_time_min", 0)))))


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
    kind = str(row.get("veg_type") or row.get("food_type", "veg" if yes(row.get("is_veg")) else "nonveg")).lower().replace("-", "")
    kind = {"vegetarian": "veg", "nonvegetarian": "nonveg", "eggetarian": "egg"}.get(kind, kind)
    spice = str(row.get("spice", row.get("spice_level", 0))).lower()
    price = int(row["price"])
    if isinstance(row['price'], bool) or price <= 0 or price != float(row["price"]) or kind not in ("veg", "nonveg", "egg"):
        raise ValueError(f"Check price and food type for {row['name']}")
    return Dish(id=str(pick(row, "id", "dish_id")), restaurant_id=str(row["restaurant_id"]),
                prep_minutes=row.get("prep_minutes"), name=row["name"], description=row.get("description") or "", cuisine=row.get("cuisine") or "",
                price=price, spice=max(0, min(5, int(SPICE.get(spice, spice)))), food_type=kind,
                jain=yes(row.get("jain_friendly", row.get("jain", row.get("is_jain")))), allergens=allergen_tags(row.get("allergens")))


def catalog_file(name, source=None):
    path = Path(source or os.getenv("TWIGGY_CATALOG") or DATA)
    if path.is_dir():
        return json.loads((path / (name + ".json")).read_text(encoding="utf-8-sig"))
    with zipfile.ZipFile(path) as archive:
        entries = [f for f in archive.infolist() if Path(f.filename).name == name + ".json"]
        if len(entries) != 1 or entries[0].file_size > 32_000_000:
            raise ValueError(f"Expected one {name}.json under 32 MB")
        return json.loads(archive.read(entries[0]))


def verify(source=None):
    venues, dishes, warnings = {}, {}, defaultdict(list)
    restaurants = catalog_file("restaurants", source)
    for row in restaurants:
        venue = restaurant_from(row)
        if (venue.id in venues or not venue.name.strip() or not venue.city or
                not -90 <= venue.lat <= 90 or not -180 <= venue.lon <= 180 or venue.prep_minutes < 0):
            raise ValueError(f"Invalid restaurant {venue.id}")
        venues[venue.id] = venue
    for row in catalog_file("dishes", source):
        d = dish_from(row)
        spice = str(row.get("spice", row.get("spice_level", 0))).lower()
        if (d.id in dishes or not d.name.strip() or d.restaurant_id not in venues or
                not 0 <= int(SPICE.get(spice, spice)) <= 5 or (d.jain and d.food_type != "veg")
                or not {"food_type", "is_veg", "veg_type"}.intersection(row)):
            raise ValueError(f"Invalid dish {d.id}")
        venue = venues[d.restaurant_id]
        if d.prep_minutes is not None:
            if type(d.prep_minutes) is not int or d.prep_minutes < 1:
                raise ValueError(f"Invalid prep time {d.id}")
            if not venue.prep_minutes or d.prep_minutes < venue.prep_minutes:
                venue.prep_minutes = d.prep_minutes
        if d.allergens and any(safe_text(tag) != tag for tag in d.allergens):
            d.allergens = None
        if d.allergens is None:
            warnings["unknown allergens"].append(d.id)
        dishes[d.id] = d
    if (not venues or {d.restaurant_id for d in dishes.values()} != set(venues)
            or any(not r.prep_minutes for r in venues.values())):
        raise ValueError("Missing menu or prep times")
    cuisine = {str(pick(r, "id", "restaurant_id")): r.get("cuisine", "")
               for r in restaurants}
    for dish in dishes.values():
        dish.cuisine = safe_text(dish.cuisine or cuisine[dish.restaurant_id])
    for obj in [*venues.values(), *dishes.values()]:
        for field in ("name", "description"):
            value = getattr(obj, field)
            if value != safe_text(value):
                warnings["withheld text"].append(obj.id)
                setattr(obj, field, safe_text(value))
    for reason, ids in warnings.items():
        print(reason, len(ids), ids[:12])
    print(f"Verified {len(venues)} restaurants and {len(dishes)} dishes")
    return venues, dishes


def migrate():
    cfg = Config(str(DATA.parent / "alembic.ini"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")


def seed():
    migrate()
    with SessionLocal.begin() as db:
        if os.getenv("REQUIRE_ORGANIZER") == "1":
            if (not db.get(Restaurant, "R001") or not db.get(Dish, "D0001")
                    or db.query(Restaurant).count() != 120 or db.query(Dish).count() != 3000):
                raise ValueError("Expected the preloaded organizer database. See Deployment configuration in README.md.")
            return
        first = db.query(Restaurant).first()
        if first:
            if os.getenv("TWIGGY_CATALOG") and not any(
                    str(pick(r, "id", "restaurant_id")) == first.id for r in catalog_file("restaurants")):
                raise ValueError("Catalog mismatch. Choose a fresh DATABASE_URL.")
            return
        venues, dishes = verify()
        db.add_all(venues.values())
        db.flush()
        db.add_all(dishes.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--source", help="Catalog directory or ZIP for verification")
    args = parser.parse_args()
    if args.verify:
        verify(args.source)
    elif args.source:
        parser.error("Use --verify with --source. Set TWIGGY_CATALOG for seeding.")
    else:
        seed()
