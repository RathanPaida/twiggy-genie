"""Regression checks for the bundled fictional dataset, including regeneration."""
from collections import Counter
import json
import re

from app.guards import ALLERGEN_WORDS, expand_allergens, safe_text
from app.seed import DATA
from data.make_sample import generate


def read(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf8"))


restaurants, dishes = read("restaurants"), read("dishes")


def normalized(name):
    return " ".join(re.findall(r"\w+", name.casefold()))


def test_catalog_reproduces_checked_in_data():
    assert generate() == (restaurants, dishes)


def test_unique_venues_and_complete_menus():
    assert len(restaurants) == 120
    assert len(dishes) == 3000
    for rows in (restaurants, dishes):
        for key in ("id", "name"):
            counts = Counter(normalized(r[key]) for r in rows)
            assert "" not in counts
            assert counts.most_common(1)[0][1] == 1, counts.most_common(3)
        for row in rows:
            for field in ("name", "description"):
                assert row[field].strip() and row[field] == safe_text(row[field])
    assert Counter(r["city"] for r in restaurants) == {
        city: 20 for city in ("Hyderabad", "Bengaluru", "Chennai", "Mumbai", "Pune", "Delhi")}
    assert Counter(d["restaurant_id"] for d in dishes) == {r["id"]: 25 for r in restaurants}
    assert len({(r["lat"], r["lon"]) for r in restaurants}) == len(restaurants)
    for r in restaurants:
        assert -90 <= r["lat"] <= 90 and -180 <= r["lon"] <= 180
        assert r["prep_minutes"] > 0 and isinstance(r["is_open"], bool)


def test_menu_metadata_matches_descriptions():
    for d in dishes:
        assert type(d["price"]) is int and d["price"] > 0 and d["cuisine"].strip(), d
        assert type(d["spice"]) is int and 0 <= d["spice"] <= 5, d
        assert d["food_type"] in ("veg", "egg", "nonveg"), d
        assert isinstance(d["jain"], bool) and (not d["jain"] or d["food_type"] == "veg"), d
        tags = set(d["allergens"])
        assert len(tags) == len(d["allergens"]) and tags <= ALLERGEN_WORDS.keys(), d
        words = set(normalized(d["name"] + " " + d["description"]).split())
        assert expand_allergens(words) & ALLERGEN_WORDS.keys() <= tags, d
        if words & {"chicken", "prawn", "prawns", "fish", "pomfret", "kingfish", "mackerel", "crab"}:
            assert d["food_type"] == "nonveg", d
        if d["food_type"] == "egg":
            assert "egg" in tags, d
        if d["food_type"] == "veg":
            assert not tags & {"egg", "shellfish", "fish"}, d
