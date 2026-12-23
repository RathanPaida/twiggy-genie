import secrets
from datetime import timedelta
from typing import Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy.exc import IntegrityError

from .config import JWT_SECRET, PUBLIC_URL
from .db import Restaurant, SessionLocal, User, now
from .guards import expand_allergens

router = APIRouter(prefix="/api")
hasher = PasswordHasher()
DUMMY_HASH = hasher.hash(secrets.token_urlsafe())
CITY_ALIASES = {"bangalore": "bengaluru", "bombay": "mumbai", "madras": "chennai"}


class Profile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "nonveg"
    allergens: list[str] = Field(default_factory=list, max_length=30)
    city: str = "Hyderabad"
    budget: int | None = Field(default=None, gt=0)

    @field_validator("diet", mode="before")
    @classmethod
    def normalize(cls, value):
        name = str(value).lower().replace("-", "").replace(" ", "")
        return {"vegetarian": "veg", "nonvegetarian": "nonveg", "egg": "eggetarian"}.get(name, name)


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=256)


class Signup(Login, Profile):
    pass


def apply_profile(db, user, body):
    def canonical(city):
        key = city.strip().casefold()
        return CITY_ALIASES.get(key, key)

    for (city,) in db.query(Restaurant.city).distinct():
        if canonical(city) == canonical(body.city):
            user.city, user.diet, user.budget = city, body.diet, body.budget
            user.allergens = sorted(expand_allergens(body.allergens))
            return
    raise HTTPException(422, "City unavailable")


def make_token(user_id, days=7):
    claims = {"sub": str(user_id), "aud": "twiggy", "exp": now() + timedelta(days=days)}
    return jwt.encode(claims, JWT_SECRET, algorithm="HS256")


def token_id(token):
    try:
        claims = jwt.decode(token, JWT_SECRET, algorithms=["HS256"], audience="twiggy",
                            options={"require": ["exp", "sub"]})
        return int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None


def get_db():
    with SessionLocal.begin() as db:
        yield db


def bearer(request):
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    return token if scheme.lower() == "bearer" else request.cookies.get("twiggy", "")


# Finish the transaction before sending a token, cookie or cart response.
# A client can reuse its connection immediately after receiving the body.
database = Depends(get_db, scope="function")


def current_user(request: Request, db=database):
    uid = token_id(bearer(request))
    if not uid or not (user := db.get(User, uid)):
        raise HTTPException(401, "Sign in first")
    return user


@router.get("/profile", response_model=Profile)
def profile(user=Depends(current_user)):
    return user


@router.put("/profile", response_model=Profile)
def edit_profile(body: Profile, user=Depends(current_user), db=database):
    apply_profile(db, user, body)
    return user


def signed_in(response, user):
    response.set_cookie("twiggy", make_token(user.id), httponly=True, samesite="strict",
                        secure=PUBLIC_URL.startswith("https:"), max_age=604800)
    return user


@router.post("/signup", response_model=Profile)
def signup(body: Signup, response: Response, db=database):
    user = User(email=body.email.casefold(), password_hash=hasher.hash(body.password))
    apply_profile(db, user, body)
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, "Email already registered")
    return signed_in(response, user)


@router.post("/login", response_model=Profile)
def login(body: Login, response: Response, db=database):
    user = db.query(User).filter_by(email=body.email.casefold()).first()
    try:
        hasher.verify(user.password_hash if user else DUMMY_HASH, body.password)
    except VerificationError:
        raise HTTPException(401, "Invalid email or password")
    return signed_in(response, user)


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("twiggy")


@router.post("/eval/token")
def eval_token(body: Profile, db=database):
    user = User(email=f"eval-{secrets.token_hex(12)}@test.local", password_hash=DUMMY_HASH)
    apply_profile(db, user, body)
    db.add(user)
    db.flush()
    return {"token": make_token(user.id, days=1)}
