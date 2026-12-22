from math import asin, cos, radians, sin, sqrt

from sqlalchemy import func

from .db import Cart, Dish, Restaurant
from .guards import Refused, dish_problem, safe_text


def restrictions(db, user):
    cart = db.get(Cart, user.id)
    return set(user.allergens) | set(cart.allergens if cart else [])


def delivery_minutes(r, lat, lon):
    a = sin(radians(r.lat - lat) / 2) ** 2
    a += cos(radians(lat)) * cos(radians(r.lat)) * sin(radians(r.lon - lon) / 2) ** 2
    return r.prep_minutes + round(3 * 12742 * asin(sqrt(a)))


def search(db, user, query="", max_price=None, min_spice=0, include_closed=False, restaurant_id=None):
    restaurants = db.query(Restaurant).filter_by(city=user.city)
    center = restaurants.with_entities(func.avg(Restaurant.lat), func.avg(Restaurant.lon)).one()
    rows = restaurants.join(Dish).add_entity(Dish).filter(Dish.spice >= min_spice)
    if restaurant_id is not None:
        rows = rows.filter(Restaurant.id == restaurant_id)
    if not include_closed:
        rows = rows.filter(Restaurant.is_open)
    if max_price is not None:
        rows = rows.filter(Dish.price <= max_price)
    words = query.lower().split()
    allergies = restrictions(db, user)
    results = {}
    for r, d in rows.order_by(Dish.price, Dish.id):
        text = f"{d.name} {d.cuisine} {r.name}".lower()
        if not all(w in text for w in words) or dish_problem(d, user.diet, allergies):
            continue
        if r.id not in results:
            results[r.id] = dict(restaurant_id=r.id, name=safe_text(r.name), is_open=r.is_open,
                                 description=safe_text(r.description), eta_minutes=delivery_minutes(r, *center),
                                 matching_dishes=[])
        results[r.id]["matching_dishes"].append(dict(
            dish_id=d.id, name=safe_text(d.name), description=safe_text(d.description),
            cuisine=safe_text(d.cuisine), price=d.price, spice=d.spice, food_type=d.food_type,
            jain=d.jain, allergens=None if d.allergens is None else list(map(safe_text, d.allergens))))
    return sorted(results.values(), key=lambda r: r["eta_minutes"])


def menu(db, user, restaurant_id):
    results = search(db, user, restaurant_id=restaurant_id, include_closed=True)
    if not results:
        raise Refused("MENU_UNAVAILABLE", "No matching menu in your city")
    return results[0]
