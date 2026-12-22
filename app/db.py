from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, Column, DateTime, Float, ForeignKey, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import DATABASE_URL

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()


def now():
    return datetime.now(timezone.utc)


def as_utc(date):
    return date if date.tzinfo else date.replace(tzinfo=timezone.utc)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    city = Column(String)
    diet = Column(String)
    allergens = Column(JSON)
    budget = Column(Integer)


class Restaurant(Base):
    __tablename__ = "restaurants"
    id = Column(String, primary_key=True)
    name = Column(String)
    city = Column(String, index=True)
    description = Column(String)
    lat = Column(Float)
    lon = Column(Float)
    prep_minutes = Column(Integer)
    is_open = Column(Boolean)


class Dish(Base):
    __tablename__ = "dishes"
    id = Column(String, primary_key=True)
    restaurant_id = Column(ForeignKey("restaurants.id"), index=True)
    name = Column(String)
    description = Column(String)
    cuisine = Column(String)
    price = Column(Integer)
    spice = Column(Integer)
    food_type = Column(String)
    jain = Column(Boolean)
    allergens = Column(JSON)


class Cart(Base):
    __tablename__ = "carts"
    user_id = Column(ForeignKey("users.id"), primary_key=True)
    allergens = Column(JSON, default=list)


class CartItem(Base):
    __tablename__ = "cart_items"
    user_id = Column(ForeignKey("carts.user_id"), primary_key=True)
    dish_id = Column(ForeignKey("dishes.id"), primary_key=True)
    quantity = Column(Integer)


class Confirmation(Base):
    __tablename__ = "confirmations"
    id = Column(String, primary_key=True)
    user_id = Column(ForeignKey("users.id"))
    cart_hash = Column(String)
    warnings = Column(JSON)
    expires_at = Column(DateTime(timezone=True))
    used = Column(Boolean, default=False)


class Order(Base):
    __tablename__ = "orders"
    id = Column(String, primary_key=True)
    user_id = Column(ForeignKey("users.id"), index=True)
    snapshot = Column(JSON)
    created_at = Column(DateTime(timezone=True), default=now)
    cancelled = Column(Boolean, default=False)


class Chat(Base):
    __tablename__ = "chats"
    user_id = Column(ForeignKey("users.id"), primary_key=True)
    messages = Column(JSON)
    state = Column(JSON)
