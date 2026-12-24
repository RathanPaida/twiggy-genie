import hashlib
from collections import Counter
import json
import secrets
from datetime import timedelta
from math import asin, cos, radians, sin, sqrt

from sqlalchemy import func

from .config import HIGH_VALUE, SECONDS_PER_STAGE
from .db import (Cart, CartItem, CartMember, Confirmation, Dish, Order, PromoCode, Restaurant,
                 User, as_utc, now)
from .guards import Refused, dish_problem, expand_allergens, safe_text


def owner(db, user):
    member = db.get(CartMember, user.id)
    return member.cart_id if member else user.id


def party(db, user):
    uid = owner(db, user)
    cart = db.get(Cart, uid)
    people = [db.get(User, uid)]
    if cart and cart.share_code:
        people += db.query(User).join(CartMember, User.id == CartMember.user_id).filter(
            CartMember.cart_id == uid, User.id != uid).order_by(User.id).all()
    allergies = set(cart.allergens if cart else [])
    for person in people:
        allergies.update(person.allergens or [])
    return cart, people, allergies


def restrictions(db, user):
    return party(db, user)[2]


def problem(dish, people, allergies):
    for person in people:
        if reason := dish_problem(dish, person.diet, set(person.allergens or [])):
            prefix = f"Member {person.id}: " if len(people) > 1 else ""
            return prefix + reason
    return dish_problem(dish, people[0].diet, allergies)


def distance(r, lat, lon):
    a = sin(radians(r.lat - lat) / 2) ** 2
    a += cos(radians(lat)) * cos(radians(r.lat)) * sin(radians(r.lon - lon) / 2) ** 2
    return 12742 * asin(sqrt(min(a, 1)))


def destination(db, user):
    if user.lat is not None and user.lon is not None:
        return user.lat, user.lon
    return db.query(func.avg(Restaurant.lat), func.avg(Restaurant.lon)).filter_by(city=user.city).one()


def delivery_minutes(r, lat, lon):
    return r.prep_minutes + round(3 * distance(r, lat, lon))


def delivery_fee(km):
    return 9 if km <= 3 else 19 if km <= 6 else 29


def gst(amount):
    return (amount * 5 + 50) // 100


def search(db, user, query="", max_price=None, min_spice=0, include_closed=False, restaurant_id=None,
           sort_by="eta", hints=None, max_total=None, quantity=1, max_eta=None):
    _, people, allergies = party(db, user)
    if any(p.city != user.city for p in people):
        raise Refused("CITY_MISMATCH", "Group members must be in the same city")
    center = destination(db, people[0])
    rows = db.query(Restaurant, Dish).join(Dish).filter(Restaurant.city == user.city, Dish.spice >= min_spice)
    if restaurant_id is not None:
        rows = rows.filter(Restaurant.id == restaurant_id)
    words = query.lower().split()
    results = {}
    counts = dict(closed_matches=0, filtered_diet=0, filtered_allergen=0, min_price_found=None)
    for r, d in rows.order_by(Dish.price, Dish.id):
        if not any(all(w in field.lower() for w in words) for field in (d.name, d.cuisine, r.name)):
            continue
        if not include_closed and not r.is_open:
            counts["closed_matches"] += 1
            continue
        if any(dish_problem(d, p.diet, set()) for p in people):
            counts["filtered_diet"] += 1
            continue
        if dish_problem(d, people[0].diet, allergies):
            counts["filtered_allergen"] += 1
            continue
        km = distance(r, *center)
        eta = (d.prep_minutes or r.prep_minutes) + round(3 * km)
        counts["min_price_found"] = min(d.price, counts["min_price_found"] or d.price)
        amount = d.price * quantity
        if ((max_price is not None and d.price > max_price) or
                (max_total is not None and amount + gst(amount) + delivery_fee(km) > max_total) or
                (max_eta is not None and eta > max_eta)):
            continue
        if r.id not in results:
            results[r.id] = dict(restaurant_id=r.id, name=safe_text(r.name), is_open=r.is_open,
                                 description=safe_text(r.description), eta_minutes=eta, matching_dishes=[])
        results[r.id]["matching_dishes"].append(dict(
            dish_id=d.id, name=safe_text(d.name), description=safe_text(d.description), eta_minutes=eta,
            cuisine=safe_text(d.cuisine), price=d.price, spice=d.spice, food_type=d.food_type,
            jain=d.jain, allergens=None if d.allergens is None else list(map(safe_text, d.allergens))))
    if hints is not None and not results:
        hints.update(counts)
        alternatives = search(db, user, sort_by="price", max_price=max_price, max_total=max_total,
                              quantity=quantity, max_eta=max_eta)
        hints["alternatives"] = [r["matching_dishes"][0]["name"] for r in alternatives[:2]]
    field = {"eta": "eta_minutes", "spice": "spice", "price": "price"}[sort_by]

    def rank(d):
        return (-d[field] if sort_by == "spice" else d[field], d["price"])

    for r in results.values():
        r["matching_dishes"].sort(key=rank)
        r["eta_minutes"] = r["matching_dishes"][0]["eta_minutes"]
    return sorted(results.values(), key=lambda r: rank(r["matching_dishes"][0]))


def menu(db, user, restaurant_id):
    results = search(db, user, restaurant_id=restaurant_id, include_closed=True)
    if not results:
        raise Refused("MENU_UNAVAILABLE", "No matching menu in your city")
    return results[0]


def lock_user(db, user):
    # Serialize mutations at the shared host, then refresh member preferences.
    uid = owner(db, user)
    db.query(User).filter_by(id=uid).update({User.id: User.id}, synchronize_session=False)
    db.refresh(user)
    if uid != user.id:
        db.expire_all()
        if owner(db, user) != uid:
            raise Refused("GROUP_ENDED", "Refresh your cart")


def remember(db, user, allergens):
    uid = owner(db, user)
    cart = db.get(Cart, uid)
    if not cart:
        cart = Cart(user_id=uid, host_user_id=uid, allergens=[])
        db.add(cart)
    cart.allergens = sorted(set(cart.allergens) | expand_allergens(allergens))
    db.flush()
    return cart


def group(db, user, code=None):
    lock_user(db, user)
    if db.get(CartMember, user.id):
        raise Refused("ALREADY_JOINED", "Leave the current group first")
    if not code:
        cart = remember(db, user, [])
        cart.share_code = secrets.token_hex(3).upper()
        cart.host_user_id = user.id
    else:
        cart = db.query(Cart).filter_by(share_code=code.strip().upper()).first()
        if not cart:
            raise Refused("INVALID_GROUP", "Check the invitation code")
        host = db.get(User, cart.user_id)
        lock_user(db, host)
        cart = db.query(Cart).filter_by(share_code=code.strip().upper()).populate_existing().first()
        if not cart or host.city != user.city:
            raise Refused("INVALID_GROUP", "Check your city and invitation code")
        if get_cart(db, user)["items"]:
            raise Refused("CART_NOT_EMPTY", "Finish your own cart before joining")
        own = db.get(Cart, user.id)
        if own:
            cart.allergens = sorted(set(cart.allergens + own.allergens))
            db.delete(own)
    db.add(CartMember(user_id=user.id, cart_id=cart.user_id))
    db.flush()
    view = get_cart(db, user)
    if view["issues"]:
        raise Refused("UNSAFE_DISH", view["issues"][0])
    return view


def leave_group(db, user):
    lock_user(db, user)
    member = db.get(CartMember, user.id)
    if not member or member.cart_id == user.id:
        raise Refused("NOT_GUEST", "Only a guest can leave. The host can clear the cart.")
    db.query(CartItem).filter_by(user_id=member.cart_id, added_by_user_id=user.id).delete()
    db.delete(member)
    db.flush()
    return get_cart(db, user)


def validate(dish, restaurant, people, allergies):
    if not dish or not restaurant or any(restaurant.city != p.city for p in people):
        raise Refused("NOT_FOUND", "Dish unavailable in this city")
    if reason := problem(dish, people, allergies):
        raise Refused("UNSAFE_DISH", reason)
    if not restaurant.is_open:
        raise Refused("CLOSED", "Restaurant is closed")


def quote(db, cart, subtotal, km):
    fee = delivery_fee(km) if subtotal else 0
    code = cart.promo if cart else None
    discount = 0
    issue = None
    if code:
        promo = db.get(PromoCode, code, populate_existing=True)
        if not promo or (promo.expiry and as_utc(promo.expiry) <= now()) or subtotal < promo.minimum:
            issue = "Promo expired, unknown or below its minimum. Remove it or change the cart."
        else:
            discount = min(subtotal, promo.flat + subtotal * promo.percent // 100)
    return dict(item_total=subtotal, delivery_fee=fee, gst=gst(subtotal), discount=discount, promo=code,
                total=subtotal + fee + gst(subtotal) - discount), issue


def get_cart(db, user, check=False):
    cart, people, allergies = party(db, user)
    host = people[0]
    if check and host.id != user.id:
        raise Refused("HOST_ONLY", "Ask the host to check out")
    rows = db.query(CartItem, Dish, Restaurant).join(Dish, CartItem.dish_id == Dish.id).join(
        Restaurant, Dish.restaurant_id == Restaurant.id).filter(CartItem.user_id == host.id)
    items, issues, rid, name, km = [], [], None, None, 0
    shares = {str(p.id): 0 for p in people}
    for item, dish, restaurant in rows.order_by(Dish.id, CartItem.added_by_user_id):
        try:
            validate(dish, restaurant, people, allergies)
        except Refused as error:
            if check:
                raise
            issues.append(str(error))
        rid, name = restaurant.id, safe_text(restaurant.name)
        km = distance(restaurant, *destination(db, host))
        shares[str(item.added_by_user_id)] += dish.price * item.quantity
        items.append(dict(dish_id=dish.id, name=safe_text(dish.name), price=dish.price, quantity=item.quantity,
                          added_by_user_id=item.added_by_user_id, note=item.note or ""))
    if check and not items:
        raise Refused("EMPTY_CART", "Add a dish first")
    costs, issue = quote(db, cart, sum(shares.values()), km)
    if issue:
        if check:
            raise Refused("INVALID_PROMO", issue)
        issues.append(issue)
    return dict(items=items, restaurant_id=rid, restaurant=name, allergens=sorted(allergies),
                shares=shares, share_code=cart.share_code if cart and host.id == user.id else None,
                host_user_id=host.id, viewer_id=user.id, issues=issues, **costs)


def apply_promo(db, user, code):
    lock_user(db, user)
    if owner(db, user) != user.id:
        raise Refused("HOST_ONLY", "Only the host can apply a promo")
    cart = remember(db, user, [])
    cart.promo = code.strip().upper() or None
    if cart.promo:
        get_cart(db, user, check=True)
    return get_cart(db, user)


def reset(db, uid):
    db.query(CartItem).filter_by(user_id=uid).delete()
    db.query(CartMember).filter_by(cart_id=uid).delete()
    db.query(Cart).filter_by(user_id=uid).delete()
    db.query(Confirmation).filter_by(user_id=uid, used=False).delete()


def clear_cart(db, user):
    lock_user(db, user)
    if owner(db, user) != user.id:
        raise Refused("HOST_ONLY", "Only the host can clear the shared cart")
    reset(db, user.id)
    return get_cart(db, user)


def add_to_cart(db, user, dish_id, quantity=1, mode="add", allergens=(), note=None):
    lock_user(db, user)
    cart = remember(db, user, allergens)
    item = db.get(CartItem, (cart.user_id, dish_id, user.id))
    if mode == "set" and quantity == 0:
        if item:
            db.delete(item)
        return get_cart(db, user)
    dish = db.get(Dish, dish_id)
    _, people, allergies = party(db, user)
    validate(dish, db.get(Restaurant, dish.restaurant_id) if dish else None, people, allergies)
    count = quantity + (item.quantity if item and mode == "add" else 0)
    others = db.query(func.sum(CartItem.quantity)).filter_by(user_id=cart.user_id, dish_id=dish_id).filter(
        CartItem.added_by_user_id != user.id).scalar() or 0
    if mode not in ("add", "set") or quantity < 1 or count + others > 20:
        raise Refused("INVALID_QUANTITY", "Use 1 to 20 per dish or set zero to remove")
    if get_cart(db, user)["restaurant_id"] not in (None, dish.restaurant_id):
        raise Refused("MIXED_RESTAURANTS", "Clear your cart to switch restaurants?")
    if note is not None and len(note) > 120:
        raise Refused("INVALID_NOTE", "Use at most 120 characters")
    if not item:
        item = CartItem(user_id=cart.user_id, dish_id=dish_id, added_by_user_id=user.id)
        db.add(item)
    item.quantity = count
    if note is not None:
        item.note = safe_text(note.strip())
    return get_cart(db, user)


def combo(db, user, parts, sort_by="eta", max_total=None):
    lock_user(db, user)
    if not 2 <= len(parts) <= 8:
        raise Refused("INVALID_COMBO", "Choose two to eight dishes")
    choices = []
    for part in parts:
        venues = search(db, user, part["query"], sort_by=sort_by)
        choices.append({v["restaurant_id"]: v["matching_dishes"][0] for v in venues})
    current = get_cart(db, user)["restaurant_id"]
    common = [rid for rid in choices[0] if all(rid in c for c in choices) and current in (None, rid)]
    if not common:
        raise Refused("NO_COMBO", "No single available restaurant serves this combination")
    def rank(rid):
        dishes = [c[rid] for c in choices]
        if sort_by == "price":
            return sum(d["price"] * p["quantity"] for d, p in zip(dishes, parts))
        if sort_by == "spice":
            return -sum(d["spice"] for d in dishes)
        return max(d["eta_minutes"] for d in dishes)
    for rid in sorted(common, key=rank):
        with db.begin_nested() as transaction:
            for part, choice in zip(parts, choices):
                result = add_to_cart(db, user, choice[rid]["dish_id"], part["quantity"])
            if max_total is None or result["total"] <= max_total:
                return result
            transaction.rollback()
    raise Refused("OVER_LIMIT", "No combination fits that total including delivery and GST")


def warnings(user, view):
    flags = []
    if user.budget and view["total"] > user.budget:
        flags.append("OVER_BUDGET")
    if view["total"] > HIGH_VALUE:
        flags.append("HIGH_VALUE")
    return flags


def cart_hash(view):
    return hashlib.sha256(json.dumps(view, sort_keys=True).encode()).hexdigest()


def preview(db, user):
    lock_user(db, user)
    view = get_cart(db, user, check=True)
    c = Confirmation(id=secrets.token_urlsafe(), user_id=user.id, cart_hash=cart_hash(view),
                     warnings=warnings(user, view), expires_at=now() + timedelta(minutes=10))
    db.add(c)
    return dict(view, confirmation_id=c.id, warnings=c.warnings, expires_at=c.expires_at.isoformat())


def place(db, user, confirmation_id, acknowledged_warnings=()):
    lock_user(db, user)
    c = db.get(Confirmation, confirmation_id, populate_existing=True)
    if not c or c.user_id != user.id:
        raise Refused("INVALID_CONFIRMATION", "Call preview_order first")
    if c.used:
        raise Refused("ALREADY_USED", "Already ordered")
    if as_utc(c.expires_at) <= now():
        raise Refused("EXPIRED", "Preview again")
    view = get_cart(db, user, check=True)
    if cart_hash(view) != c.cart_hash or warnings(user, view) != c.warnings:
        raise Refused("CART_CHANGED", "Preview again")
    if missing := set(c.warnings) - set(acknowledged_warnings):
        raise Refused("NEEDS_SECOND_CONFIRMATION", ", ".join(sorted(missing)))
    if not db.query(Confirmation).filter_by(id=c.id, used=False).update({"used": True}):
        raise Refused("ALREADY_USED", "Already ordered")
    order = Order(id=secrets.token_urlsafe(12), user_id=user.id, snapshot=view, created_at=now())
    db.add(order)
    reset(db, user.id)
    return dict(view, order_id=order.id, status="PLACED")


STAGES = ("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED")


def status(db, user, order_id, cancel=False):
    if cancel:
        lock_user(db, user)
    order = db.get(Order, order_id, populate_existing=True)
    if not order or order.user_id != user.id:
        raise Refused("NOT_FOUND", "Unknown order")
    elapsed = (now() - as_utc(order.created_at)).total_seconds()
    stage = STAGES[min(len(STAGES) - 1, max(0, int(elapsed / SECONDS_PER_STAGE)))]
    if cancel:
        if order.cancelled or stage not in STAGES[:2]:
            raise Refused("CANNOT_CANCEL", "Order can no longer be cancelled")
        order.cancelled = True
    return dict(order.snapshot, order_id=order.id, status="CANCELLED" if order.cancelled else stage)


def usual(db, user):
    orders = db.query(Order.snapshot).filter_by(user_id=user.id, cancelled=False)
    counts = Counter(i["dish_id"] for (view,) in orders for i in view["items"])
    _, people, allergies = party(db, user)
    result = []
    for dish_id, _ in counts.most_common():
        dish = db.get(Dish, dish_id)
        if dish and not problem(dish, people, allergies):
            r = db.get(Restaurant, dish.restaurant_id)
            if r.city == user.city and r.is_open:
                result.append(dict(dish_id=dish_id, name=safe_text(dish.name)))
                if len(result) == 3:
                    break
    return result


def list_orders(db, user):
    rows = db.query(Order).filter_by(user_id=user.id).order_by(Order.created_at.desc())
    return [dict(status(db, user, o.id), created_at=as_utc(o.created_at).isoformat()) for o in rows]


def reorder(db, user, order_id):
    lock_user(db, user)
    old = status(db, user, order_id)
    if get_cart(db, user)["items"]:
        raise Refused("CART_NOT_EMPTY", "Review or clear your cart before reordering")
    with db.begin_nested():
        for item in old["items"]:
            result = add_to_cart(db, user, item["dish_id"], item["quantity"], note=item.get("note"))
    return result
