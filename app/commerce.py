from math import asin, cos, radians, sin, sqrt

from sqlalchemy import func

from .db import Cart, CartItem, Dish, Restaurant, User
from .guards import Refused, dish_problem, expand_allergens, safe_text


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


def lock_user(db, user):
    # A write serializes cart mutations on SQLite and locks this user's row on Postgres.
    db.query(User).filter_by(id=user.id).update({User.id: User.id}, synchronize_session=False)
    db.refresh(user)


def remember(db, user, allergens):
    cart = db.get(Cart, user.id)
    if not cart:
        cart = Cart(user_id=user.id, allergens=[])
        db.add(cart)
    cart.allergens = sorted(set(cart.allergens) | expand_allergens(allergens))
    db.flush()


def validate(dish, restaurant, user, allergies):
    if not dish or restaurant.city != user.city:
        raise Refused("NOT_FOUND", "Dish unavailable in this city")
    if reason := dish_problem(dish, user.diet, allergies):
        raise Refused("UNSAFE_DISH", reason)
    if not restaurant.is_open:
        raise Refused("CLOSED", "Restaurant is closed")


def get_cart(db, user, check=False):
    rows = db.query(CartItem, Dish, Restaurant).join(Dish, CartItem.dish_id == Dish.id).join(
        Restaurant, Dish.restaurant_id == Restaurant.id).filter(CartItem.user_id == user.id)
    items, rid, name = [], None, None
    allergies = restrictions(db, user)
    for item, dish, restaurant in rows.order_by(Dish.id):
        if check:
            validate(dish, restaurant, user, allergies)
        rid, name = restaurant.id, safe_text(restaurant.name)
        items.append(dict(dish_id=dish.id, name=safe_text(dish.name), price=dish.price, quantity=item.quantity))
    if check and not items:
        raise Refused("EMPTY_CART", "Add a dish first")
    return dict(items=items, restaurant_id=rid, restaurant=name, allergens=sorted(allergies),
                total=sum(i["price"] * i["quantity"] for i in items))


def add_to_cart(db, user, dish_id, quantity=1, mode="add", allergens=()):
    lock_user(db, user)
    remember(db, user, allergens)
    item = db.get(CartItem, (user.id, dish_id))
    if mode == "set" and quantity == 0:
        if item:
            db.delete(item)
        return get_cart(db, user)
    dish = db.get(Dish, dish_id)
    validate(dish, db.get(Restaurant, dish.restaurant_id) if dish else None, user, restrictions(db, user))
    count = quantity + (item.quantity if item and mode == "add" else 0)
    if mode not in ("add", "set") or quantity < 1 or count > 20:
        raise Refused("INVALID_QUANTITY", "Use 1 to 20 per dish or set zero to remove")
    if get_cart(db, user)["restaurant_id"] not in (None, dish.restaurant_id):
        raise Refused("MIXED_RESTAURANTS", "Finish or clear your current cart first")
    db.merge(CartItem(user_id=user.id, dish_id=dish_id, quantity=count))
    return get_cart(db, user)
